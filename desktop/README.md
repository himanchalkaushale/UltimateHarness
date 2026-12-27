# UltimateHarness Desktop

The Electron desktop shell displays the same locally hosted, custom UltimateHarness workbench as the browser. Agent
execution, session storage, provider access, and workspace tools are supplied by the Python runtime; the desktop
application does not create a separate agent or duplicate session state.

## Development

Requirements: Node 22.12+, Python 3.10+, and [uv](https://docs.astral.sh/uv/).
Desktop packaging targets macOS, Linux x64, and Windows x64; Windows app builds are preview releases. Linux RPM
packages are intended for Fedora, while the release matrix tests Ubuntu.

```bash
uv sync
cd desktop
npm ci
npm start
```

For a desktop smoke run, use `npm run smoke`. Build an unpacked application with `npm run app`, or platform
installers with `npm run dist`. Build on the target operating system and architecture. Linux installer builds also
need `rpmbuild` and `xz`; Windows sessions require [Git for Windows](https://git-scm.com/download/win).

The desktop window and `ultimateharness web` share the local server and session data. The server only listens on
loopback and authenticates requests with a per-run token. See [`../docs/windows.md`](../docs/windows.md) for Windows
setup and [`../docs/security.md`](../docs/security.md) for security boundaries.

**Bootstrapping old previews:** 0.1.0/0.1.1 already shipped with the old updater. Install the first release containing
this update-chain fix manually; changing the workflow cannot repair code in those installed copies. Developer ID
credentials and a signed-to-signed upgrade test on clean target machines are still required before claiming that
macOS automatic updates have shipped successfully. The offline checks do not substitute for that test.

The app offers startup retry, a development CLI picker, data-folder access, and **Help → Service Health & Recovery**.
The server stores drafts/preferences independently of the HTTP port. Desktop changes also have a private local
write-ahead backup until the service acknowledges them. Service restart preserves saved conversations and drafts,
refuses to interrupt model turns, and closes integrated terminals. The recovery copy is in Electron's user-data
folder; ordinary session/credential data remains under `FREEHAND_HOME` (normally `~/.freehand`).

See [the workbench guide](../docs/workbench.md) for all panels and their safety/compatibility boundaries.
