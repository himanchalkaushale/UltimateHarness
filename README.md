# UltimateHarness

UltimateHarness is a local-first coding-agent harness with a web workbench, terminal UI, and optional desktop shell.
It includes the complete agent runtime, provider integrations, session management, workspace tools, and tests—not just
the browser interface.

The web workbench is a custom UltimateHarness design. It keeps the original application's session, streaming,
settings, model selection, workspace, terminal, file preview, and change-review capabilities while presenting them
through a different visual identity and layout.

## Start the web app

Requirements: Python 3.10+ and [uv](https://docs.astral.sh/uv/). The CLI and web app support macOS, Linux, and
Windows; desktop packages target macOS and x64 Linux/Windows. Windows CLI sessions need
[Git for Windows](https://git-scm.com/download/win); see [`docs/windows.md`](docs/windows.md) and `install.ps1`.

```bash
uv sync
uv run ultimateharness login
uv run ultimateharness web
```

Open the local URL printed by the command. To start a terminal session instead, run `uv run ultimateharness` from
the project directory.

The `freehand` command remains available as a compatibility alias. Provider setup, supported services, configuration,
and safety details are documented in [`docs/`](docs/).

## Development

```bash
uv sync --extra dev
uv run pytest -q tests/test_server.py tests/test_brand_assets.py
uv run pyflakes src tests .github/scripts
```

The Python server serves the plain JavaScript application in `src/ultimateharness/web/` directly; no frontend build step
is needed. Electron packaging needs Node 22.12+; platform-specific instructions are in
[`desktop/README.md`](desktop/README.md).
