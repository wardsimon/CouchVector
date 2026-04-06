# CouchVector Architecture Review

## Purpose

This document reviews the current CouchVector codebase as a CouchDB-to-vector-database platform, not just as a personal blog backend. The current implementation is effective for a single-owner site, but several architectural choices are still shaped by its original portfolio/blog use case.

The review focuses on:

- how the system is structured today
- what is already working well
- the main architectural risks and scaling limits
- three best-practice routes for evolving the project

## Current System Summary

At a high level, CouchVector does four things:

1. reads markdown-like content from CouchDB
2. converts that content into chunks and embeddings
3. stores vectorized chunks in Postgres with `pgvector`
4. exposes blog, image, search, and chat endpoints through FastAPI

The current runtime shape is:

```mermaid
flowchart LR
    A["CouchDB (_changes + docs)"] --> B["FastAPI app"]
    B --> C["Background listener thread"]
    C --> D["Ingestion pipeline"]
    D --> E["Postgres + pgvector"]
    F["HTTP clients"] --> B
    B --> G["RAG / prompt responses"]
    G --> H["OpenAI APIs"]
```

## What Is Working Well

The codebase has a few strong foundations already:

- The module layout is easy to understand. `routers`, `services`, `repos`, `models`, and `schemas` give the project a readable shape.
- The project has better test discipline than many personal tools. There are unit tests around routers, services, repositories, settings, and security.
- The system is pragmatic. Using CouchDB `_changes` plus Postgres `pgvector` is a sensible way to keep content searchable without building a heavy indexing platform.
- Some dependency injection is already present. For example, `app/dependencies.py`, `app/security.py`, and parts of the service tests show a clear intent toward testability.
- Alembic migrations and SQLAlchemy models provide a real persistence layer rather than a purely ad hoc script-based approach.

In short: this is not a throwaway prototype. It already looks like a service that can be evolved, but it still needs a stronger separation between "personal blog implementation details" and "generic content ingestion platform".

## Key Architectural Findings

### 1. The web app and ingestion worker are tightly coupled

The FastAPI lifespan starts the CouchDB listener thread directly in `app/main.py:21-34`. The listener itself opens a long-running `_changes` stream in `app/services/couchdb_listener.py:22-90`.

Why this matters:

- every API process also becomes an ingestion worker
- horizontal scaling risks duplicate listeners and duplicate processing
- web restarts and worker restarts are tied together
- container orchestration becomes awkward because "web" and "background sync" are not separate concerns

This is acceptable for a single-process homelab deployment, but it is not a best-practice shape for a reusable service.

### 2. Change-feed checkpointing is not reliably ordered

In `app/services/couchdb_listener.py:66-75`, the listener updates `last_seq` before `process_change(...)` completes successfully.

Why this matters:

- if ingestion fails after the checkpoint is persisted, that change may be skipped permanently
- the system has no retry queue, dead-letter path, or replay safety around failed items
- recovery depends on manual `POST /reingest`, which is expensive and operationally brittle

This is the highest-risk reliability issue in the current architecture.

### 3. Domain logic is hardcoded around blog, kb, portfolio, and website routes

Source rules are spread across settings and services:

- `app/settings.py:38-63` hardcodes `BLOG_PREFIX`, `KB_PREFIX`, and `PORTFOLIO_PREFIX`
- `app/repos/posts_repo.py:10-33` assumes blog documents live under one prefix
- `app/services/docs_ingester.py:114-163` infers source type from slug prefixes
- `app/services/rag_service.py:166-180` builds URLs using special cases for blog posts, projects, homepage, and `navigation:routes`
- `app/routers/posts.py:23-99` exposes blog-shaped endpoints and lookup behavior

Why this matters:

- the code is not yet a generic "CouchDB content indexing platform"
- adding new source types means editing multiple layers instead of registering a new source
- retrieval and presentation concerns are mixed together

The architecture currently models "Ted's website" more strongly than it models "content sources".

### 4. Parsing, chunking, embedding, and storage are too tightly fused

`app/services/docs_ingester.py:99-183` performs parsing, chunking, enrichment, embedding, metadata shaping, deletion, and insertion in one function. It also reuses `parse_post_data` from `app/services/posts_service.py`, which was originally written for blog posts.

Why this matters:

