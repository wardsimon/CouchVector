# CouchVector

CouchVector is a CouchDB-to-Postgres content ingestion and retrieval platform. It runs as a split system with dedicated `web`, `worker`, `migrate`, and `mcp` applications, and it uses local `pgvector` search plus an OpenAI-backed structured QA path.

## Runtime Overview

```mermaid
flowchart LR
    A["CouchDB"] --> B["Worker"]
    B --> C["Postgres + pgvector"]
    D["HTTP Clients"] --> E["Web API"]
    E --> C
    F["MCP Clients"] --> G["MCP Server"]
    G --> C
    H["Migration Job"] --> C
```

## Applications

- `web`: FastAPI application for HTTP access
- `worker`: background CouchDB `_changes` consumer
- `migrate`: Alembic migration runner
- `mcp`: Model Context Protocol server over shared application services

Detailed application docs:

- [Web Application](./docs/applications/web.md)
- [Worker Application](./docs/applications/worker.md)
- [Migrate Application](./docs/applications/migrate.md)
- [MCP Application](./docs/applications/mcp.md)

## Documentation

- [Architecture](./docs/architecture.md)
- [Usage Guide](./docs/usage-guide.md)
- [Architecture Review](./docs/architecture-review.md)
- [Implementation Roadmap](./docs/implementation-roadmap.md)

## Quick Start

1. Install dependencies: `uv sync`
2. Create local configuration from `.env.example`
3. Run migrations: `uv run couchvector migrate`
4. Start the API: `uv run couchvector web --reload`
5. Start the worker in a second terminal: `uv run couchvector worker`

## CLI

Use the Typer-based CLI for all sub-applications:

- `uv run couchvector --help`
- `uv run couchvector web --reload`
- `uv run couchvector worker`
- `uv run couchvector migrate`
- `uv run couchvector mcp --transport stdio`

## Thanks

Thanks to Taco for the legacy foundation that made CouchVector possible.
