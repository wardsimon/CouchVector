# MCP Application

## Purpose

The `mcp` application exposes structured tools over shared CouchVector services for editor, assistant, and automation clients.

```mermaid
flowchart LR
    A["MCP Client"] --> B["mcp runtime"]
    B --> C["FastMCP tools"]
    C --> D["Application services"]
    D --> E["Postgres + pgvector"]
```

## Start

`uv run couchvector mcp --transport stdio`

## Current Tool Surface

- `list_sources`
- `search_documents`
- `get_document`
- `get_related_chunks`
- `reingest_source`

## Scope Model

```mermaid
flowchart TD
    A["Caller"] --> B["caller scope"]
    B --> C["allowed_sources"]
    B --> D["can_reingest"]
    B --> E["can_update_content"]
    C --> F["tool execution"]
    D --> F
    E --> F
```

## Useful Configuration

- `MCP_DEFAULT_CALLER_ID`
- `MCP_ALLOWED_SOURCES`
- `MCP_CAN_REINGEST`
- `MCP_CAN_UPDATE_CONTENT`

## Notes

The MCP runtime is intentionally thin. It should keep delegating to application services rather than growing its own retrieval or source-matching logic.
