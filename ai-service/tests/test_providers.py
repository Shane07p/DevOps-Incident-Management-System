"""The model providers: the scripted MockProvider, and OllamaProvider against a stand-in Ollama.

OllamaProvider talks to Ollama's /api/chat. CI has no model, so these tests answer at the HTTP boundary with
httpx.MockTransport and check what the provider sends and how it reads the answer.
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from providers import LlmProvider, MockProvider, ModelTurnResponse, OllamaProvider, ToolCallRequest


def ollama(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def chat_answer(message: dict, **extra) -> httpx.Response:
    return httpx.Response(200, json={"model": "qwen2.5:0.5b", "message": message, **extra})


# ---------------------------------------------------------------------------
# LlmProvider
# ---------------------------------------------------------------------------

def test_the_provider_interface_has_no_answer_of_its_own():
    class Delegating(LlmProvider):
        async def generate(self, messages, tools, timeout=10.0, max_output_tokens=None):
            return await super().generate(messages, tools, timeout, max_output_tokens)

    with pytest.raises(TypeError):
        LlmProvider()  # abstract: every provider must say how it answers
    assert asyncio.run(Delegating().generate([], [])) is None


# ---------------------------------------------------------------------------
# MockProvider
# ---------------------------------------------------------------------------

def test_mock_provider_calls_a_scripted_function_with_the_conversation():
    seen = []

    def answer(messages, tools):
        seen.append((messages, tools))
        return ModelTurnResponse(content="from a function", total_tokens=7)

    provider = MockProvider(responses=[answer])
    result = asyncio.run(provider.generate([{"role": "user", "content": "hi"}], [{"name": "t"}]))

    assert result.content == "from a function"
    assert seen == [([{"role": "user", "content": "hi"}], [{"name": "t"}])]


def test_mock_provider_raises_a_scripted_exception_and_then_falls_back():
    provider = MockProvider(responses=[RuntimeError("model crashed")], default_tokens_per_turn=11)

    with pytest.raises(RuntimeError, match="model crashed"):
        asyncio.run(provider.generate([], []))
    fallback = asyncio.run(provider.generate([], []))

    assert fallback.content == "No further instructions."
    assert fallback.total_tokens == 22


def test_mock_provider_refuses_a_response_of_an_unknown_type():
    provider = MockProvider()
    provider.add_response(42)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="Unsupported mock response type"):
        asyncio.run(provider.generate([], []))


def test_mock_provider_delay_shorter_than_the_timeout_still_answers():
    provider = MockProvider(responses=[ModelTurnResponse(content="late but fine")], artificial_delay_seconds=0.01)

    result = asyncio.run(provider.generate([], [], timeout=1.0))

    assert result.content == "late but fine"


def test_mock_provider_delay_at_or_past_the_timeout_times_out():
    provider = MockProvider(responses=[ModelTurnResponse(content="never seen")], artificial_delay_seconds=0.05)

    with pytest.raises(asyncio.TimeoutError, match="exceeded timeout"):
        asyncio.run(provider.generate([], [], timeout=0.01))


# ---------------------------------------------------------------------------
# OllamaProvider
# ---------------------------------------------------------------------------

def test_ollama_provider_sends_the_chat_request_and_reads_tool_calls_and_tokens():
    sent = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return chat_answer(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"function": {"name": "query_log_patterns", "arguments": {"service": "payments"}}},
                    {"function": {"name": "query_deploy_events", "arguments": '{"service": "checkout"}'}},
                    {"function": {"name": "get_service_health", "arguments": "not json"}},
                ],
            },
            prompt_eval_count=120,
            eval_count=30,
        )

    provider = OllamaProvider(base_url="http://ollama.test:11434/", model="qwen2.5:0.5b", http_client=ollama(handle))
    tools = [{"type": "function", "function": {"name": "query_log_patterns"}}]
    result = asyncio.run(provider.generate([{"role": "user", "content": "why?"}], tools, timeout=3.0,
                                           max_output_tokens=256))

    (request,) = sent
    assert str(request.url) == "http://ollama.test:11434/api/chat"
    body = json.loads(request.content)
    assert body == {
        "model": "qwen2.5:0.5b",
        "messages": [{"role": "user", "content": "why?"}],
        "stream": False,
        "tools": tools,
        "options": {"num_predict": 256},
    }
    assert result.finish_reason == "tool_calls"
    assert result.tool_calls == [
        ToolCallRequest(call_id="call_0", tool_name="query_log_patterns", arguments={"service": "payments"}),
        ToolCallRequest(call_id="call_1", tool_name="query_deploy_events", arguments={"service": "checkout"}),
        ToolCallRequest(call_id="call_2", tool_name="get_service_health", arguments={}),
    ]
    assert (result.prompt_tokens, result.completion_tokens, result.total_tokens) == (120, 30, 150)


def test_ollama_provider_plain_answer_without_tools_or_token_cap():
    sent = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return chat_answer({"role": "assistant", "content": "All clear."}, prompt_eval_count=None)

    provider = OllamaProvider(http_client=ollama(handle))
    result = asyncio.run(provider.generate([{"role": "user", "content": "status?"}], []))

    assert "tools" not in sent[0] and "options" not in sent[0]
    assert result.content == "All clear."
    assert result.finish_reason == "stop"
    assert result.tool_calls == []
    assert result.total_tokens == 0


def test_ollama_provider_error_status_is_a_runtime_error_with_the_body():
    provider = OllamaProvider(http_client=ollama(lambda request: httpx.Response(500, text="model not loaded")))

    with pytest.raises(RuntimeError, match="HTTP 500: model not loaded"):
        asyncio.run(provider.generate([], []))


def test_ollama_provider_timeout_becomes_asyncio_timeout():
    def handle(request):
        raise httpx.ReadTimeout("slow model", request=request)

    provider = OllamaProvider(http_client=ollama(handle))

    with pytest.raises(asyncio.TimeoutError, match="timed out after 2.5s"):
        asyncio.run(provider.generate([], [], timeout=2.5))


def test_ollama_provider_connection_failure_is_a_runtime_error():
    def handle(request):
        raise httpx.ConnectError("connection refused", request=request)

    provider = OllamaProvider(http_client=ollama(handle))

    with pytest.raises(RuntimeError, match="Ollama connection error: connection refused"):
        asyncio.run(provider.generate([], []))


def test_ollama_provider_opens_its_own_client_when_it_has_none_or_a_closed_one():
    provider = OllamaProvider()

    async def clients():
        first = await provider._get_client()
        again = await provider._get_client()
        await first.aclose()
        replaced = await provider._get_client()
        await replaced.aclose()
        return first, again, replaced

    first, again, replaced = asyncio.run(clients())

    assert isinstance(first, httpx.AsyncClient)
    assert again is first
    assert replaced is not first
