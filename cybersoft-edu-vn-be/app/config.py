from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class Settings:
    openai_api_key: str
    openai_model: str = "gpt-5-mini"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"
    chunk_size: int = 1_200
    chunk_overlap: int = 200
    max_upload_mb: int = 20
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    seed_course_catalog: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv()
        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-5-mini").strip(),
            neo4j_uri=os.getenv("NEO4J_URI", "bolt://localhost:7687").strip(),
            neo4j_username=os.getenv("NEO4J_USERNAME", "neo4j").strip(),
            neo4j_password=os.getenv("NEO4J_PASSWORD", "").strip(),
            neo4j_database=os.getenv("NEO4J_DATABASE", "neo4j").strip(),
            chunk_size=int(os.getenv("CHUNK_SIZE", "1200")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "200")),
            max_upload_mb=int(os.getenv("MAX_UPLOAD_MB", "20")),
            cors_origins=tuple(
                origin.strip()
                for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
                if origin.strip()
            ),
            seed_course_catalog=_as_bool(os.getenv("SEED_COURSE_CATALOG", "false")),
        )

    def validate(self) -> None:
        self.validate_neo4j()
        if not self.openai_api_key:
            raise RuntimeError("Missing required configuration: OPENAI_API_KEY")
        if not self.openai_model:
            raise RuntimeError("Missing required configuration: OPENAI_MODEL")
        if self.chunk_size <= 0:
            raise RuntimeError("CHUNK_SIZE must be greater than zero")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise RuntimeError("CHUNK_OVERLAP must be zero or greater and smaller than CHUNK_SIZE")
        if self.max_upload_mb <= 0:
            raise RuntimeError("MAX_UPLOAD_MB must be greater than zero")
        if not self.cors_origins:
            raise RuntimeError("CORS_ORIGINS must include at least one allowed origin")
        if "*" in self.cors_origins:
            raise RuntimeError("CORS_ORIGINS cannot contain '*' when credentials are enabled")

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
