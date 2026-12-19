from __future__ import annotations

from typing import Any

from openai import OpenAI

from .schemas import Course, CourseSelection, EntitySelection, GraphExtraction, GraphFact, SourceChunk

MAX_COURSE_RECOMMENDATIONS = 2


class OpenAIGateway:
    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        reasoning_effort: str = "low",
        timeout: float = 60.0,
        client: Any | None = None,
    ) -> None:
        self._client = client or OpenAI(api_key=api_key, timeout=timeout, max_retries=2)
        self._model = model
        # Only reasoning models (gpt-5, o-series) accept this option; leave it empty for e.g. gpt-4o-mini.
        self._options: dict[str, Any] = {"reasoning": {"effort": reasoning_effort}} if reasoning_effort else {}

    def extract_graph(self, *, title: str, chunk_id: str, text: str) -> GraphExtraction:
        response = self._client.responses.parse(
            model=self._model,
            **self._options,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Extract a compact knowledge graph from the source. Use only explicit facts. "
                        "Use canonical names found in the source and resolve aliases within this chunk. "
                        "Relationship endpoints must exactly match names in entities. "
                        "Relationship types must be concise UPPER_SNAKE_CASE. "
                        "Evidence must be a short source-grounded excerpt or faithful paraphrase. "
                        "Return empty lists when no grounded graph fact exists."
                    ),
                },
                {"role": "user", "content": f"Title: {title}\nChunk: {chunk_id}\n\n{text}"},
            ],
            text_format=GraphExtraction,
        )
        if response.output_parsed is None:
            raise RuntimeError("OpenAI returned no parsed graph extraction")
        return response.output_parsed

    def select_entities(self, question: str, catalog: list[str]) -> list[str]:
        if not catalog:
            return []
        response = self._client.responses.parse(
            model=self._model,
            **self._options,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Select all catalog entities that are useful starting points for answering the question. "
                        "Copy exact catalog names only. Do not invent names. Return an empty list when none match."
                    ),
                },
                {"role": "user", "content": "Catalog:\n- " + "\n- ".join(catalog) + f"\n\nQuestion: {question}"},
            ],
            text_format=EntitySelection,
        )
        if response.output_parsed is None:
            raise RuntimeError("OpenAI returned no parsed entity selection")
        catalog_by_key = {name.casefold(): name for name in catalog}
        return list(
            dict.fromkeys(
                catalog_by_key[name.casefold()]
                for name in response.output_parsed.entity_names
                if name.casefold() in catalog_by_key
            )
        )

    def select_course_ids(self, question: str, history: list[str], courses: list[Course]) -> list[str]:
        if not courses:
            return []
        catalog = "\n".join(
            f"- id={course.id}; name={course.title}; duration={course.duration}; "
            f"level={course.level}; skills={', '.join(course.skills)}; careers={', '.join(course.careers)}"
            for course in courses
        )
        history_text = "\n".join(history[-6:]) or "(No previous messages)"
        selection_input = "\n\n".join(
            (
                f"COURSE CATALOG\n{catalog}",
                f"CONVERSATION\n{history_text}",
                f"CURRENT QUESTION\n{question}",
            )
        )
        response = self._client.responses.parse(
            model=self._model,
            **self._options,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Select up to two course IDs that best fit the learner's current question and conversation. "
                        "Use only IDs from the catalog. Do not infer facts that are not in the catalog. "
                        "If the learner has not supplied enough information, choose no IDs."
                    ),
                },
                {
                    "role": "user",
                    "content": selection_input,
                },
            ],
            text_format=CourseSelection,
        )
        if response.output_parsed is None:
            raise RuntimeError("OpenAI returned no parsed course selection")
        allowed = {course.id for course in courses}
        return list(
            dict.fromkeys(course_id for course_id in response.output_parsed.course_ids if course_id in allowed)
        )[:MAX_COURSE_RECOMMENDATIONS]

    def answer(self, question: str, facts: list[GraphFact], sources: list[SourceChunk]) -> str:
        fact_lines = [
            f"- {fact.source} --{fact.relationship}--> {fact.target}; evidence: {fact.evidence} [{fact.chunk_id}]"
            for fact in facts
        ]
        source_lines = [f"[{source.chunk_id}] {source.title}: {source.text}" for source in sources]
        context = "GRAPH FACTS\n" + "\n".join(fact_lines) + "\n\nSOURCE CHUNKS\n" + "\n\n".join(source_lines)
        response = self._client.responses.create(
            model=self._model,
            **self._options,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Answer from the supplied graph facts and source chunks only. "
                        "Explain relevant multi-hop paths when present and cite supporting chunks as [chunk_id]. "
                        "If evidence is insufficient, say what is missing instead of guessing. "
                        "Answer in the same language as the question."
                    ),
                },
                {"role": "user", "content": f"Question: {question}\n\n{context}"},
            ],
        )
        return response.output_text
