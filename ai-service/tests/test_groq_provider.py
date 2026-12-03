"""Groq's chat protocol and failure handling, exercised at the HTTP boundary."""

import asyncio
import json

import httpx
import pytest

from providers import DEFAULT_GROQ_MODEL, DEFAULT_GROQ_URL, GroqProvider, ToolCallRequest


TEST_API_KEY = "synthetic-groq-key"


def answer(message, finish_reason="stop", usage=None):
    return {
        "choices": [{"message": message, "finish_reason": finish_reason}],
        "usage": usage,
    }


def generate(handler, messages=None, tools=None, **kwargs):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await GroqProvider(TEST_API_KEY, http_client=client).generate(
                messages or [{"role": "user", "content": "Summarize the demo."}],
                tools or [],
                **kwargs,
            )

    return asyncio.run(run())


def test_plain_answer_maps_content_counts_and_token_cap():
    def handle(request):
        assert request.method == "POST"
        assert str(request.url) == DEFAULT_GROQ_URL
        assert request.headers["Authorization"] == f"Bearer {TEST_API_KEY}"
        assert json.loads(request.content) == {
            "model": DEFAULT_GROQ_MODEL,
            "messages": [{"role": "user", "content": "Summarize the demo."}],
            "max_tokens": 125,
        }
        return httpx.Response(200, json=answer(
            {"content": "Demo summary"},
            usage={"prompt_tokens": 40, "completion_tokens": 10, "total_tokens": 50},
        ))

    result = generate(handle, max_output_tokens=125)
    assert result.content == "Demo summary"
    assert result.finish_reason == "stop"
    assert result.tool_calls == []
    assert (result.prompt_tokens, result.completion_tokens, result.total_tokens) == (40, 10, 50)


def test_tool_call_uses_the_registry_schema_and_decodes_arguments():
    tool = {
        "type": "function",
        "function": {
            "name": "query_log_patterns",
            "description": "Look up error patterns.",
            "parameters": {
                "type": "object",
                "properties": {"service": {"type": "string"}},
                "required": ["service"],
            },
        },
    }

    def handle(request):
        body = json.loads(request.content)
        assert body["tools"] == [tool]
        assert "max_tokens" not in body
        return httpx.Response(200, json=answer(
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "call-1",
                        "type": "function",
                        "function": {"name": "query_log_patterns", "arguments": '{"service":"checkout"}'},
                    },
                ],
            },
            finish_reason="tool_calls",
        ))

    result = generate(handle, tools=[tool])
    assert result.content is None
    assert result.finish_reason == "tool_calls"
    assert result.tool_calls == [
        ToolCallRequest(call_id="call-1", tool_name="query_log_patterns", arguments={"service": "checkout"}),
    ]
    assert result.total_tokens == 0


def test_tool_history_preserves_ids_and_encodes_assistant_arguments_without_mutating_messages():
    call = {
        "id": "call-2",
        "type": "function",
        "function": {"name": "query_log_patterns", "arguments": {"service": "checkout"}},
    }
    messages = [
        {"role": "assistant", "content": "", "tool_calls": [call]},
        {"role": "tool", "name": "query_log_patterns", "tool_call_id": "call-2", "content": "{}"},
    ]

    def handle(request):
        history = json.loads(request.content)["messages"]
        assert history[0]["tool_calls"][0]["id"] == "call-2"
        assert json.loads(history[0]["tool_calls"][0]["function"]["arguments"]) == {"service": "checkout"}
        assert history[1] == {"role": "tool", "tool_call_id": "call-2", "content": "{}"}
        return httpx.Response(200, json=answer(
            {"content": "Beginning of the answer"},
            finish_reason="length",
            usage={"prompt_tokens": 12, "completion_tokens": 8},
        ))

    result = generate(handle, messages=messages)
    assert result.finish_reason == "length"
    assert result.total_tokens == 20
    assert messages[1]["name"] == "query_log_patterns"
    assert call["function"]["arguments"] == {"service": "checkout"}


@pytest.mark.parametrize("status", [302, 429, 503])
def test_failed_response_does_not_echo_the_key(status, caplog):
    def handle(request):
        return httpx.Response(status, text=f"Example rejected authorization: {request.headers['Authorization']}")

    with pytest.raises(RuntimeError, match=f"Groq returned HTTP {status}") as failure:
        generate(handle)

    assert TEST_API_KEY not in str(failure.value)
    assert TEST_API_KEY not in caplog.text


@pytest.mark.parametrize(
    ("transport_error", "expected", "message"),
    [
        (httpx.ReadTimeout, asyncio.TimeoutError, "timed out after 0.5s"),
        (httpx.ConnectError, RuntimeError, "Groq connection error"),
        (httpx.InvalidURL, RuntimeError, "Groq connection error"),
    ],
)
def test_transport_errors_are_safe_to_log(transport_error, expected, message, caplog):
    def handle(_request):
        raise transport_error(f"Internal detail {TEST_API_KEY}")

    with pytest.raises(expected, match=message) as failure:
        generate(handle, timeout=0.5)

    assert TEST_API_KEY not in str(failure.value)
    assert TEST_API_KEY not in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        "not JSON",
        '{"choices":[]}',
        json.dumps(answer({"tool_calls": [{"id": "call-1", "function": {"name": "read", "arguments": "{bad"}}]})),
        json.dumps(answer({"tool_calls": [{"id": "call-1", "function": {"name": "read", "arguments": "[]"}}]})),
    ],
)
def test_malformed_answers_and_arguments_raise_a_parse_error(body):
    with pytest.raises(ValueError, match="Groq returned an unreadable chat response"):
        generate(lambda _request: httpx.Response(200, text=body))


def test_provider_closes_a_client_it_owns(monkeypatch):
    def handle(_request):
        return httpx.Response(200, json=answer({"content": "Done"}))

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(httpx, "AsyncClient", lambda: client)

    assert asyncio.run(GroqProvider(TEST_API_KEY).generate([], [])).content == "Done"
    assert client.is_closed
