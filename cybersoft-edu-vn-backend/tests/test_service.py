from app.schemas import Entity, GraphExtraction, GraphFact, QueryRequest, Relationship, SourceChunk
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
