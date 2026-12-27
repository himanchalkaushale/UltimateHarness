# UltimateHarness

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/banner-dark.png">
  <img src="docs/screenshots/banner-light.png" alt="UltimateHarness — Give the model room to work!" width="100%">
</picture>

<p>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3A78FF?style=flat-square">
  <img alt="MIT License" src="https://img.shields.io/badge/License-MIT-548064?style=flat-square">
  <img alt="Version 0.2.0" src="https://img.shields.io/badge/version-0.2.0-bb5c3f?style=flat-square">
  <img alt="Local-first" src="https://img.shields.io/badge/local--first-127.0.0.1-7A4DFF?style=flat-square">
</p>

**UltimateHarness** is a local-first coding-agent harness with a web workbench. It includes the complete agent runtime,
provider integrations, session management, workspace tools, and tests — not just the browser interface.

It leaves the decisions to the model: one loop, one tool (`bash`), and a context the model itself can edit. You get a
browser workbench around it — streaming conversations, a file and diff viewer, Git, a terminal, and a model picker
that reaches every provider you have a key for.

> **Give the model room to work!**

![The UltimateHarness workbench](docs/screenshots/conversation-light.png)

## Highlights

- **One tool, no scaffolding.** The model gets a single `bash` tool and decides everything else — what to read, what
  to run, what to keep in its context. No hidden planner, no forced workflow.
- **The model owns its context.** Every turn's transcript is written to `transcript.json`; the model can edit that
  file to drop what it no longer needs, and the edit is adopted before the next call. Automatic compaction is opt-in
  and off by default.
- **Any model you have.** ChatGPT sign-in (uses your ChatGPT plan), GitHub Copilot, OpenAI, Anthropic, Google Gemini,
  DeepSeek, Kimi, Qwen, GLM, MiniMax, xAI, Groq, Mistral, Bedrock, Azure, Vertex AI, Ollama, LM Studio, or any
  OpenAI-compatible endpoint — switch models mid-conversation and the transcript is converted for you.
- **A real workbench.** Changes with diffs and one-click undo, file browser and previews, a Git panel (branches,
  history, worktrees, commit/push/PR), a terminal drawer, project scripts, and a local dev-server preview.
- **Local by design.** The server listens on `127.0.0.1` only, every request needs the token in the address it
  prints, and there is no telemetry.
- **Yours to shape.** `AGENTS.md`, skills, MCP servers, hooks, and a JSON config with every setting documented in
  place.

## Install

```bash
curl -LsSf https://raw.githubusercontent.com/himanchalkaushale/UltimateHarness/main/install.sh | sh
```

