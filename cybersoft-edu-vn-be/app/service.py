from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any, Protocol

from .chunking import chunk_text
from .course_catalog import course_by_id, get_courses
from .keys import entity_key
from .schemas import (
    MAX_DOCUMENT_CHARS,
    AdvisorRecommendation,
    AdvisorRequest,
    AdvisorResponse,
    Course,
    GraphExtraction,
    IngestResponse,
    QueryRequest,
    QueryResponse,
)


class AIGateway(Protocol):
    def extract_graph(self, *, title: str, chunk_id: str, text: str) -> GraphExtraction: ...
    def select_entities(self, question: str, catalog: list[str]) -> list[str]: ...
    def answer(self, question: str, facts: list[Any], sources: list[Any], *, cite_sources: bool = True) -> str: ...
    def select_course_ids(self, question: str, history: list[str], courses: list[Course]) -> list[str]: ...


class GraphStore(Protocol):
    def replace_document(
        self, *, dataset_id: str, document_id: str, title: str, chunks: list[dict[str, Any]]
    ) -> None: ...
    def entity_catalog(self, dataset_id: str, question: str | None = None, limit: int = 1_000) -> list[str]: ...
    def retrieve(
        self, *, dataset_id: str, seed_names: list[str], max_hops: int, max_facts: int, max_chunks: int
    ) -> tuple[list[Any], list[Any]]: ...


class GraphRAGService:
    def __init__(self, store: GraphStore, ai: AIGateway, chunk_size: int = 1_200, chunk_overlap: int = 200) -> None:
        self._store = store
        self._ai = ai
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

    @property
    def ai(self) -> AIGateway:
        return self._ai

    def ingest(self, *, dataset_id: str, title: str, text: str, document_id: str | None = None) -> IngestResponse:
        if not text.strip():
            raise ValueError("The document contains no text")
        if len(text) > MAX_DOCUMENT_CHARS:
            raise ValueError(f"The document is too long (max {MAX_DOCUMENT_CHARS:,} characters)")
        doc_id = _document_id(document_id, title, text)
        chunks = chunk_text(doc_id, text, self._chunk_size, self._chunk_overlap)
        prepared: list[dict[str, Any]] = []
        entity_keys: set[str] = set()
        relationship_count = 0

        for chunk in chunks:
            extraction = _normalize_extraction(
                self._ai.extract_graph(title=title, chunk_id=chunk.chunk_id, text=chunk.text)
            )
            entities = [{**entity.model_dump(), "key": entity_key(entity.name)} for entity in extraction.entities]
            relationships = [
                {
                    **relationship.model_dump(),
                    "source_key": entity_key(relationship.source),
                    "target_key": entity_key(relationship.target),
                }
                for relationship in extraction.relationships
            ]
            entity_keys.update(entity["key"] for entity in entities)
            relationship_count += len(relationships)
            prepared.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "index": chunk.index,
                    "text": chunk.text,
                    "entities": entities,
                    "relationships": relationships,
                }
            )

        self._store.replace_document(
            dataset_id=dataset_id,
            document_id=doc_id,
            title=title,
            chunks=prepared,
        )
        return IngestResponse(
            dataset_id=dataset_id,
            document_id=doc_id,
            chunks=len(chunks),
            entities=len(entity_keys),
            relationships=relationship_count,
        )

    def query(self, request: QueryRequest) -> QueryResponse:
        catalog = self._store.entity_catalog(request.dataset_id, question=request.question)
        seeds = self._ai.select_entities(request.question, catalog)
        if not seeds:
            return QueryResponse(
                answer="Không tìm thấy entity phù hợp trong knowledge graph để trả lời câu hỏi.",
                seed_entities=[],
                facts=[],
                sources=[],
            )
        facts, sources = self._store.retrieve(
            dataset_id=request.dataset_id,
            seed_names=seeds,
            max_hops=request.max_hops,
            max_facts=request.max_facts,
            max_chunks=request.max_chunks,
        )
        if not sources:
            return QueryResponse(
                answer="Knowledge graph chưa có đủ bằng chứng nguồn để trả lời câu hỏi.",
                seed_entities=seeds,
                facts=facts,
                sources=[],
            )
        return QueryResponse(
            answer=self._ai.answer(request.question, facts, sources),
            seed_entities=seeds,
            facts=facts,
            sources=sources,
        )

    def answer_from_entities(self, *, question: str, dataset_id: str, seed_names: list[str]) -> QueryResponse:
        facts, sources = self._store.retrieve(
            dataset_id=dataset_id,
            seed_names=seed_names,
            # Course facts sit one hop from the course node. More hops pull in other courses through
            # shared skills (Docker, Cloud, ...) and crowd out the courses that were actually selected.
            max_hops=1,
            max_facts=40,
            max_chunks=8,
        )
        if not sources:
            return QueryResponse(
                answer="Knowledge graph chưa có bằng chứng nguồn cho các khóa học được chọn.",
                seed_entities=seed_names,
                facts=facts,
                sources=[],
            )
        return QueryResponse(
            answer=self._ai.answer(question, facts, sources, cite_sources=False),
            seed_entities=seed_names,
            facts=facts,
            sources=sources,
        )


