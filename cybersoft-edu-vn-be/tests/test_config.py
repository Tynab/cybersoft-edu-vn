import pytest

from app.config import Settings


def test_seed_can_validate_neo4j_without_openai_key() -> None:
    settings = Settings(openai_api_key="", neo4j_password="test-password")

    settings.validate_neo4j()


def test_cors_wildcard_is_rejected_when_credentials_are_enabled() -> None:
    settings = Settings(openai_api_key="test", neo4j_password="test-password", cors_origins=("*",))

    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        settings.validate()


def test_settings_rejects_missing_neo4j_password_and_empty_cors() -> None:
    settings = Settings(openai_api_key="test", cors_origins=())

    with pytest.raises(RuntimeError, match="NEO4J_PASSWORD"):
        settings.validate()

    settings = Settings(openai_api_key="test", neo4j_password="test-password", cors_origins=())

    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        settings.validate()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("chunk_size", 0, "CHUNK_SIZE"),
        ("chunk_overlap", -1, "CHUNK_OVERLAP"),
        ("max_upload_mb", 0, "MAX_UPLOAD_MB"),
    ],
)
def test_settings_reject_invalid_numeric_limits(field: str, value: int, message: str) -> None:
    settings = Settings(openai_api_key="test", neo4j_password="test-password", **{field: value})

    with pytest.raises(RuntimeError, match=message):
        settings.validate()
