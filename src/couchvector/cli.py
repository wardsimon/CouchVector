import logging

import typer
import uvicorn
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table
from rich.traceback import install

from couchvector.settings import settings

install(show_locals=False)

app = typer.Typer(
    help="CouchVector operational CLI for web, worker, migrator, and MCP runtimes."
)
console = Console()


def _configure_rich_logging(log_level: str | None = None) -> str:
    level = (log_level or settings.logging.level).upper()
    numeric_level = getattr(logging, level, logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True, show_path=False)],
        force=True,
    )
    return level.lower()


def _run_worker() -> None:
    from couchvector.runtime.worker import main as worker_runtime_main

    worker_runtime_main()


def _run_migrate() -> None:
    from couchvector.runtime.migrate import main as migrate_runtime_main

    migrate_runtime_main()


def _run_mcp(transport: str = "stdio") -> None:
    from couchvector.runtime.mcp import main as mcp_runtime_main

    mcp_runtime_main(transport=transport)


@app.callback(invoke_without_command=True)
def main_callback(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand:
        return

    table = Table(show_header=False, box=None, pad_edge=False)
    table.add_row("`web`", "Run FastAPI server")
    table.add_row("`worker`", "Run CouchDB changes ingestion worker")
    table.add_row("`migrate`", "Apply Alembic migrations")
    table.add_row("`mcp`", "Run MCP server")
    table.add_row("`help`", "Run `couchvector --help` for options")

    console.print(
        Panel.fit(table, title="CouchVector CLI", border_style="cyan"),
    )


@app.command("web")
def web(
    host: str = typer.Option("0.0.0.0", help="Bind host"),
    port: int = typer.Option(8000, help="Bind port"),
    reload: bool = typer.Option(False, help="Enable auto-reload"),
    log_level: str | None = typer.Option(None, help="Override log level"),
) -> None:
    uvicorn_log_level = _configure_rich_logging(log_level)
    console.print(f"[cyan]Starting web runtime[/cyan] on {host}:{port}")
    uvicorn.run(
        "couchvector.runtime.web:app",
        host=host,
        port=port,
        reload=reload,
        log_level=uvicorn_log_level,
    )


@app.command("worker")
def worker(
    log_level: str | None = typer.Option(None, help="Override log level"),
) -> None:
    _configure_rich_logging(log_level)
    console.print("[cyan]Starting worker runtime[/cyan]")
    _run_worker()


@app.command("migrate")
def migrate(
    log_level: str | None = typer.Option(None, help="Override log level"),
) -> None:
    _configure_rich_logging(log_level)
    console.print("[cyan]Running migrations[/cyan]")
    _run_migrate()
    console.print("[green]Migrations complete[/green]")


@app.command("mcp")
def mcp(
    transport: str = typer.Option(
        "stdio", help="MCP transport (for example: stdio, streamable-http)"
    ),
    log_level: str | None = typer.Option(None, help="Override log level"),
) -> None:
    _configure_rich_logging(log_level)
    console.print(f"[cyan]Starting MCP runtime[/cyan] transport={transport}")
    _run_mcp(transport=transport)


def main() -> None:
    app()


def worker_main() -> None:
    worker()


def migrate_main() -> None:
    migrate()


def mcp_main() -> None:
    mcp()
