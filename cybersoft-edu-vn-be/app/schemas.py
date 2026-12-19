from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _clip(limit: int):
    """Trim and truncate model output instead of rejecting it.

    These models are sent to OpenAI as the structured-output schema. Strict mode does not enforce
    string lengths, so length limits here would turn a slightly long answer into a failed ingest.
    """

    def clip(value: str) -> str:
        return " ".join(value.split())[:limit]

    return AfterValidator(clip)


class Entity(StrictModel):
    name: Annotated[str, _clip(300)]
    type: Annotated[str, _clip(80)]
    description: Annotated[str, _clip(1_000)]


class Relationship(StrictModel):
    source: Annotated[str, _clip(300)]
    type: str
    target: Annotated[str, _clip(300)]
    evidence: Annotated[str, _clip(2_000)]

    @field_validator("type")
    @classmethod
    def normalize_type(cls, value: str) -> str:
        normalized = "_".join(value.strip().upper().split())
        return normalized[:100]


class GraphExtraction(StrictModel):
    entities: list[Entity]
    relationships: list[Relationship]


class EntitySelection(StrictModel):
    entity_names: list[str]


MAX_DOCUMENT_CHARS = 1_000_000


class TextDocumentRequest(StrictModel):
    dataset_id: str = Field(default="default", min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=MAX_DOCUMENT_CHARS)
    document_id: str | None = Field(default=None, max_length=200)

    @field_validator("title", "text")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class IngestResponse(StrictModel):
    dataset_id: str
    document_id: str
    chunks: int
    entities: int
    relationships: int


class QueryRequest(StrictModel):
    dataset_id: str = Field(default="default", min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=8_000)
    max_hops: int = Field(default=3, ge=1, le=5)
    max_facts: int = Field(default=40, ge=1, le=100)
    max_chunks: int = Field(default=8, ge=1, le=20)


class GraphFact(StrictModel):
    source: str
    relationship: str
    target: str
    evidence: str
    chunk_id: str


class SourceChunk(StrictModel):
    chunk_id: str
    document_id: str
    title: str
    text: str


class QueryResponse(StrictModel):
    answer: str
    seed_entities: list[str]
    facts: list[GraphFact]
    sources: list[SourceChunk]


class GraphNode(StrictModel):
    id: str
    name: str
    type: str
    description: str


class GraphEdge(StrictModel):
    source: str
    target: str
    type: str
    evidence: str
    chunk_id: str


class GraphResponse(StrictModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class HealthResponse(StrictModel):
    status: Literal["ok", "degraded"]
    neo4j: bool


class Course(StrictModel):
    id: str
    title: str
    short_description: str
    duration: str
    level: str
    accent: str
    skills: list[str]
    careers: list[str]


MAX_ADVISOR_MESSAGE_CHARS = 2_000
MAX_ADVISOR_HISTORY = 8


class ChatMessage(StrictModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_ADVISOR_MESSAGE_CHARS)


class AdvisorRequest(StrictModel):
    # The public advisor only ever reads the curated course catalog, never uploaded datasets.
    dataset_id: Literal["cybersoft-courses"] = "cybersoft-courses"
    message: str = Field(min_length=1, max_length=MAX_ADVISOR_MESSAGE_CHARS)
    history: list[ChatMessage] = Field(default_factory=list, max_length=MAX_ADVISOR_HISTORY)


class AdvisorRecommendation(StrictModel):
    course: Course
    reason: str


class AdvisorResponse(StrictModel):
    answer: str
    recommendations: list[AdvisorRecommendation]
    seed_entities: list[str]
    sources: list[SourceChunk]


class CourseSelection(StrictModel):
    course_ids: list[str]
