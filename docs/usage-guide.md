# CouchVector Usage Guide

## What You Run

```mermaid
flowchart LR
    A["migrate"] --> B["postgres"]
    C["worker"] --> D["couchdb _changes"]
    C --> B
    E["web"] --> B
    F["mcp"] --> B
```

## Local Development

1. Install dependencies with `uv sync`.
2. Create `.env` from `.env.example`.
3. Run migrations with `uv run couchvector migrate`.
4. Start the API with `uv run couchvector web --reload`.
5. Start the worker in another terminal with `uv run couchvector worker`.
6. Start MCP separately when needed with `uv run couchvector mcp --transport stdio`.

## CLI Shortcuts

- `uv run couchvector --help`
- `uv run couchvector web --host 0.0.0.0 --port 8000 --reload`
- `uv run couchvector worker`
- `uv run couchvector migrate`
- `uv run couchvector mcp --transport stdio`

## Container Workflow

1. Configure `.env`
2. Run `docker compose up --build`
3. Wait for `postgres`, `couchdb`, and `migrate`
4. Use `web`, `worker`, and `mcp` as needed

## Common Tasks

### Apply schema changes

`uv run couchvector migrate`

### Start only the API

`uv run couchvector web`

### Run the worker only

`uv run couchvector worker`

### Run MCP for editor or assistant clients

`uv run couchvector mcp --transport stdio`

## Source Reingestion

Reingestion is exposed through shared services and MCP tooling. Source matching is source-agnostic and can be configured with `SOURCE_PREFIX_MAP` when defaults are not enough.

Example:

```env
SOURCE_PREFIX_MAP=guides=guides/,notes=notes/,handbook=handbook/
```

## Operational Notes

- Run `migrate` before `web`, `worker`, or `mcp`.
- Run `worker` exactly once per environment unless you deliberately introduce coordinated multi-worker behavior.
- Keep `MCP_ALLOWED_SOURCES` empty for unrestricted local use, or set it explicitly for scoped environments.
