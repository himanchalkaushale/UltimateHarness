"""Capture real screenshots of the UltimateHarness web workbench against a scripted model."""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
HOME = Path(tempfile.mkdtemp(prefix="uh-shots-home-"))
os.environ["FREEHAND_HOME"] = str(HOME)

from ultimateharness import server, session  # noqa: E402
from fakes import FakeResponses, call, say  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

def _force(func, path, exc):
    os.chmod(path, stat.S_IWRITE)
    func(path)


PROJECT = Path.home() / "orbit-notes"
if PROJECT.exists():
    shutil.rmtree(PROJECT, onexc=_force)
PROJECT.mkdir(parents=True)
(PROJECT / "README.md").write_text(
    "# Orbit Notes\n\nA small note-taking web app.\n\n## Run\n\n```bash\nnpm install\nnpm run dev\n```\n",
    encoding="utf-8")
(PROJECT / "package.json").write_text(json.dumps({
    "name": "orbit-notes", "version": "0.3.0", "private": True,
    "scripts": {"dev": "vite", "test": "node --test", "build": "vite build"},
    "dependencies": {"react": "^19.0.0", "react-dom": "^19.0.0"},
    "devDependencies": {"vite": "^7.0.0"},
}, indent=2) + "\n", encoding="utf-8")
(PROJECT / "src").mkdir()
(PROJECT / "src" / "notes.js").write_text(
    "export function addNote(notes, text) {\n  return [...notes, { id: crypto.randomUUID(), text, done: false }];\n}\n\n"
    "export function toggleNote(notes, id) {\n  return notes.map(n => n.id === id ? { ...n, done: !n.done } : n);\n}\n",
    encoding="utf-8")
(PROJECT / "src" / "notes.test.js").write_text(
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import { addNote, toggleNote } from './notes.js';\n\n"
    "test('adds a note', () => {\n  assert.equal(addNote([], 'buy milk').length, 1);\n});\n\n"
    "test('toggles a note', () => {\n  const [n] = addNote([], 'buy milk');\n  assert.equal(toggleNote([n], n.id)[0].done, true);\n});\n",
    encoding="utf-8")
(PROJECT / "AGENTS.md").write_text(
    "# Project notes\n\n- Run `npm test` before every commit.\n- Keep modules small and pure.\n", encoding="utf-8")
(PROJECT / ".gitignore").write_text("node_modules/\ndist/\n", encoding="utf-8")

# A real Git repository with one commit, so the Git panel has something to show.
git = ["git", "-c", "user.name=Himan", "-c", "user.email=himan@example.com"]
subprocess.run(git + ["init", "-q", "-b", "main"], cwd=PROJECT, check=True)
subprocess.run(git + ["add", "-A"], cwd=PROJECT, check=True)
subprocess.run(git + ["commit", "-q", "-m", "Initial commit: notes helpers and tests"], cwd=PROJECT, check=True)

# The model edits src/notes.js (a real change the Changes panel can diff) and runs the tests.
NEW_NOTES = (
    "export function addNote(notes, text) {\n  return [...notes, { id: crypto.randomUUID(), text, done: false }];\n}\n\n"
    "export function toggleNote(notes, id) {\n  return notes.map(n => n.id === id ? { ...n, done: !n.done } : n);\n}\n\n"
    "export function removeNote(notes, id) {\n  return notes.filter(n => n.id !== id);\n}\n")
EDIT_CMD = (
    "python - <<'PY'\n"
    "from pathlib import Path\n"
    "p = Path('src/notes.js')\n"
    "s = p.read_text()\n"
    "s += \"\\nexport function removeNote(notes, id) {\\n  return notes.filter(n => n.id !== id);\\n}\\n\"\n"
    "p.write_text(s)\n"
    "PY\n"
    "npm test 2>&1 | tail -12")

SCRIPT = [
    [call("bash", 1, command="npm test 2>&1 | tail -12", description="Run the test suite")],
    [say("All **2 tests pass**. Here's what I checked:\n\n"
         "- `addNote` appends a new note with a generated id\n"
         "- `toggleNote` flips `done` without mutating the original\n\n"
         "```js\n"
         "export function toggleNote(notes, id) {\n"
         "  return notes.map(n => n.id === id ? { ...n, done: !n.done } : n);\n"
         "}\n"
         "```\n\n"
         "Want me to add a `removeNote` helper next?")],
    [call("bash", 2, command=EDIT_CMD, description="Add removeNote and rerun the tests")],
    [say("Done — `removeNote` is now in `src/notes.js`:\n\n"
         "```js\n"
         "export function removeNote(notes, id) {\n"
         "  return notes.filter(n => n.id !== id);\n"
         "}\n"
         "```\n\n"
         "The suite still passes (2 tests).")],
]

