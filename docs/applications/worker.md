# Worker Application

## Purpose

The `worker` application consumes CouchDB `_changes`, ingests documents, writes embeddings, and persists offsets only after successful processing.

```mermaid
flowchart LR
    A["CouchDB _changes"] --> B["worker runtime"]
    B --> C["ingestion pipeline"]
    C --> D["Postgres + pgvector"]
    B --> E["offset + failure records"]
```

## Start

`uv run couchvector worker`

## Responsibilities

- connect to the CouchDB change feed
- process ingestible documents
- persist ingestion failures for operator visibility
- update offsets after success

## Failure Model

```mermaid
sequenceDiagram
    participant Feed as CouchDB Feed
    participant Worker
    participant DB as Postgres

    Feed->>Worker: change
    Worker->>DB: ingest content
    alt success
        Worker->>DB: persist offset
    else failure
        Worker->>DB: persist failure record
        Worker-->>Feed: do not advance offset
    end
```

## Useful Configuration

- `WORKER_CONSUMER_NAME`
- `WORKER_RECONNECT_INITIAL_SECONDS`
- `WORKER_RECONNECT_MAX_SECONDS`
- `SOURCE_PREFIX_MAP`
