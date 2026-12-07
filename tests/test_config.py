"""Tests for application configuration."""

from repodetective.config import Settings, get_settings


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("NEO4J_URI", raising=False)
    monkeypatch.delenv("GEMINI_LLM_MODEL", raising=False)
    settings = Settings(_env_file=None)
    assert settings.neo4j_uri == "bolt://localhost:7687"
    assert settings.neo4j_database == "neo4j"
    assert settings.gemini_llm_model == "gemini-2.5-flash"
    assert settings.gemini_embedding_model == "text-embedding-004"


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("NEO4J_URI", "bolt://custom-host:7687")
    monkeypatch.setenv("API_PORT", "9000")
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.neo4j_uri == "bolt://custom-host:7687"
    assert settings.api_port == 9000
    get_settings.cache_clear()
