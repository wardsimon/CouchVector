# CouchVector Architecture

## Overview

CouchVector is organized around a small set of focused runtime applications that share the same core services and storage model.

```mermaid
flowchart LR
    A["CouchDB"] --> B["Worker Runtime"]
    B --> C["Ingestion Services"]
    C --> D["Postgres + pgvector"]
    E["Web Runtime"] --> F["HTTP Routers"]
    F --> G["Application Services"]
    G --> D
    H["MCP Runtime"] --> I["MCP Tools"]
    I --> G
    J["Migrate Runtime"] --> D
```

## Core Concepts

- `worker` owns change-feed consumption and document ingestion.
- `web` exposes HTTP routes for content, search, images, and compatibility endpoints.
- `mcp` exposes structured tools over the same shared application services used elsewhere.
- `migrate` applies schema changes explicitly instead of hiding them inside app startup.

## Data Flow

```mermaid
sequenceDiagram
    participant CouchDB
    participant Worker
    participant Ingestion
    participant Postgres
    participant Client
    participant WebOrMCP as Web or MCP

    CouchDB->>Worker: _changes event
    Worker->>Ingestion: process document
    Ingestion->>Postgres: write chunks + embeddings
    Worker->>Postgres: persist offset after success
    Client->>WebOrMCP: query or fetch request
    WebOrMCP->>Postgres: read documents or vectors
    WebOrMCP-->>Client: structured result
```

## Runtime Boundaries

- The `web` runtime does not start the worker.
- The `worker` runtime does not own HTTP lifecycle concerns.
- The `mcp` runtime stays thin and delegates to application services.
- The `migrate` runtime is safe to run independently in local and container workflows.

## Application Layers

```mermaid
flowchart TD
    A["Runtime Entrypoints"] --> B["Adapters"]
    B --> C["Application Services"]
    C --> D["Domain Models + Schemas"]
    C --> E["Repositories / Database"]
    E --> F["Postgres + pgvector"]
```

## Current Direction

The project is moving toward a source-agnostic ingestion and retrieval core. Legacy compatibility routes still exist, but new work is expected to land in shared application services and neutral interfaces first.
