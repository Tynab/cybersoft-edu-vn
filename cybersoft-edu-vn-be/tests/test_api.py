import asyncio
import io
import threading

import httpx
import pytest
from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
from openai import APIConnectionError

from app.config import Settings
from app.gateway_errors import AIResponseError
from app.main import create_app
from app.schemas import AdvisorResponse, GraphResponse, IngestResponse, QueryResponse

ADMIN_KEY = "test-admin-key-0123456789"
AUTH = {"X-API-Key": ADMIN_KEY}


class FakeService:
    def __init__(self) -> None:
        self.ingested: list[dict] = []

    def ingest(self, **kwargs):
        self.ingested.append(kwargs)
        return IngestResponse(
            dataset_id=kwargs["dataset_id"], document_id="doc-1", chunks=1, entities=2, relationships=1
        )

    def query(self, payload):
        return QueryResponse(answer="Graph answer", seed_entities=[], facts=[], sources=[])


class FakeStore:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy

    def health(self):
        return self.healthy

    def graph(self, dataset_id, limit):
        return GraphResponse(nodes=[], edges=[])


class FakeAdvisor:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls = 0

    def chat(self, payload):
        self.calls += 1
        if self.error:
            raise self.error
        return AdvisorResponse(answer="Advisor answer", recommendations=[], seed_entities=[], sources=[])


def make_client(*, admin_key: str = ADMIN_KEY, advisor=None, store=None, service=None, **settings) -> TestClient:
    configured = Settings(openai_api_key="test", max_upload_mb=1, admin_api_key=admin_key, **settings)
    app = create_app(
        settings=configured,
        service=service or FakeService(),
        advisor=advisor or FakeAdvisor(),
        store=store or FakeStore(),
    )
    return TestClient(app)


def test_api_health_ingest_and_query() -> None:
    with make_client() as client:
        assert client.get("/health").json() == {"status": "ok", "neo4j": True}
        ingest = client.post(
            "/v1/documents/text",
            json={"dataset_id": "demo", "title": "Demo", "text": "Some graph content"},
            headers=AUTH,
        )
        query = client.post("/v1/query", json={"dataset_id": "demo", "question": "What happened?"}, headers=AUTH)
        graph = client.get("/v1/graph", params={"dataset_id": "demo"}, headers=AUTH)
        courses = client.get("/v1/courses")
        advisor = client.post("/v1/advisor/chat", json={"message": "Tôi muốn học Java"})

    assert ingest.status_code == 201
    assert ingest.json()["document_id"] == "doc-1"
    assert query.status_code == 200
    assert query.json()["answer"] == "Graph answer"
    assert graph.json() == {"nodes": [], "edges": []}
    assert courses.status_code == 200
    assert len(courses.json()) == 4
    assert advisor.json()["answer"] == "Advisor answer"


def test_health_reports_degraded_when_neo4j_is_down() -> None:
    with make_client(store=FakeStore(healthy=False)) as client:
        assert client.get("/health").json() == {"status": "degraded", "neo4j": False}


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("post", "/v1/documents/text", {"json": {"title": "Demo", "text": "content"}}),
        ("post", "/v1/documents/upload", {"files": {"file": ("a.txt", b"hello")}}),
        ("post", "/v1/query", {"json": {"question": "What?"}}),
        ("get", "/v1/graph", {}),
    ],
)
def test_admin_endpoints_require_api_key(method: str, path: str, kwargs: dict) -> None:
    with make_client() as client:
        missing = getattr(client, method)(path, **kwargs)
        wrong = getattr(client, method)(path, headers={"X-API-Key": "wrong-key-wrong-key"}, **kwargs)

    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "X-API-Key"


def test_admin_endpoints_are_disabled_without_configured_key() -> None:
    with make_client(admin_key="") as client:
        response = client.post("/v1/query", json={"question": "What?"}, headers={"X-API-Key": ""})

    assert response.status_code == 503
    assert "ADMIN_API_KEY" in response.json()["detail"]


def test_public_endpoints_do_not_need_api_key() -> None:
    with make_client(admin_key="") as client:
        assert client.get("/v1/courses").status_code == 200
        assert client.post("/v1/advisor/chat", json={"message": "Xin chào"}).status_code == 200


def test_ingest_rejects_blank_text() -> None:
    with make_client() as client:
        response = client.post("/v1/documents/text", json={"title": "Demo", "text": "   \n "}, headers=AUTH)

    assert response.status_code == 422


def test_upload_extracts_text_and_uses_filename_as_title() -> None:
    service = FakeService()
    with make_client(service=service) as client:
        response = client.post(
            "/v1/documents/upload",
            data={"dataset_id": "demo"},
            files={"file": ("notes.md", io.BytesIO("# Ghi chú\n\nNội dung".encode()))},
            headers=AUTH,
        )

    assert response.status_code == 201
    assert service.ingested[0]["title"] == "notes.md"
    assert service.ingested[0]["text"] == "# Ghi chú\n\nNội dung"


