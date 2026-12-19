from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas import AdvisorResponse, GraphResponse, IngestResponse, QueryResponse


class FakeService:
    def ingest(self, **kwargs):
        return IngestResponse(
            dataset_id=kwargs["dataset_id"], document_id="doc-1", chunks=1, entities=2, relationships=1
        )

    def query(self, payload):
        return QueryResponse(answer="Graph answer", seed_entities=[], facts=[], sources=[])


class FakeStore:
    def health(self):
        return True

    def graph(self, dataset_id, limit):
        return GraphResponse(nodes=[], edges=[])


class FakeAdvisor:
    def chat(self, payload):
        return AdvisorResponse(answer="Advisor answer", recommendations=[], seed_entities=[], sources=[])


def test_api_health_ingest_and_query() -> None:
    settings = Settings(openai_api_key="test", max_upload_mb=1)
    app = create_app(settings=settings, service=FakeService(), advisor=FakeAdvisor(), store=FakeStore())

    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok", "neo4j": True}
        ingest = client.post(
            "/v1/documents/text", json={"dataset_id": "demo", "title": "Demo", "text": "Some graph content"}
        )
        query = client.post("/v1/query", json={"dataset_id": "demo", "question": "What happened?"})
        courses = client.get("/v1/courses")
        advisor = client.post("/v1/advisor/chat", json={"message": "Tôi muốn học Java"})

    assert ingest.status_code == 201
    assert ingest.json()["document_id"] == "doc-1"
    assert query.status_code == 200
    assert query.json()["answer"] == "Graph answer"
    assert courses.status_code == 200
    assert len(courses.json()) == 4
    assert advisor.json()["answer"] == "Advisor answer"
