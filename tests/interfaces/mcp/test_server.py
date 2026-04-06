from fastmcp import FastMCP

from couchvector.interfaces.mcp.server import create_mcp_server


def test_create_mcp_server_returns_fastmcp_instance():
    server = create_mcp_server()
    assert isinstance(server, FastMCP)
