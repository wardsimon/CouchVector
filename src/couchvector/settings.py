from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def choose_env_file() -> str:
    return ".env.local" if Path(".env.local").exists() else ".env"


DEFAULT_RAG_SYSTEM_PROMPT_PATH = str(
    Path(__file__).resolve().parent / "prompts" / "rag_system_prompt.md"
)


class CouchDBSettings(BaseModel):
    host: str
    port: int
    username: str
    password: str
    database: str

    @property
    def url(self) -> str:
        return f"http://{self.username}:{self.password}@{self.host}:{self.port}"


class PostgresSettings(BaseModel):
    host: str
    port: int
    username: str
    password: str
    database: str

    @property
    def url(self) -> str:
        return (
            "postgresql://"
            f"{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
        )


class LoggingSettings(BaseModel):
    level: str


class WorkerSettings(BaseModel):
    consumer_name: str
    reconnect_initial_seconds: int
    reconnect_max_seconds: int


class RuntimeSettings(BaseModel):
    role: Literal["web", "worker", "migrator", "mcp"] | None = None
    worker: WorkerSettings


class MCPSettings(BaseModel):
    default_caller_id: str
    allowed_sources: str
    can_reingest: bool
    can_update_content: bool
    source_prefix_map: str


class AuthSettings(BaseModel):
    api_key: str


class OpenAISettings(BaseModel):
    api_key: str
    base_url: str = ""


class RAGSettings(BaseModel):
    chat_model: str
    reasoning_effort: Literal["minimal", "low", "medium", "high"] | None = None
    system_prompt_path: str


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=choose_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",  # tolerate unrelated env vars
    )

    # CouchDB
    COUCHDB_HOST: str = "localhost"
    COUCHDB_PORT: int = 5984
    COUCHDB_USERNAME: str = "admin"
    COUCHDB_PASSWORD: str = ""
    COUCHDB_DATABASE: str = "obsidian_db"

    # Postgres
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USERNAME: str = "postgres"
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DATABASE: str = "postgres_db"

    # Logging
    LOG_LEVEL: str = "INFO"

    # Runtime role and worker controls
    RUNTIME_ROLE: Literal["web", "worker", "migrator", "mcp"] | None = None
    WORKER_CONSUMER_NAME: str = "default-worker"
    WORKER_RECONNECT_INITIAL_SECONDS: int = 1
    WORKER_RECONNECT_MAX_SECONDS: int = 60

    # MCP
    MCP_DEFAULT_CALLER_ID: str = "default"
    MCP_ALLOWED_SOURCES: str = ""
    MCP_CAN_REINGEST: bool = False
    MCP_CAN_UPDATE_CONTENT: bool = False
    SOURCE_PREFIX_MAP: str = ""

    # API Key
    COUCHVECTOR_API_KEY: str = Field(default="", validation_alias="COUCHVECTOR_API_KEY")
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""

    # RAG
    RAG_CHAT_MODEL: str = "gpt-5-mini"
    RAG_REASONING_EFFORT: Literal["minimal", "low", "medium", "high"] | None = "low"
    RAG_SYSTEM_PROMPT_PATH: str = DEFAULT_RAG_SYSTEM_PROMPT_PATH

    @property
    def couchdb(self) -> CouchDBSettings:
        return CouchDBSettings(
            host=self.COUCHDB_HOST,
            port=self.COUCHDB_PORT,
            username=self.COUCHDB_USERNAME,
            password=self.COUCHDB_PASSWORD,
            database=self.COUCHDB_DATABASE,
        )

    @property
    def postgres(self) -> PostgresSettings:
        return PostgresSettings(
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            username=self.POSTGRES_USERNAME,
            password=self.POSTGRES_PASSWORD,
            database=self.POSTGRES_DATABASE,
        )

    @property
    def logging(self) -> LoggingSettings:
        return LoggingSettings(level=self.LOG_LEVEL)

    @property
    def runtime(self) -> RuntimeSettings:
        return RuntimeSettings(
            role=self.RUNTIME_ROLE,
            worker=WorkerSettings(
                consumer_name=self.WORKER_CONSUMER_NAME,
                reconnect_initial_seconds=self.WORKER_RECONNECT_INITIAL_SECONDS,
                reconnect_max_seconds=self.WORKER_RECONNECT_MAX_SECONDS,
            ),
        )

    @property
    def mcp(self) -> MCPSettings:
        return MCPSettings(
            default_caller_id=self.MCP_DEFAULT_CALLER_ID,
            allowed_sources=self.MCP_ALLOWED_SOURCES,
            can_reingest=self.MCP_CAN_REINGEST,
            can_update_content=self.MCP_CAN_UPDATE_CONTENT,
            source_prefix_map=self.SOURCE_PREFIX_MAP,
        )

    @property
    def auth(self) -> AuthSettings:
        return AuthSettings(api_key=self.COUCHVECTOR_API_KEY)

    @property
    def openai(self) -> OpenAISettings:
        return OpenAISettings(
            api_key=self.OPENAI_API_KEY,
            base_url=self.OPENAI_BASE_URL,
        )

    @property
    def rag(self) -> RAGSettings:
        return RAGSettings(
            chat_model=self.RAG_CHAT_MODEL,
            reasoning_effort=self.RAG_REASONING_EFFORT,
            system_prompt_path=self.RAG_SYSTEM_PROMPT_PATH,
        )

    @property
    def couchdb_url(self) -> str:
        return self.couchdb.url

    @property
    def postgres_url(self) -> str:
        return self.postgres.url


# Global settings instance (evaluated at import, but reads env on construction)
settings = Settings()
