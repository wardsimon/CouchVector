# Migrate Application

## Purpose

The `migrate` application applies Alembic migrations explicitly before other runtimes start.

```mermaid
flowchart LR
    A["migrate runtime"] --> B["Alembic"]
    B --> C["Postgres schema"]
```

## Start

`uv run couchvector migrate`

## Responsibilities

- run `alembic upgrade head`
- fail fast when schema changes do not apply cleanly
- keep schema changes out of `web`, `worker`, and `mcp` startup

## When To Run

- before local development
- before container stack startup
- during deployment workflows