srv = FakeResponses(SCRIPT)
httpd, hub = server.make_server(PROJECT, 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
session.save_setting("api_base", srv.url)
session.save_setting("model", "gpt-6.1-sol")
session.save_setting("model_catalog_url", None)
session.save_setting("session_titles", "off")
session.set_trust(PROJECT, True)
TERM_HOME = Path(tempfile.mkdtemp(prefix="uh-term-home-"))
(TERM_HOME / ".bash_profile").write_text("PS1='\\W $ '\n", encoding="utf-8")
(TERM_HOME / ".bashrc").write_text("PS1='\\W $ '\n", encoding="utf-8")
os.environ["HOME"] = str(TERM_HOME)
url = server.address(httpd, hub)
print("serving", url, "project", PROJECT, flush=True)


def shot(page, name, theme="light"):
    page.evaluate(f"applyTheme({json.dumps(theme)})")
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / f"{name}-{theme}.png"))
    print("wrote", name, theme, flush=True)


def settle(page):
    page.wait_for_function("view.state && !view.state.busy && !view.sending", timeout=60000)
    page.wait_for_timeout(700)


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                              color_scheme="light", reduced_motion="reduce", bypass_csp=True)
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_function("Boolean(view.overview && view.overview.version)", timeout=30000)
    page.wait_for_timeout(1500)

    # 1. Welcome / new conversation
    shot(page, "welcome", "light")
    shot(page, "welcome", "dark")

    # 2. A real conversation: the model runs the tests, then edits a file
    page.evaluate("applyTheme('light')")
    page.fill("#input", "Run the tests and tell me if anything fails.")
    page.press("#input", "Enter")
    settle(page)
    page.wait_for_timeout(900)
    shot(page, "conversation", "light")
    shot(page, "conversation", "dark")

    page.evaluate("applyTheme('light')")
    page.fill("#input", "Add a removeNote helper and rerun the tests.")
    page.press("#input", "Enter")
    settle(page)
    page.wait_for_timeout(900)
    shot(page, "conversation-edit", "light")

    # 3. Side panel: changes (real diff), files, git
    page.evaluate("document.querySelector('.panel-toggle').click()")
    page.wait_for_timeout(1000)
    shot(page, "changes-panel", "light")
    page.evaluate("document.querySelector('[data-panel=files]')?.click()")
    page.wait_for_timeout(900)
    shot(page, "files-panel", "light")
    page.evaluate("[...document.querySelectorAll('.file-row .file-name')].find(b => b.textContent.trim() === 'src')?.click()")
    page.wait_for_timeout(900)
    page.evaluate("[...document.querySelectorAll('.file-row .file-name')].find(b => b.textContent.includes('notes.js'))?.click()")
    page.wait_for_timeout(1500)
    shot(page, "file-preview", "light")
    page.evaluate("document.querySelector('[data-panel=git]')?.click()")
    page.wait_for_timeout(900)
    shot(page, "git-panel", "light")
    page.evaluate("document.querySelector('.panel-toggle').click()")
    page.wait_for_timeout(400)

    # 4. Model picker
    page.evaluate("document.getElementById('model').click()")
    page.wait_for_timeout(700)
    shot(page, "model-picker", "light")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)

    # 5. Settings: General
    page.evaluate("document.getElementById('settings').click()")
    page.wait_for_timeout(1200)
    shot(page, "settings", "light")
    page.evaluate("document.getElementById('dialog').close()")
    page.wait_for_timeout(300)

    # 6. Terminal drawer (via the workspace overview menu), with a real command typed into it
    page.evaluate("document.querySelector('.workspace-menu').click()")
    page.wait_for_timeout(500)
    page.evaluate("document.querySelector('.overview-terminal').click()")
    page.wait_for_timeout(2500)
    page.evaluate("document.querySelector('.term-input').focus()")
    page.keyboard.type("npm test", delay=40)
    page.keyboard.press("Enter")
    page.wait_for_timeout(2500)
    shot(page, "terminal", "light")
    page.evaluate("document.querySelector('.term-bar .icon[title], .term-bar button[aria-label]')")
    page.evaluate("document.querySelector('.term-bar .icon:last-child')?.click()")
    page.wait_for_timeout(400)

    # 7. Settings -> Models (connections)
    page.evaluate("document.getElementById('settings').click()")
    page.wait_for_timeout(800)
    page.evaluate("document.querySelector('#dialog nav button[data-tab=account]')?.click()")
    page.wait_for_timeout(1200)
    shot(page, "settings-models", "light")
    page.evaluate("document.getElementById('dialog').close()")
    page.wait_for_timeout(300)

    # 8. Activity page
    page.evaluate("document.getElementById('inbox').click()")
    page.wait_for_timeout(900)
    shot(page, "activity", "light")

    # 9. Quick switcher (Go anywhere)
    page.evaluate("document.getElementById('quick').click()")
    page.wait_for_timeout(700)
    shot(page, "quick-switcher", "light")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)

    # 10. The model's context viewer
    page.evaluate("showContext()")
    page.wait_for_timeout(1200)
    shot(page, "context-viewer", "light")

    browser.close()

httpd.shutdown()
httpd.server_close()
srv.close()
shutil.rmtree(HOME, ignore_errors=True)
shutil.rmtree(TERM_HOME, ignore_errors=True)
shutil.rmtree(PROJECT, onexc=_force)
print("done")
