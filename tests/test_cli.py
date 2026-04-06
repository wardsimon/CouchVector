from typer.testing import CliRunner

import couchvector.cli as cli

runner = CliRunner()


def test_cli_help_lists_runtime_commands():
    result = runner.invoke(cli.app, ["--help"])

    assert result.exit_code == 0
    assert "web" in result.output
    assert "worker" in result.output
    assert "migrate" in result.output
    assert "mcp" in result.output


def test_cli_without_subcommand_shows_overview():
    result = runner.invoke(cli.app, [])

    assert result.exit_code == 0
    assert "CouchVector CLI" in result.output
    assert "Run FastAPI server" in result.output


def test_web_command_invokes_uvicorn(monkeypatch):
    calls = {}

    def fake_run(*args, **kwargs):
        calls["args"] = args
        calls["kwargs"] = kwargs

    monkeypatch.setattr(cli.uvicorn, "run", fake_run)

    result = runner.invoke(
        cli.app,
        [
            "web",
            "--host",
            "127.0.0.1",
            "--port",
            "9000",
            "--reload",
            "--log-level",
            "DEBUG",
        ],
    )

    assert result.exit_code == 0
    assert calls["args"] == ("couchvector.runtime.web:app",)
    assert calls["kwargs"]["host"] == "127.0.0.1"
    assert calls["kwargs"]["port"] == 9000
    assert calls["kwargs"]["reload"] is True
    assert calls["kwargs"]["log_level"] == "debug"


def test_worker_command_invokes_worker_runtime(monkeypatch):
    called = []
    monkeypatch.setattr(cli, "_run_worker", lambda: called.append(True))

    result = runner.invoke(cli.app, ["worker"])

    assert result.exit_code == 0
    assert called == [True]


def test_migrate_command_invokes_migrator_runtime(monkeypatch):
    called = []
    monkeypatch.setattr(cli, "_run_migrate", lambda: called.append(True))

    result = runner.invoke(cli.app, ["migrate"])

    assert result.exit_code == 0
    assert called == [True]


def test_mcp_command_passes_transport(monkeypatch):
    calls = []
    monkeypatch.setattr(
        cli, "_run_mcp", lambda transport="stdio": calls.append(transport)
    )

    result = runner.invoke(cli.app, ["mcp", "--transport", "streamable-http"])

    assert result.exit_code == 0
    assert calls == ["streamable-http"]
