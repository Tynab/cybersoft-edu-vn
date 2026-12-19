from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

COURSE_DATASET_ID = "cybersoft-courses"
REASONING_EFFORTS = {"", "minimal", "low", "medium", "high"}


@dataclass(frozen=True, slots=True)
class Settings:
    openai_api_key: str
    openai_model: str = "gpt-5-mini"
    openai_reasoning_effort: str = "low"
    openai_timeout_seconds: float = 25.0
    openai_max_retries: int = 1
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"
    chunk_size: int = 1_200
    chunk_overlap: int = 200
    max_upload_mb: int = 20
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    seed_course_catalog: bool = False
    admin_api_key: str = ""
    advisor_rate_limit_per_minute: int = 20
    advisor_global_rate_limit_per_minute: int = 120
    advisor_max_concurrency: int = 8

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv()
        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-5-mini").strip(),
            openai_reasoning_effort=os.getenv("OPENAI_REASONING_EFFORT", "low").strip().lower(),
            openai_timeout_seconds=_as_float("OPENAI_TIMEOUT_SECONDS", "25"),
            openai_max_retries=_as_int("OPENAI_MAX_RETRIES", "1"),
            neo4j_uri=os.getenv("NEO4J_URI", "bolt://localhost:7687").strip(),
            neo4j_username=os.getenv("NEO4J_USERNAME", "neo4j").strip(),
            neo4j_password=os.getenv("NEO4J_PASSWORD", "").strip(),
            neo4j_database=os.getenv("NEO4J_DATABASE", "neo4j").strip(),
            chunk_size=_as_int("CHUNK_SIZE", "1200"),
            chunk_overlap=_as_int("CHUNK_OVERLAP", "200"),
            max_upload_mb=_as_int("MAX_UPLOAD_MB", "20"),
            cors_origins=tuple(
                origin.strip()
                for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
                if origin.strip()
            ),
            seed_course_catalog=_as_bool(os.getenv("SEED_COURSE_CATALOG", "false")),
            admin_api_key=os.getenv("ADMIN_API_KEY", "").strip(),
            advisor_rate_limit_per_minute=_as_int("ADVISOR_RATE_LIMIT_PER_MINUTE", "20"),
            advisor_global_rate_limit_per_minute=_as_int("ADVISOR_GLOBAL_RATE_LIMIT_PER_MINUTE", "120"),
            advisor_max_concurrency=_as_int("ADVISOR_MAX_CONCURRENCY", "8"),
        )

    def validate(self) -> None:
        self.validate_neo4j()
        if not self.openai_api_key:
            raise RuntimeError("Missing required configuration: OPENAI_API_KEY")
        if not self.openai_model:
            raise RuntimeError("Missing required configuration: OPENAI_MODEL")
        if self.openai_reasoning_effort not in REASONING_EFFORTS:
            allowed = ", ".join(sorted(value for value in REASONING_EFFORTS if value))
            raise RuntimeError(f"OPENAI_REASONING_EFFORT must be empty or one of: {allowed}")
        if self.openai_timeout_seconds <= 0:
            raise RuntimeError("OPENAI_TIMEOUT_SECONDS must be greater than zero")
        if self.chunk_size <= 0:
            raise RuntimeError("CHUNK_SIZE must be greater than zero")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise RuntimeError("CHUNK_OVERLAP must be zero or greater and smaller than CHUNK_SIZE")
        if self.max_upload_mb <= 0:
            raise RuntimeError("MAX_UPLOAD_MB must be greater than zero")
        if self.openai_max_retries < 0:
            raise RuntimeError("OPENAI_MAX_RETRIES must be zero or greater")
        if self.advisor_rate_limit_per_minute < 0:
            raise RuntimeError("ADVISOR_RATE_LIMIT_PER_MINUTE must be zero (disabled) or greater")
        if self.advisor_global_rate_limit_per_minute < 0:
            raise RuntimeError("ADVISOR_GLOBAL_RATE_LIMIT_PER_MINUTE must be zero (disabled) or greater")
        if self.advisor_max_concurrency <= 0:
            raise RuntimeError("ADVISOR_MAX_CONCURRENCY must be greater than zero")
        if self.admin_api_key and len(self.admin_api_key) < 16:
            raise RuntimeError("ADMIN_API_KEY must be at least 16 characters long")
        if not self.cors_origins:
            raise RuntimeError("CORS_ORIGINS must include at least one allowed origin")
        if "*" in self.cors_origins:
            raise RuntimeError("CORS_ORIGINS cannot contain '*'; list the exact frontend origins")

    def validate_neo4j(self) -> None:
        missing: list[str] = []
        if not self.neo4j_uri:
            missing.append("NEO4J_URI")
        if not self.neo4j_username:
            missing.append("NEO4J_USERNAME")
        if not self.neo4j_password:
            missing.append("NEO4J_PASSWORD")
        if missing:
            raise RuntimeError(f"Missing required configuration: {', '.join(missing)}")


def _as_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(name: str, default: str) -> int:
    raw = os.getenv(name, default).strip() or default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer, got {raw!r}") from exc


def _as_float(name: str, default: str) -> float:
    raw = os.getenv(name, default).strip() or default
    try:
        return float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number, got {raw!r}") from exc