On Windows, from a checkout, run `.\install.ps1` in PowerShell (needs [Git for Windows](https://git-scm.com/download/win)
and [uv](https://docs.astral.sh/uv/)). Both install `uv` if it is missing and put the commands in `~/.local/bin`.

## Quick start

```bash
ultimate                      # start the web workbench and open it in your browser
```

That starts the local server and prints the address to open. It answers this machine only, and only someone with the
address it prints.

Connect a model — either sign in with your ChatGPT plan, or save an API key:

```bash
ultimateharness login             # Continue with ChatGPT (counts toward your ChatGPT plan)
ultimateharness login openai      # or save an OpenAI API key
ultimateharness login anthropic   # or an Anthropic API key
```

You can also add any connection from **Settings → Models** in the workbench: pick a service, paste a key or sign in,
and choose a model. `ultimateharness status` shows what is connected.

## Screenshots

| | |
|:---:|:---:|
| ![New conversation](docs/screenshots/welcome-light.png) | ![A conversation](docs/screenshots/conversation-light.png) |
| **New conversation** — pick a project, a model, and a reasoning effort | **A conversation** — streaming replies, tool calls, Markdown and code |
| ![Changes panel](docs/screenshots/changes-panel-light.png) | ![File preview](docs/screenshots/file-preview-light.png) |
| **Changes** — the diff since your last message, with undo and per-file revert | **Files** — browse, preview, and open any file in your editor |
| ![Git panel](docs/screenshots/git-panel-light.png) | ![Terminal drawer](docs/screenshots/terminal-light.png) |
| **Git** — status, diff, branches, history, worktrees, commit and push | **Terminal** — a real shell in the project folder |
| ![Model picker](docs/screenshots/model-picker-light.png) | ![Context viewer](docs/screenshots/context-viewer-light.png) |
| **Model picker** — every connection, with reasoning effort | **Context viewer** — exactly what the model reads on every step |
| ![Settings](docs/screenshots/settings-light.png) | ![Models settings](docs/screenshots/settings-models-light.png) |
| **Settings** — conversation, appearance, shortcuts, context, MCP, skills | **Models** — connections, keys, and the default model |
| ![Quick switcher](docs/screenshots/quick-switcher-light.png) | ![Activity](docs/screenshots/activity-light.png) |
| **Quick switcher** (`Ctrl/⌘ K`) — sessions, projects, and actions | **Activity** — what is running, failed, or needs review |

<details>
<summary><strong>Dark theme</strong></summary>

| | |
|:---:|:---:|
| ![New conversation, dark](docs/screenshots/welcome-dark.png) | ![Conversation, dark](docs/screenshots/conversation-dark.png) |

</details>

## What's in the workbench

- **Conversations** — streaming replies, rendered Markdown with math and syntax-highlighted code, tool calls folded
  into one line, progress updates, suggested next messages, and a timeline to jump between turns.
- **Composer** — `Enter` sends (or steers while the model works), `Ctrl/⌘ Enter` queues a follow-up, `Shift+Enter`
  adds a line. Attach up to 8 images (PNG, JPEG, GIF, WebP) or text files, mention files with `@`, and run a command
  yourself with `!command` (or `!!command` to keep its output private).
- **Slash commands** — `/model`, `/effort`, `/diff`, `/undo`, `/rewind`, `/context`, `/rename`, `/export`, `/copy`,
  `/pin`, `/archive`, `/mcp`, `/skills`, `/add-dir`, `/remove-dir`, `/login`, `/settings`, `/help`.
- **Side panel** — **Changes** (diff since your last message, undo, revert a file), **Files** (browse, preview,
  changed files), **Git** (status, diff, branches, history, worktrees, commit, push, pull request), and **Preview**
  (a local dev server, wide or phone width).
- **Terminal** — a real shell in the project folder, with tabs, `Ctrl-C`, and clear.
- **Sessions** — projects, search, pin, archive, rename, export as a web page or Markdown, delete to Trash, and a
  quick switcher (`Ctrl/⌘ K`) for sessions, projects, and actions.
- **Undo and rewind** — put the files back to before any of your messages, or go back to an earlier message.
- **Worktrees** — give a conversation its own folder and branch, then merge it back.
- **Settings** — General, Appearance (light/dark/system, font, size, density, English/简体中文), Shortcuts, Models,
  Context, MCP servers, Skills, Usage, Workspaces, Trash, and About.

## Providers

| Provider | How to connect |
|---|---|
| ChatGPT sign-in | `ultimateharness login` — uses your ChatGPT plan |
| GitHub Copilot | `ultimateharness login copilot` |
| OpenAI | `ultimateharness login openai` or `OPENAI_API_KEY` |
| Anthropic | `ultimateharness login anthropic` or `ANTHROPIC_API_KEY` |
| OpenRouter, AI/ML API, Google Gemini, DeepSeek, Moonshot Kimi, Alibaba Qwen, Z.ai GLM, Zhipu GLM, MiniMax, xAI, Groq, Mistral | `ultimateharness login <service>` or the service's key variable |
| Amazon Bedrock, Azure OpenAI, Azure Foundry Claude, Google Vertex AI, Vertex AI Claude | `ultimateharness login <service>` with the region, resource, deployment, or project |
| Ollama, LM Studio, any OpenAI-compatible endpoint | **Settings → Models → Add connection** |

Three API formats are spoken natively: **OpenAI Responses** (the default), **Anthropic Messages**, and
**OpenAI-compatible Chat Completions**. A conversation can move between connections; the transcript is converted
when the formats differ.

## Command line

`ultimate` opens the web workbench. `ultimateharness` is the management CLI:

| Command | What it does |
|---|---|
| `ultimateharness login [service]` | Continue with ChatGPT, sign in with Copilot, or save an API key |
| `ultimateharness logout [service]` | Revoke the ChatGPT sign-in, or remove a saved key |
| `ultimateharness status` | Show the sign-in and which API keys are saved |
| `ultimateharness models [--provider] [--sync]` | List the models you can use, or refresh pricing and context windows |
| `ultimateharness sessions [list\|export\|rm] [id]` | List, export (Markdown or `--html`), or delete sessions |
| `ultimateharness trace [id]` | What each model call of a session was sent and got back |
| `ultimateharness skills` | List the skills a session here is told about |
| `ultimateharness mcp list\|add\|remove\|login\|tools\|call` | Manage MCP servers and reach their tools from a command |
| `ultimateharness acp` | ACP v1 agent over stdio for editors and other clients |
| `ultimateharness web [--port] [--no-open] [--json]` | The web workbench (what `ultimate` runs) |
| `ultimateharness stats [--days N] [--by-model]` | Token use, next to Codex and Claude Code from their local logs |
| `ultimateharness doctor` | Offline environment and security self-check (no API calls) |
| `ultimateharness gc [--days N] [--dry-run]` | Reclaim disk space under `~/.ultimateharness` |
| `ultimateharness update` | Upgrade with the tool that installed it (uv, pipx, or pip) |
| `ultimateharness check [service]` | A live check of a provider or sign-in with a tiny agent run |

## How it works

A session is a directory under `~/.ultimateharness/sessions/<id>/`:

| File | What it is |
|---|---|
| `prompt.md` | The system prompt, loaded once at startup |
| `config.json` | Runtime settings, with every key documented in the file |
| `transcript.json` | The input items sent to the model, rewritten after every turn |
| `log/` | `journal.jsonl`, `harness.log`, full tool outputs |
| `.state/` | Counters, hashes, the last good transcript |

The loop is one ReAct turn: send the transcript, run the `bash` calls the model asks for, append the results, repeat.
Only transcript edits are adopted at run time — when the model rewrites `transcript.json` to cut what it no longer
needs, the edited file replaces the in-memory transcript before the next call (and is reverted, with the error shown,
if the API rejects it). The call trace — every request as sent, every outcome, every context edit — is kept in
`~/.ultimateharness/trace/<id>/`, outside the tree the model reads.

Your own instructions live in `~/.ultimateharness/AGENTS.md` (every session) and in a project's `AGENTS.md` (loaded
only in a folder you have trusted). Skills follow the Agent Skills format: a directory with a `SKILL.md` under
`~/.ultimateharness/skills/`, `~/.agents/skills/`, or a project's `.agents/skills/`. MCP servers are added with
`ultimateharness mcp add` and reached from `bash` with `ultimateharness mcp tools` and `ultimateharness mcp call`.

## Security

UltimateHarness is a local tool that acts with your permissions. It has no sandbox and no approval prompt: you draw
the boundary around it, and inside it every decision is the model's.

- **Commands run as you.** Every command the model runs can read and write any file your account can, use the
  network, and use your credentials. A `pre_bash` hook in `~/.ultimateharness/config.json` sees each command first
  and can refuse it.
- **For code you do not trust, use a container or a VM.**
- **Repository content is untrusted input.** The first time you start in a folder it asks whether you trust it;
  `AGENTS.md` and project skills are loaded only in a folder you have trusted.
- **The browser interface is local.** `ultimateharness web` listens on `127.0.0.1` and answers only requests that
  carry the token in the address it prints. Whoever has that address while it runs can run commands as you.
- **Undo is a convenience, not a backup.** Snapshots exclude files your `.gitignore` excludes, files over 1 MB,
  dependency and cache folders, and anything outside the working directory.
- **No telemetry.** Beyond the model service you configure and the MCP servers you add, the only external requests
  are: site favicons for public web links (Google's favicon service, never for private hosts or IP addresses), the
  model catalog at most once a day (`"model_catalog_url": null` turns it off), and an update check
  (`"update_check": false` or `FREEHAND_NO_UPDATE_CHECK=1` turns it off).

Settings live in `~/.ultimateharness/config.json` (or `$FREEHAND_HOME`), credentials in `auth.json` (mode `0600` on
macOS and Linux). A `config.json` that is not valid JSON stops startup with the line and column of the mistake; it is
never replaced by defaults and never written over.

## Development

```bash
uv sync --extra dev
uv run pytest -q
uv run pyflakes src tests
```

To run the workbench from a checkout:

```bash
uv run ultimateharness web
```

The Python server serves the plain JavaScript application in `src/ultimateharness/web/` directly; no frontend build
step is needed. The runtime in `src/ultimateharness/runtime/` stays stdlib-only and Python 3.9-compatible so it can
run inside task containers.

The screenshots in `docs/screenshots/` are captured from the running workbench against a scripted model — see
`scripts/capture_screenshots.py`.

## Project origin and license

UltimateHarness is an independent repository, **not a GitHub fork**. Its agent runtime and core application are
adapted from Microsoft's [FreeHand](https://github.com/microsoft/FreeHand), distributed under the MIT License; the
original license and third-party notices are retained here. The web interface has been rebranded and restyled for
UltimateHarness.

Released under the [MIT License](LICENSE). Third-party notices: compaction adapted from
[pi-mono](https://github.com/badlogic/pi-mono) (MIT), model icons from [LobeHub](https://github.com/lobehub/lobe-icons)
(MIT), model metadata from [models.dev](https://github.com/anomalyco/models.dev) (MIT), file-type icons derived from
[@pierre/trees](https://www.npmjs.com/package/@pierre/trees) (Apache-2.0) and [Lucide](https://lucide.dev) (ISC).
