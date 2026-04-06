import json
import logging
from collections.abc import Iterable
from typing import Any

from openai import AsyncOpenAI
from sqlalchemy.orm import Session

from couchvector.schemas.qa import (
    AnswerQuestionInput,
    AnswerQuestionOutput,
    RetrievedChunk,
)
from couchvector.services.application.retrieval import RetrievalService
from couchvector.services.text_embedder import embed_text
from couchvector.settings import settings

logger = logging.getLogger(__name__)


class QAService:
    def __init__(
        self,
        db: Session | None = None,
        ai_client: AsyncOpenAI | None = None,
        api_key: str | None = None,
        chat_model: str | None = None,
        reasoning_effort: str | None = None,
        retrieval_service: RetrievalService | None = None,
        embed_text_fn=embed_text,
        doc_model=None,
        context_char_limit: int = 12_000,
    ):
        self.chat_model = chat_model or settings.rag.chat_model
        if not self.chat_model:
            raise ValueError("RAG_CHAT_MODEL must be set to use QAService")
        self.reasoning_effort = reasoning_effort or settings.rag.reasoning_effort
        if ai_client is None:
            key = api_key or settings.openai.api_key
            base_url = settings.openai.base_url or None
            if not key and not base_url:
                raise ValueError(
                    "OPENAI_API_KEY must be set to use QAService unless OPENAI_BASE_URL is configured"
                )
            ai_client = AsyncOpenAI(api_key=key or None, base_url=base_url)
        self.ai_client = ai_client
        if retrieval_service is None:
            if db is None:
                raise ValueError("db or retrieval_service must be provided")
            retrieval_service = RetrievalService(
                db=db, embed_text_fn=embed_text_fn, doc_model=doc_model
            )
        self.retrieval_service = retrieval_service
        self.context_char_limit = context_char_limit

    def retrieve_chunks(self, request: AnswerQuestionInput) -> list[RetrievedChunk]:
        return self.retrieval_service.retrieve_chunks(
            query=request.question,
            source_ids=request.source_ids,
            limit=request.limit,
            threshold=request.threshold,
        )

    def build_grounded_context(self, chunks: Iterable[RetrievedChunk]) -> str:
        blocks: list[str] = []
        total_chars = 0

        for chunk in chunks:
            metadata = chunk.metadata or {}
            content_snippet = chunk.content.strip()
            if len(content_snippet) > 1000:
                content_snippet = f"{content_snippet[:1000]}..."

            block = (
                f"[chunk_id={chunk.chunk_id}]\n"
                f"source_id={chunk.source_id}\n"
                f"external_id={chunk.external_id}\n"
                f"title={chunk.title or 'N/A'}\n"
                f"slug={chunk.slug or 'N/A'}\n"
                f"similarity={chunk.similarity:.4f}\n"
                f"tags={metadata.get('tags', [])}\n"
                f"content={content_snippet}\n"
            )

            if total_chars + len(block) > self.context_char_limit:
                if not blocks:
                    blocks.append(block[: self.context_char_limit])
                break
            blocks.append(block)
            total_chars += len(block)

        return "\n---\n".join(blocks) if blocks else "No relevant context retrieved."

    async def answer_question(
        self, request: AnswerQuestionInput
    ) -> AnswerQuestionOutput:
        chunks = self.retrieve_chunks(request)
        if not chunks:
            return AnswerQuestionOutput(
                answer="I do not have enough relevant context to answer this question.",
                confidence_note="No matching chunks found in the local vector store.",
            )

        context = self.build_grounded_context(chunks)
        model_output = await self._synthesize_answer(
            question=request.question, grounded_context=context
        )
        return self._normalize_answer(model_output=model_output, chunks=chunks)

    async def _synthesize_answer(
        self, question: str, grounded_context: str
    ) -> dict[str, Any]:
        system_prompt = (
            "You answer questions using only the provided context. "
            "If the context is insufficient, say so clearly. "
            "Return ONLY valid JSON with keys: "
            "answer (string), citations (array of chunk ids), "
            "used_chunk_ids (array of chunk ids), confidence_note (optional string)."
        )
        user_prompt = (
            f"Question:\n{question}\n\n"
            f"Context:\n{grounded_context}\n\n"
            "Remember: use only context evidence and cite chunk ids."
        )

        kwargs: dict[str, Any] = {
            "model": self.chat_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort

        response = await self.ai_client.chat.completions.create(**kwargs)
        content = (response.choices[0].message.content or "").strip()
        if not content:
            return {}
        return self._extract_json_payload(content)

    def _normalize_answer(
        self, model_output: dict[str, Any], chunks: list[RetrievedChunk]
    ) -> AnswerQuestionOutput:
        known_chunk_ids = {chunk.chunk_id for chunk in chunks}
        citations = self._normalize_string_list(model_output.get("citations"))
        used_chunk_ids = self._normalize_string_list(model_output.get("used_chunk_ids"))
        used_chunk_ids = [
            chunk_id for chunk_id in used_chunk_ids if chunk_id in known_chunk_ids
        ]

        if not used_chunk_ids:
            used_chunk_ids = [
                chunk_id for chunk_id in citations if chunk_id in known_chunk_ids
            ]
        if not citations:
            citations = used_chunk_ids[:]

        used_sources = sorted(
            {
                chunk.source_id
                for chunk in chunks
                if chunk.chunk_id in set(used_chunk_ids)
            }
        )
        if not used_sources:
            used_sources = sorted({chunk.source_id for chunk in chunks})

        answer = str(model_output.get("answer") or "").strip()
        if not answer:
            answer = (
                "I could not synthesize a reliable answer from the retrieved context."
            )

        confidence_note = model_output.get("confidence_note")
        if confidence_note is not None:
            confidence_note = str(confidence_note).strip() or None

        return AnswerQuestionOutput(
            answer=answer,
            citations=citations,
            used_chunk_ids=used_chunk_ids,
            source_ids=used_sources,
            confidence_note=confidence_note,
        )

    def _extract_json_payload(self, raw_text: str) -> dict[str, Any]:
        try:
            parsed = json.loads(raw_text)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            pass

        start = raw_text.find("{")
        end = raw_text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            logger.warning("QA model response did not include parseable JSON.")
            return {}

        snippet = raw_text[start : end + 1]
        try:
            parsed = json.loads(snippet)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            logger.warning("QA model JSON parse failed for extracted snippet.")
            return {}

    def _normalize_string_list(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item) for item in value if str(item).strip()]
        return []
