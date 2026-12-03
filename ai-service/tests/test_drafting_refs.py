"""Which references a draft may keep, how the model's JSON is found, and a model that never answers."""
from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from drafting import DraftRequest, _allowed_refs, _extract_json_dict, generate_draft
from providers import LlmProvider


def test_allowed_refs_reads_the_incident_its_text_and_the_timeline():
    request = DraftRequest(
        kind="SUMMARY",
        incident={"reference": "INC-7", "id": 70, "number": 7, "title": "Like INC-3 again", "description": None},
        timeline=[{"id": 11, "details": "Linked to INC-4"}, {"details": 42}, {"id": None, "details": "no refs"}],
    )

    refs, nums, entries = _allowed_refs(request)

    assert refs == {"INC-7", "INC-3", "INC-4"}
    assert nums == {"7", "70", "3", "4"}
    assert entries == {"11"}


def test_allowed_refs_with_a_reference_in_another_shape_and_no_ids():
    refs, nums, entries = _allowed_refs(DraftRequest(kind="SUMMARY", incident={"reference": "settle-ticket"}))

    assert refs == {"SETTLE-TICKET"}
    assert nums == set()
    assert entries == set()


@pytest.mark.parametrize(
    "content, expected",
    [
        ("", None),
        ('```json\n{"text": "fenced"}\n```', {"text": "fenced"}),
        ('{"text": "bare"}', {"text": "bare"}),
        ("no json here", None),
        ("{not json}", None),
        ('```json\n{"a": [1, 2]}\n``` and more', {"a": [1, 2]}),
    ],
)
def test_extract_json_dict(content, expected):
    assert _extract_json_dict(content) == expected


class _NeverAnswers(LlmProvider):
    async def generate(self, messages, tools, timeout=10.0, max_output_tokens=None):
        await asyncio.sleep(60)


def test_a_model_that_never_answers_gives_503():
    request = DraftRequest(kind="SUMMARY", incident={"reference": "INC-7"})

    with pytest.raises(HTTPException) as raised:
        asyncio.run(generate_draft(request, _NeverAnswers(), timeout=0.01))

    assert raised.value.status_code == 503


def test_allowed_refs_without_a_reference_uses_the_id():
    refs, nums, _ = _allowed_refs(DraftRequest(kind="SUMMARY", incident={"id": 5}))

    assert refs == set()
    assert nums == {"5"}