def test_upload_rejects_unsupported_corrupt_and_oversized_files() -> None:
    with make_client() as client:
        unsupported = client.post("/v1/documents/upload", files={"file": ("a.exe", b"MZ")}, headers=AUTH)
        corrupt = client.post("/v1/documents/upload", files={"file": ("a.pdf", b"not a pdf")}, headers=AUTH)
        too_big = client.post("/v1/documents/upload", files={"file": ("a.txt", b"x" * (1024 * 1024 + 1))}, headers=AUTH)

    assert unsupported.status_code == 422
    assert "Unsupported file type" in unsupported.json()["detail"]
    assert corrupt.status_code == 422
    assert "Could not read" in corrupt.json()["detail"]
    assert too_big.status_code == 413


def test_upload_validates_form_fields() -> None:
    with make_client() as client:
        response = client.post(
            "/v1/documents/upload",
            data={"dataset_id": "x" * 101},
            files={"file": ("a.txt", b"hello")},
            headers=AUTH,
        )

    assert response.status_code == 422


def test_advisor_only_reads_the_course_catalog_dataset() -> None:
    with make_client() as client:
        default = client.post("/v1/advisor/chat", json={"message": "Hi", "dataset_id": "cybersoft-courses"})
        other = client.post("/v1/advisor/chat", json={"message": "Hi", "dataset_id": "private-hr-docs"})

    assert default.status_code == 200
    assert other.status_code == 422


def test_advisor_is_rate_limited_per_client() -> None:
    advisor = FakeAdvisor()
    with make_client(advisor=advisor, advisor_rate_limit_per_minute=2) as client:
        statuses = [client.post("/v1/advisor/chat", json={"message": "Hi"}).status_code for _ in range(3)]
        limited = client.post("/v1/advisor/chat", json={"message": "Hi"})

    assert statuses == [200, 200, 429]
    assert int(limited.headers["Retry-After"]) >= 1
    assert advisor.calls == 2


def test_upstream_errors_map_to_clear_status_codes() -> None:
    openai_error = APIConnectionError(request=None)  # type: ignore[arg-type]
    with make_client(advisor=FakeAdvisor(openai_error)) as client:
        ai_down = client.post("/v1/advisor/chat", json={"message": "Hi"})
    with make_client(advisor=FakeAdvisor(ServiceUnavailable("down"))) as client:
        db_down = client.post("/v1/advisor/chat", json={"message": "Hi"})

    assert ai_down.status_code == 502
    assert "AI" in ai_down.json()["detail"]
    assert db_down.status_code == 503


def test_cors_allows_configured_origin_only() -> None:
    with make_client(cors_origins=("http://localhost:3000",)) as client:
        allowed = client.options(
            "/v1/advisor/chat",
            headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
        )
        denied = client.options(
            "/v1/advisor/chat",
            headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
        )

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in denied.headers


def test_oversized_json_body_is_rejected_before_the_endpoint_runs() -> None:
    advisor = FakeAdvisor()
    with make_client(advisor=advisor) as client:
        response = client.post(
            "/v1/advisor/chat",
            content=b'{"message": "' + b"x" * (100 * 1024) + b'"}',
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 413
    assert advisor.calls == 0


def test_streamed_body_without_content_length_is_cut_off() -> None:
    def chunks():
        for _ in range(100):
            yield b"x" * 1024

    with make_client() as client:
        response = client.post("/v1/advisor/chat", content=chunks(), headers={"Content-Type": "application/json"})

    assert response.status_code == 413


def test_upload_without_key_is_refused_before_the_file_is_read() -> None:
    big = b"x" * (3 * 1024 * 1024)  # larger than the 1 MB upload limit used in these tests
    with make_client() as client:
        anonymous = client.post("/v1/documents/upload", files={"file": ("a.txt", big)})
        authorised = client.post("/v1/documents/upload", files={"file": ("a.txt", big)}, headers=AUTH)

    assert anonymous.status_code == 401
    assert authorised.status_code == 413


def test_ai_response_errors_map_to_502() -> None:
    class BrokenService(FakeService):
        def ingest(self, **kwargs):
            raise AIResponseError("model output did not match GraphExtraction")

    with make_client(service=BrokenService()) as client:
        response = client.post("/v1/documents/text", json={"title": "T", "text": "x"}, headers=AUTH)

    assert response.status_code == 502
    assert "GraphExtraction" not in response.json()["detail"]


def test_global_advisor_limit_applies_across_clients() -> None:
    with make_client(advisor_rate_limit_per_minute=100, advisor_global_rate_limit_per_minute=2) as client:
        statuses = [client.post("/v1/advisor/chat", json={"message": "Hi"}).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


def test_busy_advisor_returns_503_and_health_still_answers() -> None:
    entered = threading.Event()
    release = threading.Event()

    class SlowAdvisor(FakeAdvisor):
        def chat(self, payload):
            entered.set()
            release.wait(5)
            return super().chat(payload)

    settings = Settings(openai_api_key="test", admin_api_key=ADMIN_KEY, advisor_max_concurrency=1)
    app = create_app(settings=settings, service=FakeService(), advisor=SlowAdvisor(), store=FakeStore())

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                first = asyncio.create_task(client.post("/v1/advisor/chat", json={"message": "Hi"}))
                await asyncio.to_thread(entered.wait, 5)
                busy = await client.post("/v1/advisor/chat", json={"message": "Hi"})
                health = await client.get("/health")
                release.set()
                return (await first).status_code, busy, health

    first_status, busy, health = asyncio.run(scenario())

    assert first_status == 200
    assert busy.status_code == 503
    assert busy.headers["Retry-After"] == "10"
    assert health.json()["status"] == "ok"
