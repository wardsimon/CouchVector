# Web Application

## Purpose

The `web` application serves the HTTP API. It handles content reads, search, image access, health checks, and compatibility endpoints.

```mermaid
flowchart LR
    A["HTTP Client"] --> B["web runtime"]
    B --> C["FastAPI routers"]
    C --> D["Application services"]
    D --> E["Postgres + pgvector"]
```

## Start

`uv run couchvector web --reload`

## Responsibilities

- serve HTTP routes
- expose readiness and liveness checks
- read from Postgres and `pgvector`
- keep runtime concerns separate from background ingestion

## Non-Responsibilities

- consuming CouchDB `_changes`
- running migrations during startup
- owning MCP transport behavior

## Useful Flags

- `--host`
- `--port`
- `--reload`
- `--log-level`
