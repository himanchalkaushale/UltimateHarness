# UltimateHarness

UltimateHarness is a local-first coding-agent harness with a web workbench. It includes the complete agent runtime,
provider integrations, session management, workspace tools, and tests—not just the browser interface.

The web workbench is a custom UltimateHarness design. It keeps the original application's session, streaming,
settings, model selection, workspace, terminal, file preview, and change-review capabilities while presenting them
through a different visual identity and layout.

## Install

```bash
curl -LsSf https://raw.githubusercontent.com/himanchalkaushale/UltimateHarness/main/install.sh | sh
```

On Windows, from a checkout, run `.\install.ps1` in PowerShell. Both install `uv` if it is missing and put the
commands in `~/.local/bin`.

## Start the web app

```bash
ultimate
```

That starts the local server and prints the address to open. It answers this machine only, and only someone with the
address it prints.

Save an API key first if you have not:

```bash
ultimateharness login openai
ultimateharness login anthropic
```

## Development

```bash
uv sync --extra dev
uv run pytest -q
uv run pyflakes src tests
```

The Python server serves the plain JavaScript application in `src/ultimateharness/web/` directly; no frontend build
step is needed.
