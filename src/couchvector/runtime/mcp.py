import logging

from couchvector.interfaces.mcp.server import create_mcp_server
from couchvector.settings import settings

logging.basicConfig(
    level=getattr(logging, settings.logging.level.upper()),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main(transport: str = "stdio") -> None:
    mcp = create_mcp_server()
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
