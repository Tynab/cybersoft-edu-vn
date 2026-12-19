import pytest

from app.keys import entity_key
from app.schemas import (
    MAX_DOCUMENT_CHARS,
    Entity,
    GraphExtraction,
    GraphFact,
    QueryRequest,
    Relationship,
    SourceChunk,
)
from app.service import GraphRAGService


class FakeAI:
    def extract_graph(self, **kwargs):
        return GraphExtraction(
            entities=[
                Entity(name="PrismaticAI", type="Organization", description="Công ty"),
                Entity(name="SwiftRun Pro", type="Product", description="Sản phẩm"),
            ],
            relationships=[
                Relationship(
                    source="PrismaticAI",
                    type="launches",
                    target="SwiftRun Pro",
                    evidence="PrismaticAI ra mắt SwiftRun Pro",
                )
            ],
        )

    def select_entities(self, question, catalog):
        return ["SwiftRun Pro"]

    def answer(self, question, facts, sources):
        return "PrismaticAI ra mắt SwiftRun Pro [doc-1:chunk:0001]."


class FakeStore:
    def __init__(self):
        self.saved = None

    def replace_document(self, **kwargs):
        self.saved = kwargs

    def entity_catalog(self, dataset_id, limit=1000):
        return ["PrismaticAI", "SwiftRun Pro"]

    def retrieve(self, **kwargs):
        return (
            [
                GraphFact(
                    source="PrismaticAI",
                    relationship="LAUNCHES",
                    target="SwiftRun Pro",
                    evidence="Ra mắt",
                    chunk_id="doc-1:chunk:0001",
                )
            ],
            [
                SourceChunk(
                    chunk_id="doc-1:chunk:0001",
                    document_id="doc-1",
                    title="Demo",
                    text="PrismaticAI ra mắt SwiftRun Pro",
                )
            ],
        )


def test_ingest_normalizes_graph_and_persists() -> None:
    store = FakeStore()
    service = GraphRAGService(store, FakeAI(), chunk_size=200, chunk_overlap=20)

    result = service.ingest(
        dataset_id="demo", document_id="doc-1", title="Demo", text="PrismaticAI ra mắt SwiftRun Pro."
    )

    assert result.relationships == 1
    assert result.entities == 2
    assert store.saved["chunks"][0]["relationships"][0]["type"] == "LAUNCHES"
    assert store.saved["chunks"][0]["relationships"][0]["source_key"] == "prismaticai"


def test_query_returns_graph_evidence() -> None:
    service = GraphRAGService(FakeStore(), FakeAI())

    result = service.query(QueryRequest(dataset_id="demo", question="Ai ra mắt SwiftRun Pro?"))

    assert result.seed_entities == ["SwiftRun Pro"]
    assert len(result.facts) == 1
    assert "[doc-1:chunk:0001]" in result.answer


class EmptyAI(FakeAI):
    def select_entities(self, question, catalog):
        return []


class NoSourceStore(FakeStore):
    def retrieve(self, **kwargs):
        return [], []


class MessyAI(FakeAI):
    def extract_graph(self, **kwargs):
        return GraphExtraction(
            entities=[
                Entity(name="Spring Boot", type="Skill", description="Framework"),
                Entity(name="  spring   BOOT ", type="Skill", description="Duplicate"),
                Entity(name="Java", type="Language", description="Ngôn ngữ"),
            ],
            relationships=[
                Relationship(source="java", type="used by", target="SPRING BOOT", evidence="Java dùng cho Spring"),
                Relationship(source="Java", type="RELATES", target="Kotlin", evidence="Kotlin không có trong entities"),
            ],
        )


def test_ingest_deduplicates_entities_and_drops_dangling_relationships() -> None:
    store = FakeStore()
    service = GraphRAGService(store, MessyAI(), chunk_size=200, chunk_overlap=20)

    result = service.ingest(dataset_id="demo", title="Demo", text="Java và Spring Boot.")

    chunk = store.saved["chunks"][0]
    assert result.entities == 2
    assert [entity["key"] for entity in chunk["entities"]] == ["spring boot", "java"]
    assert chunk["relationships"] == [
        {
            "source": "Java",
            "type": "USED_BY",
            "target": "Spring Boot",
            "evidence": "Java dùng cho Spring",
            "source_key": "java",
            "target_key": "spring boot",
        }
    ]


def test_ingest_builds_safe_document_ids() -> None:
    store = FakeStore()
    service = GraphRAGService(store, FakeAI())

    explicit = service.ingest(dataset_id="d", title="T", text="Nội dung", document_id="Báo cáo Q1/2026 ✓")
    derived = service.ingest(dataset_id="d", title="T", text="Nội dung")
    derived_again = service.ingest(dataset_id="d", title="T", text="Nội dung")

    assert explicit.document_id == "Bao-cao-Q1-2026"
    assert derived.document_id.startswith("doc-")
    assert derived.document_id == derived_again.document_id


def test_ingest_rejects_blank_and_oversized_text() -> None:
    service = GraphRAGService(FakeStore(), FakeAI())

    with pytest.raises(ValueError, match="no text"):
        service.ingest(dataset_id="d", title="T", text=" \n ")
    with pytest.raises(ValueError, match="too long"):
        service.ingest(dataset_id="d", title="T", text="x" * (MAX_DOCUMENT_CHARS + 1))


def test_query_without_matching_entities_or_sources_does_not_call_answer() -> None:
    no_seed = GraphRAGService(FakeStore(), EmptyAI()).query(QueryRequest(question="?"))
    no_source = GraphRAGService(NoSourceStore(), FakeAI()).query(QueryRequest(question="?"))

    assert no_seed.seed_entities == []
    assert "Không tìm thấy entity" in no_seed.answer
    assert no_source.seed_entities == ["SwiftRun Pro"]
    assert no_source.sources == []


def test_entity_key_normalizes_case_width_and_spacing() -> None:
    assert entity_key("  ＪＡＶＡ   Spring ") == "java spring"
