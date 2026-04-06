from fastmcp import FastMCP

from couchvector.interfaces.mcp.tools import MCPTools


def create_mcp_server(*, tools: MCPTools | None = None) -> FastMCP:
    tools = tools or MCPTools()
    mcp = FastMCP("couchvector")

    @mcp.tool(description="List known document sources accessible to the caller.")
    def list_sources(caller_id: str | None = None) -> list[dict]:
        return [row.model_dump() for row in tools.list_sources(caller_id=caller_id)]

    @mcp.tool(description="Search documents by vector similarity.")
    def search_documents(
        query: str,
        source_ids: list[str] | None = None,
        limit: int = 10,
        threshold: float = 0.25,
        caller_id: str | None = None,
    ) -> list[dict]:
        results = tools.search_documents(
            query=query,
            source_ids=source_ids,
            limit=limit,
            threshold=threshold,
            caller_id=caller_id,
        )
        return [row.model_dump() for row in results]

    @mcp.tool(description="Fetch a full document by external ID.")
    def get_document(external_id: str, caller_id: str | None = None) -> dict | None:
        result = tools.get_document(external_id=external_id, caller_id=caller_id)
        return result.model_dump() if result else None

    @mcp.tool(description="Find chunks related to a document by external ID.")
    def get_related_chunks(
        external_id: str,
        source_ids: list[str] | None = None,
        limit: int = 8,
        threshold: float = 0.25,
        caller_id: str | None = None,
    ) -> list[dict]:
        results = tools.get_related_chunks(
            external_id=external_id,
            source_ids=source_ids,
            limit=limit,
            threshold=threshold,
            caller_id=caller_id,
        )
        return [row.model_dump() for row in results]

    @mcp.tool(description="Reingest a source from CouchDB into the local vector store.")
    def reingest_source(
        source_id: str,
        dry_run: bool = False,
        caller_id: str | None = None,
    ) -> dict:
        return tools.reingest_source(
            source_id=source_id,
            dry_run=dry_run,
            caller_id=caller_id,
        )

    @mcp.tool(description="Answer a question using local retrieval and structured QA.")
    async def answer_question(
        question: str,
        source_ids: list[str] | None = None,
        limit: int = 8,
        threshold: float = 0.25,
        caller_id: str | None = None,
    ) -> dict:
        result = await tools.answer_question(
            question=question,
            source_ids=source_ids,
            limit=limit,
            threshold=threshold,
            caller_id=caller_id,
        )
        return result.model_dump()

    return mcp