class CourseAdvisorService:
    def __init__(self, graph_rag: GraphRAGService, ai: AIGateway) -> None:
        self._graph_rag = graph_rag
        self._ai = ai

    def chat(self, request: AdvisorRequest) -> AdvisorResponse:
        courses = get_courses()
        history = [f"{message.role}: {message.content}" for message in request.history]
        selected_ids = self._ai.select_course_ids(request.message, history, courses)
        if not selected_ids:
            return AdvisorResponse(
                answer=(
                    "Mình có thể giúp bạn chọn lộ trình. Bạn cho mình biết thêm: bạn đã biết lập trình/chuyên môn gì, "
                    "mục tiêu nghề nghiệp và thời gian muốn học nhé."
                ),
                recommendations=[],
                seed_entities=[],
                sources=[],
            )

        selected_courses = [course for course_id in selected_ids if (course := course_by_id(course_id))]
        answer_question = _advisor_question(request.message, history)
        graph_answer = self._graph_rag.answer_from_entities(
            question=answer_question,
            dataset_id=request.dataset_id,
            seed_names=[course.title for course in selected_courses],
        )
        recommendations = [
            AdvisorRecommendation(
                course=course,
                reason=(
                    f"Phù hợp với định hướng {', '.join(course.careers[:2])} và các kỹ năng "
                    f"{', '.join(course.skills[:3])}."
                ),
            )
            for course in selected_courses
        ]
        return AdvisorResponse(
            answer=graph_answer.answer,
            recommendations=recommendations,
            seed_entities=graph_answer.seed_entities,
            sources=graph_answer.sources,
        )


def _document_id(value: str | None, title: str, text: str) -> str:
    if value:
        normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
        safe = re.sub(r"[^a-zA-Z0-9._-]+", "-", normalized).strip("-")
        if safe:
            return safe[:200]
    digest = hashlib.sha256(f"{title}\0{text}".encode()).hexdigest()[:16]
    return f"doc-{digest}"


def _normalize_extraction(extraction: GraphExtraction) -> GraphExtraction:
    entities_by_key = {}
    for entity in extraction.entities:
        key = entity_key(entity.name)
        if key and key not in entities_by_key:
            entities_by_key[key] = entity

    relationships = []
    for relationship in extraction.relationships:
        source = entities_by_key.get(entity_key(relationship.source))
        target = entities_by_key.get(entity_key(relationship.target))
        if source is None or target is None or not relationship.type:
            continue
        relationships.append(relationship.model_copy(update={"source": source.name, "target": target.name}))
    return GraphExtraction(entities=list(entities_by_key.values()), relationships=relationships)


def _advisor_question(message: str, history: list[str]) -> str:
    recent_history = "\n".join(history[-4:])
    return (
        "Bạn là tư vấn viên khóa học. Chỉ tư vấn dựa trên graph facts và source chunks được cung cấp. "
        "Trả lời trực tiếp, nêu rõ mức độ phù hợp, lý do và một câu hỏi tiếp theo nếu còn thiếu thông tin. "
        "Không cam kết việc làm hoặc bịa thêm chương trình học.\n\n"
        f"Lịch sử gần đây:\n{recent_history or '(không có)'}\n\nCâu hỏi hiện tại: {message}"
    )
