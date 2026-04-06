import importlib
from types import SimpleNamespace

import pytest

from couchvector.agents.qa_agent import (
    QaDependencies,
    answer_question,
    build_agent_prompt,
)
from couchvector.schemas.qa import AnswerQuestionInput

qa_agent_module = importlib.import_module("couchvector.agents.qa_agent")


class FakeQaService:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def answer_question(self, request):
        self.calls.append(request)
        return self.response


class FakeAgent:
    def __init__(self, output):
        self.output = output
        self.run_calls = []

    async def run(self, prompt, deps):
        self.run_calls.append({"prompt": prompt, "deps": deps})
        return SimpleNamespace(output=self.output)


def test_build_agent_prompt_includes_filters():
    request = AnswerQuestionInput(
        question="Where is this documented?",
        source_ids=["blog", "kb"],
        limit=7,
        threshold=0.4,
    )

    prompt = build_agent_prompt(request)
    assert "Where is this documented?" in prompt
    assert "blog, kb" in prompt
    assert "limit: 7" in prompt
    assert "threshold: 0.4" in prompt


@pytest.mark.asyncio
async def test_answer_question_uses_supplied_agent_and_validates_output():
    service = FakeQaService(response={"answer": "unused fallback"})
    deps = QaDependencies(qa_service=service)
    request = AnswerQuestionInput(question="What changed?")
    fake_agent = FakeAgent(
        output={
            "answer": "A QA agent returned this.",
            "citations": ["chunk-1"],
            "used_chunk_ids": ["chunk-1"],
            "source_ids": ["kb"],
        }
    )

    result = await answer_question(request, deps, agent=fake_agent)

    assert result.answer == "A QA agent returned this."
    assert result.used_chunk_ids == ["chunk-1"]
    assert fake_agent.run_calls
    assert service.calls == []


@pytest.mark.asyncio
async def test_answer_question_falls_back_to_service_when_no_agent_available():
    fallback = {
        "answer": "Service fallback answer.",
        "citations": ["chunk-a"],
        "used_chunk_ids": ["chunk-a"],
        "source_ids": ["blog"],
    }
    service = FakeQaService(response=fallback)
    deps = QaDependencies(qa_service=service)

    result = await answer_question(
        AnswerQuestionInput(question="Fallback?"),
        deps,
        agent=None,
    )

    assert result.answer == "Service fallback answer."
    assert len(service.calls) == 1


def test_build_qa_agent_uses_openai_base_url(monkeypatch):
    captured: dict[str, object] = {}

    class FakeProvider:
        def __init__(self, *, api_key=None, base_url=None):
            captured["provider"] = {
                "api_key": api_key,
                "base_url": base_url,
            }

    class FakeModel:
        def __init__(self, model_name, *, provider):
            captured["model"] = {
                "model_name": model_name,
                "provider": provider,
            }

    class FakeAgentCtor:
        def __init__(self, model, **kwargs):
            captured["agent"] = {"model": model, **kwargs}

        def tool(self, fn):
            return fn

    monkeypatch.setattr(qa_agent_module, "Agent", FakeAgentCtor)
    monkeypatch.setattr(qa_agent_module, "OpenAIModel", FakeModel)
    monkeypatch.setattr(qa_agent_module, "OpenAIProvider", FakeProvider)
    monkeypatch.setattr(qa_agent_module.settings, "OPENAI_API_KEY", "")
    monkeypatch.setattr(
        qa_agent_module.settings,
        "OPENAI_BASE_URL",
        "https://llm.example.com/v1",
    )
    monkeypatch.setattr(qa_agent_module.settings, "RAG_CHAT_MODEL", "gpt-compat")

    agent = qa_agent_module._build_qa_agent()

    assert agent is not None
    assert captured["provider"] == {
        "api_key": None,
        "base_url": "https://llm.example.com/v1",
    }
    assert captured["model"]["model_name"] == "gpt-compat"