- blog frontmatter rules leak into the general ingestion path
- the ingestion pipeline is hard to swap by source type
- changing chunking, embedding, or metadata mapping requires touching a large function
- it is harder to add alternate embedding providers or batch workflows

This is a common stage in a project that grew organically, but it is now the main reason generalization will feel expensive.

### 5. Current data access patterns will not scale cleanly

The code often falls back to full database scans:

- `app/repos/posts_repo.py:10-18` loads all docs with `all(include_docs=True)`
- `app/repos/posts_repo.py:20-33` scans again if direct lookup fails
- `app/routers/posts.py:80-99` duplicates that fallback logic
- `app/services/docs_ingester.py:186-208` loads all CouchDB docs for reingestion

Also, `ContentParser` fetches child documents one-by-one in `app/services/content_parser.py:25-57`.

Why this matters:

- lookup cost grows with the entire CouchDB dataset, not just the relevant content set
- route handlers are doing work that should sit behind a repository abstraction
- ingestion cost will climb if the CouchDB database contains many unrelated documents

For a personal blog this may be fine. For a broader platform, it becomes a bottleneck.

### 6. Configuration and infrastructure composition still rely on globals

A few important objects are created globally:

- `settings = Settings()` in `app/settings.py:74-75`
- `engine = create_engine(...)` and `SessionLocal = sessionmaker(...)` in `app/db/postgres/base.py:6-8`
- OpenAI clients are created inside services when not injected, such as `RAGService` and `embed_text`

Why this matters:

- runtime composition is less explicit than it could be
- swapping infrastructure per environment or per test becomes harder
- future multi-tenant or multi-source deployment options are constrained

This is not a fatal flaw, but it is a sign that CouchVector is still an application-first codebase rather than a platform-first one.

### 7. The project has deployment automation, but not a portable local runtime story

There is a GitHub deploy workflow in `.github/workflows/deploy.yml`, but the repository does not currently include a Dockerfile, `docker-compose.yml`, or another repo-local container story.

Why this matters:

- local onboarding depends on manual setup of CouchDB, Postgres, pgvector, and environment variables
- production assumptions are partially hidden in an external reusable workflow
- it is harder to spin up deterministic environments for testing or contributors

Containerization is the clearest operational gap in the current repo.

### 8. Test coverage is strongest at the unit level, not the integration boundary

The tests are a real asset, especially the fake-driven unit coverage in `tests/`. However, the current suite appears much stronger at service-level isolation than at full-stack runtime verification.

Examples of what is missing:

- a real CouchDB-to-ingestion integration test
- a Postgres `pgvector` integration test
- a startup test for the listener worker in a production-like environment
- migration-plus-app boot verification in containers

I could not run the suite in this workspace because `pytest` is not installed in the current environment, so this review is based on static code inspection rather than a verified green run.

## Architectural Assessment

### Overall verdict

CouchVector is a solid single-user vertical slice:

- one content source family
- one embedding provider
- one main deployment shape
- one presentation surface

That is why it feels coherent today.

The problem is that the same coherence creates coupling:

- content-source rules are mixed into application behavior
- ingestion and API lifecycles are mixed together
- search, chat, and web URL generation are mixed together

If the goal is to turn CouchVector into a reusable CouchDB-backed vector ingestion service, the next step is not "add more endpoints". The next step is to strengthen the core model:

- source registration
- ingestion orchestration
- storage abstractions
- runtime separation

## Three Best-Practice Routes

### Route 1: Refactor The Existing Monolith Into A Generalized Content Platform

This is the lowest-risk route. Keep FastAPI and Postgres, but reorganize the internals so the system is driven by source definitions rather than blog-specific assumptions.

### What to change

- Introduce a `ContentSource` or `SourceConfig` model with fields like:
  - source id
  - CouchDB path/prefix matcher
  - parser strategy
  - metadata mapper
  - URL builder
  - visibility/search flags
- Replace direct `BLOG_PREFIX` and `KB_PREFIX` branching with a source registry.
- Split `ingest_doc` into pipeline steps:
  - load raw document
  - parse document
  - chunk document
  - enrich document
  - embed document
  - persist chunks
- Move website URL logic out of `RAGService` into a presentation adapter.
- Keep `/posts` as a compatibility layer, but add generic internal concepts such as `documents`, `sources`, and `search`.

