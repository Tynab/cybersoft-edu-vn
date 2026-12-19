from __future__ import annotations

import hmac
import logging
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j.exceptions import DriverError, Neo4jError
from openai import OpenAIError

from .config import COURSE_DATASET_ID, Settings
from .course_catalog import get_courses
from .file_loader import UnreadableDocumentError, extract_text
from .rate_limit import SlidingWindowRateLimiter
from .schemas import (
    AdvisorRequest,
    AdvisorResponse,
    Course,
    GraphResponse,
    HealthResponse,
    IngestResponse,
    QueryRequest,
    QueryResponse,
    TextDocumentRequest,
)
from .service import CourseAdvisorService, GraphRAGService

logger = logging.getLogger(__name__)

API_KEY_HEADER = "X-API-Key"


def create_app(
    *,
    settings: Settings | None = None,
    service: GraphRAGService | None = None,
    advisor: CourseAdvisorService | None = None,
    store: Any | None = None,
) -> FastAPI:
    configured = settings or Settings.from_env()
    advisor_limiter = SlidingWindowRateLimiter(configured.advisor_rate_limit_per_minute)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        owns_dependencies = service is None
        if owns_dependencies:
            configured.validate()
            if not configured.admin_api_key:
                logger.warning("ADMIN_API_KEY is not set: document ingest, query and graph endpoints are disabled.")
            from .graph_store import Neo4jGraphStore
            from .openai_gateway import OpenAIGateway

            active_store = Neo4jGraphStore(
                configured.neo4j_uri,
                configured.neo4j_username,
                configured.neo4j_password,
                configured.neo4j_database,
            )
            await run_in_threadpool(active_store.initialize_schema)
            if configured.seed_course_catalog:
                from .seed import seed_course_catalog

                await run_in_threadpool(seed_course_catalog, active_store, COURSE_DATASET_ID)
            active_service = GraphRAGService(
                active_store,
                OpenAIGateway(
                    configured.openai_api_key,
                    configured.openai_model,
                    reasoning_effort=configured.openai_reasoning_effort,
                    timeout=configured.openai_timeout_seconds,
                ),
                configured.chunk_size,
                configured.chunk_overlap,
            )
            active_advisor = CourseAdvisorService(active_service, active_service.ai)
        else:
            active_store = store
            active_service = service
            active_advisor = advisor or CourseAdvisorService(active_service, active_service.ai)

        app.state.store = active_store
        app.state.service = active_service
        app.state.advisor = active_advisor
        try:
            yield
        finally:
            if owns_dependencies:
                await run_in_threadpool(active_store.close)

    app = FastAPI(
        title="CyberSoft Course Advisor API",
        version="1.1.0",
        description="Graph RAG với OpenAI Structured Outputs và truy vấn nhiều bước trên Neo4j.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(configured.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", API_KEY_HEADER],
    )

    @app.exception_handler(OpenAIError)
    async def openai_error_handler(_: Request, exc: OpenAIError) -> JSONResponse:
        logger.error("OpenAI request failed: %s", exc)
        return JSONResponse(
            status_code=502, content={"detail": "Dịch vụ AI tạm thời không phản hồi. Vui lòng thử lại."}
        )

    @app.exception_handler(Neo4jError)
    @app.exception_handler(DriverError)
    async def neo4j_error_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Neo4j request failed: %s", exc)
        return JSONResponse(status_code=503, content={"detail": "Cơ sở dữ liệu graph tạm thời không khả dụng."})

    def require_admin(x_api_key: Annotated[str | None, Header(alias=API_KEY_HEADER)] = None) -> None:
        if not configured.admin_api_key:
            raise HTTPException(status_code=503, detail="Endpoint này đã tắt vì server chưa cấu hình ADMIN_API_KEY.")
        if not x_api_key or not hmac.compare_digest(x_api_key.encode(), configured.admin_api_key.encode()):
            raise HTTPException(
                status_code=401,
                detail="Thiếu hoặc sai API key.",
                headers={"WWW-Authenticate": API_KEY_HEADER},
            )

    def limit_advisor(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        retry_after = advisor_limiter.retry_after(client)
        if retry_after is not None:
            raise HTTPException(
                status_code=429,
                detail="Bạn gửi câu hỏi hơi nhanh. Vui lòng đợi một chút rồi thử lại.",
                headers={"Retry-After": str(retry_after)},
            )

    admin = [Depends(require_admin)]

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health(request: Request) -> HealthResponse:
        graph_store = request.app.state.store
        neo4j_ok = bool(graph_store and await run_in_threadpool(graph_store.health))
        return HealthResponse(status="ok" if neo4j_ok else "degraded", neo4j=neo4j_ok)

    @app.post(
        "/v1/documents/text",
        response_model=IngestResponse,
        status_code=201,
        tags=["documents"],
        dependencies=admin,
    )
    async def ingest_text(payload: TextDocumentRequest, request: Request) -> IngestResponse:
        try:
            return await run_in_threadpool(
                request.app.state.service.ingest,
                dataset_id=payload.dataset_id,
                title=payload.title,
                text=payload.text,
                document_id=payload.document_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post(
        "/v1/documents/upload",
        response_model=IngestResponse,
        status_code=201,
        tags=["documents"],
        dependencies=admin,
    )
    async def upload_document(
        request: Request,
        file: Annotated[UploadFile, File(...)],
        dataset_id: Annotated[str, Form(min_length=1, max_length=100)] = "default",
        document_id: Annotated[str | None, Form(max_length=200)] = None,
        title: Annotated[str | None, Form(max_length=300)] = None,
    ) -> IngestResponse:
        max_bytes = configured.max_upload_mb * 1024 * 1024
        content = await file.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HTTPException(status_code=413, detail=f"File vượt quá {configured.max_upload_mb} MB")
        try:
            text = await run_in_threadpool(extract_text, file.filename or "", content)
            return await run_in_threadpool(
                request.app.state.service.ingest,
                dataset_id=dataset_id,
                title=(title or "").strip() or file.filename or "Untitled document",
                text=text,
                document_id=document_id,
            )
        except (ValueError, UnreadableDocumentError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/v1/query", response_model=QueryResponse, tags=["query"], dependencies=admin)
    async def query_graph_rag(payload: QueryRequest, request: Request) -> QueryResponse:
        return await run_in_threadpool(request.app.state.service.query, payload)

    @app.get("/v1/courses", response_model=list[Course], tags=["courses"])
    async def list_courses() -> list[Course]:
        return get_courses()

    @app.post(
        "/v1/advisor/chat",
        response_model=AdvisorResponse,
        tags=["advisor"],
        dependencies=[Depends(limit_advisor)],
    )
    async def advisor_chat(payload: AdvisorRequest, request: Request) -> AdvisorResponse:
        return await run_in_threadpool(request.app.state.advisor.chat, payload)

    @app.get("/v1/graph", response_model=GraphResponse, tags=["graph"], dependencies=admin)
    async def get_graph(
        request: Request,
        dataset_id: Annotated[str, Query(min_length=1, max_length=100)] = "default",
        limit: Annotated[int, Query(ge=1, le=2_000)] = 500,
    ) -> GraphResponse:
        return await run_in_threadpool(lambda: request.app.state.store.graph(dataset_id=dataset_id, limit=limit))

    return app


app = create_app()
