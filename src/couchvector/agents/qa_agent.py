from dataclasses import dataclass
from typing import Any

from couchvector.schemas.qa import AnswerQuestionInput, AnswerQuestionOutput
from couchvector.services.qa_service import QAService
from couchvector.settings import settings

from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

@dataclass
class QaDependencies:
    qa_service: QAService


def _build_qa_agent() -> Any:
    if not settings.openai.api_key and not settings.openai.base_url:
        return None

    provider = OpenAIProvider(
        api_key=settings.openai.api_key or None,
        base_url=settings.openai.base_url or None,
    )
    model = OpenAIChatModel(settings.rag.chat_model, provider=provider)

    agent = Agent(
        model,
        deps_type=QaDependencies,
        output_type=AnswerQuestionOutput,
        system_prompt=(
            "You are a grounded QA interface for CouchVector. "
            "Use the `answer_from_local_context` tool exactly once. "
            "Return the tool result as-is without adding extra facts."
        ),
    )

    @agent.tool
    async def answer_from_local_context(
        ctx: RunContext[QaDependencies],
        question: str,
        source_ids: list[str] | None = None,
        limit: int = 8,
        threshold: float = 0.25,
    ) -> AnswerQuestionOutput:
        request = AnswerQuestionInput(
            question=question,
            source_ids=source_ids,
            limit=limit,
            threshold=threshold,
        )
        return await ctx.deps.qa_service.answer_question(request)

    return agent


qa_agent = _build_qa_agent()


def build_agent_prompt(request: AnswerQuestionInput) -> str:
    source_filter_text = ", ".join(request.source_ids or [])
    return (
        "Answer the question using the local retrieval tool.\n"
        f"question: {request.question}\n"
        f"source_ids: {source_filter_text}\n"
        f"limit: {request.limit}\n"
        f"threshold: {request.threshold}"
    )


async def answer_question(
    request: AnswerQuestionInput,
    deps: QaDependencies,
    *,
    agent: Any = None,
) -> AnswerQuestionOutput:
    selected_agent = agent if agent is not None else qa_agent
    if selected_agent is None:
        # Fallback for environments where pydantic-ai is not installed yet.
        fallback = await deps.qa_service.answer_question(request)
        return AnswerQuestionOutput.model_validate(fallback)

    result = await selected_agent.run(build_agent_prompt(request), deps=deps)
    output = getattr(result, "output", result)
    return AnswerQuestionOutput.model_validate(output)
