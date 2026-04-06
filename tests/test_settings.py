from pathlib import Path

from couchvector.settings import Settings, choose_env_file


def test_couchdb_url_uses_environment():
    s = Settings(
        COUCHDB_USERNAME="u",
        COUCHDB_PASSWORD="p",
        COUCHDB_HOST="h",
        COUCHDB_PORT=1234,
    )
    assert s.couchdb_url == "http://u:p@h:1234"


def test_postgres_url_uses_environment():
    s = Settings(
        POSTGRES_USERNAME="user",
        POSTGRES_PASSWORD="pw",
        POSTGRES_HOST="db",
        POSTGRES_PORT=5555,
        POSTGRES_DATABASE="appdb",
    )
    assert s.postgres_url == "postgresql://user:pw@db:5555/appdb"


def test_grouped_settings_subclasses_expose_concerns():
    s = Settings(
        COUCHDB_HOST="couch",
        COUCHDB_PORT=15984,
        COUCHDB_USERNAME="couch-user",
        COUCHDB_PASSWORD="couch-pass",
        COUCHDB_DATABASE="couch-db",
        POSTGRES_HOST="pg",
        POSTGRES_PORT=15432,
        POSTGRES_USERNAME="pg-user",
        POSTGRES_PASSWORD="pg-pass",
        POSTGRES_DATABASE="pg-db",
        LOG_LEVEL="DEBUG",
        WORKER_CONSUMER_NAME="worker-a",
        WORKER_RECONNECT_INITIAL_SECONDS=2,
        WORKER_RECONNECT_MAX_SECONDS=30,
        MCP_DEFAULT_CALLER_ID="caller-a",
        MCP_ALLOWED_SOURCES="notes,guides",
        MCP_CAN_REINGEST=True,
        MCP_CAN_UPDATE_CONTENT=True,
        SOURCE_PREFIX_MAP="notes=docs/notes",
        COUCHVECTOR_API_KEY="secret",
        OPENAI_API_KEY="openai-secret",
        OPENAI_BASE_URL="https://llm.example.com/v1",
        RAG_CHAT_MODEL="gpt-test",
        RAG_REASONING_EFFORT="medium",
        RAG_SYSTEM_PROMPT_PATH="/tmp/prompt.md",
    )

    assert s.couchdb.database == "couch-db"
    assert s.couchdb.url == "http://couch-user:couch-pass@couch:15984"
    assert s.postgres.database == "pg-db"
    assert s.postgres.url == "postgresql://pg-user:pg-pass@pg:15432/pg-db"
    assert s.logging.level == "DEBUG"
    assert s.runtime.worker.consumer_name == "worker-a"
    assert s.mcp.allowed_sources == "notes,guides"
    assert s.auth.api_key == "secret"
    assert s.openai.api_key == "openai-secret"
    assert s.openai.base_url == "https://llm.example.com/v1"
    assert s.rag.chat_model == "gpt-test"
    assert s.rag.reasoning_effort == "medium"
    assert s.rag.system_prompt_path == "/tmp/prompt.md"


def test_choose_env_file_prefers_env_local(monkeypatch):
    monkeypatch.setattr(Path, "exists", lambda self: str(self) == ".env.local")
    assert choose_env_file() == ".env.local"


def test_choose_env_file_falls_back(monkeypatch):
    monkeypatch.setattr(Path, "exists", lambda self: False)
    assert choose_env_file() == ".env"