### Benefits

- best near-term balance of effort and payoff
- preserves most of the existing code and tests
- creates a cleaner base for new content sources
- makes later MCP and worker extraction easier

### Tradeoffs

- still a single deployable service
- ingestion and API may still share the same codebase, even if better separated

### Best for

Teams who want to evolve CouchVector without changing the product surface too much.

### Route 2: Split Into A Containerized API Service And Worker Service

This is the operational best-practice route. Separate the API from the change-feed listener and make the project easy to run locally and in production.

### What to change

- Create separate entrypoints:
  - `web`: FastAPI routes only
  - `worker`: CouchDB `_changes` listener and ingestion processing
- Add container assets:
  - `Dockerfile`
  - `docker-compose.yml`
  - healthchecks for API, Postgres, and worker
- Run Alembic migrations as an explicit startup step or one-shot job.
- Change checkpointing so `last_seq` is persisted only after successful processing.
- Add idempotency and replay safety for ingestion failures.
- Prefer a queue or at least a durable worker loop over a thread inside the web process.

### Benefits

- better scaling and clearer runtime ownership
- safer restarts and deploys
- easier contributor onboarding
- closer to production-ready platform behavior

### Tradeoffs

- more DevOps surface area
- more moving parts for a hobby deployment

### Best for

Teams who want CouchVector to be dependable across environments and not remain tied to a single-process host.

### Route 3: Add An MCP Interface Over A Reusable Application Core

This is the accessibility and ecosystem route. Build CouchVector so assistants, editors, and other AI tooling can interact with the indexed content through a Model Context Protocol interface.

### What to change

- Define a reusable application layer first, then expose it through both HTTP and MCP.
- Add MCP tools such as:
  - `search_documents`
  - `get_document`
  - `list_sources`
  - `reingest_source`
  - `update_content`
  - `get_related_chunks`
- Return structured metadata with source, title, slug, timestamps, and stable URLs.
- Add auth and source-scoping rules so MCP access is safe outside a personal blog context.
- Keep the HTTP API for existing web clients, but make both HTTP and MCP thin adapters over shared services.

### Benefits

- makes CouchVector useful beyond the website that originally motivated it
- opens the platform to IDE agents, chat assistants, and internal knowledge tools
- encourages cleaner service boundaries because MCP tools benefit from structured contracts

### Tradeoffs

- only pays off if the core domain model is first made more generic
- requires careful thought about permissions, rate limiting, and result shape

### Best for

Teams who want CouchVector to become a general-purpose content retrieval backend rather than only a website companion API.

## Recommended Order

If the goal is to move toward best practices without over-rotating too early, the best sequence is:

1. Route 1 first: generalize the core domain model and ingestion pipeline.
2. Route 2 second: split runtime responsibilities and containerize the system.
3. Route 3 third: add MCP once the internal service contracts are stable.

That order avoids building an MCP server on top of code that is still too tied to blog routes and special-case URL rules.

## Concrete Next Steps

The most valuable next set of changes would be:

1. fix the `_changes` checkpoint ordering bug
2. extract a source registry so blog, kb, and portfolio become data, not hardcoded branches
3. split ingestion pipeline stages into smaller services
4. create a dedicated worker entrypoint
5. add Docker-based local development for FastAPI, Postgres, and CouchDB
6. define a small MCP surface once search and source abstractions are stable

## Final Take

CouchVector is already a good personal content platform. The codebase is readable, tested, and conceptually cohesive.

The main challenge is that its current architecture still optimizes for one person's website:

- one site map
- one set of content prefixes
- one deployment pattern
- one AI usage pattern

To become a reusable CouchDB-backed vector platform, CouchVector should shift from "blog application with vector search" to "content ingestion and retrieval core with blog adapters". The good news is that the current codebase is close enough in structure that this can be done incrementally rather than through a rewrite.

## Follow-On Documents

The execution guides for the recommended sequence live here:

- [implementation-roadmap.md](./implementation-roadmap.md)
- [step-1-generalize-content-platform.md](./step-1-generalize-content-platform.md)
- [step-2-split-runtime-and-containerize.md](./step-2-split-runtime-and-containerize.md)
- [step-3-add-mcp-interface.md](./step-3-add-mcp-interface.md)
