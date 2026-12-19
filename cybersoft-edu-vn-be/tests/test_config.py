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


def test_from_env_parses_values(monkeypatch) -> None:
    monkeypatch.setattr("app.config.load_dotenv", lambda: None)
    monkeypatch.setenv("OPENAI_API_KEY", " sk-test ")
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test ,")
    monkeypatch.setenv("SEED_COURSE_CATALOG", "Yes")
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "")
    monkeypatch.setenv("ADVISOR_RATE_LIMIT_PER_MINUTE", "5")

    settings = Settings.from_env()

    assert settings.openai_api_key == "sk-test"
    assert settings.cors_origins == ("http://a.test", "http://b.test")
    assert settings.seed_course_catalog is True
    assert settings.openai_reasoning_effort == ""
    assert settings.advisor_rate_limit_per_minute == 5


def test_from_env_reports_invalid_numbers_by_name(monkeypatch) -> None:
    monkeypatch.setattr("app.config.load_dotenv", lambda: None)
    monkeypatch.setenv("CHUNK_SIZE", "big")

    with pytest.raises(RuntimeError, match="CHUNK_SIZE must be an integer"):
        Settings.from_env()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"openai_reasoning_effort": "extreme"}, "OPENAI_REASONING_EFFORT"),
        ({"admin_api_key": "short"}, "ADMIN_API_KEY"),
        ({"advisor_rate_limit_per_minute": -1}, "ADVISOR_RATE_LIMIT_PER_MINUTE"),
        ({"openai_timeout_seconds": 0}, "OPENAI_TIMEOUT_SECONDS"),
        ({"openai_max_retries": -1}, "OPENAI_MAX_RETRIES"),
        ({"advisor_global_rate_limit_per_minute": -1}, "ADVISOR_GLOBAL_RATE_LIMIT_PER_MINUTE"),
        ({"advisor_max_concurrency": 0}, "ADVISOR_MAX_CONCURRENCY"),
        ({"openai_api_key": ""}, "OPENAI_API_KEY"),
    ],
)
def test_settings_reject_unsafe_or_invalid_values(overrides: dict, message: str) -> None:
    values = {"openai_api_key": "test", "neo4j_password": "test-password", **overrides}

    with pytest.raises(RuntimeError, match=message):
        Settings(**values).validate()


def test_valid_settings_pass() -> None:
    Settings(openai_api_key="test", neo4j_password="pw", admin_api_key="a" * 16).validate()
