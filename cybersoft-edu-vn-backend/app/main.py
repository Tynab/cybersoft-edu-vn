from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .course_catalog import get_courses
from .file_loader import extract_text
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


def create_app(
    *,
    settings: Settings | None = None,
    service: GraphRAGService | None = None,
    advisor: CourseAdvisorService | None = None,
    store: Any | None = None,
) -> FastAPI:
    configured = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        owns_dependencies = service is None
        if owns_dependencies:
            configured.validate()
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

                await run_in_threadpool(seed_course_catalog, active_store, "cybersoft-courses")
            active_service = GraphRAGService(
                active_store,
                OpenAIGateway(configured.openai_api_key, configured.openai_model),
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
        yield
        if owns_dependencies:
            await run_in_threadpool(active_store.close)

    app = FastAPI(
        title="Graph RAG API",
        version="1.0.0",
        description="Graph-first RAG with OpenAI Structured Outputs and Neo4j multi-hop retrieval.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(configured.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health(request: Request) -> HealthResponse:
        graph_store = request.app.state.store
        neo4j_ok = bool(graph_store and await run_in_threadpool(graph_store.health))
        return HealthResponse(status="ok" if neo4j_ok else "degraded", neo4j=neo4j_ok)

    @app.post("/v1/documents/text", response_model=IngestResponse, status_code=201, tags=["documents"])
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

    @app.post("/v1/documents/upload", response_model=IngestResponse, status_code=201, tags=["documents"])
    async def upload_document(
        request: Request,
        file: UploadFile = File(...),
        dataset_id: str = Form("default"),
        document_id: str | None = Form(None),
        title: str | None = Form(None),
    ) -> IngestResponse:
        content = await file.read(configured.max_upload_mb * 1024 * 1024 + 1)
        if len(content) > configured.max_upload_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"File exceeds {configured.max_upload_mb} MB")
        try:
            text = await run_in_threadpool(extract_text, file.filename or "", content)
            return await run_in_threadpool(
                request.app.state.service.ingest,
                dataset_id=dataset_id,
                title=title or file.filename or "Untitled document",
                text=text,
                document_id=document_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/v1/query", response_model=QueryResponse, tags=["query"])
    async def query_graph_rag(payload: QueryRequest, request: Request) -> QueryResponse:
        return await run_in_threadpool(request.app.state.service.query, payload)

    @app.get("/v1/courses", response_model=list[Course], tags=["courses"])
    async def list_courses() -> list[Course]:
        return get_courses()

    @app.post("/v1/advisor/chat", response_model=AdvisorResponse, tags=["advisor"])
    async def advisor_chat(payload: AdvisorRequest, request: Request) -> AdvisorResponse:
        return await run_in_threadpool(request.app.state.advisor.chat, payload)

    @app.get("/v1/graph", response_model=GraphResponse, tags=["graph"])
    async def get_graph(
        request: Request,
        dataset_id: str = Query("default", min_length=1, max_length=100),
        limit: int = Query(500, ge=1, le=2_000),
    ) -> GraphResponse:
        return await run_in_threadpool(lambda: request.app.state.store.graph(dataset_id=dataset_id, limit=limit))

    return app


app = create_app()
