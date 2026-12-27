"""Stop/rewind and save notices must describe the current view, not a stale request."""
from __future__ import annotations

import json

import pytest

from browser_ui import click
from test_web_daily import hold_requests
from test_web_workbench import start
import test_web_e2e as e2e
import test_workbench as wb

chrome_page = e2e.chrome_page
client = wb.client


def test_bare_root_opens_authenticated_session_and_restores_its_draft(client, chrome_page):
    sid = wb.create(client)
    address = f"{client.base}/#{sid}"
    chrome_page.navigate(address)
    chrome_page.wait_for(f"view.session === {json.dumps(sid)} && Boolean(view.state) && Boolean(view.overview)")
    assert chrome_page.eval("$('notice').hidden && !new URLSearchParams(location.search).has('token')")

    chrome_page.eval("setInput('Draft restored from bare root'); keepDraft(); saveDrafts()")
    assert chrome_page.eval("freehandStorage.flush()")
    chrome_page.navigate(address)
    chrome_page.wait_for(f"view.session === {json.dumps(sid)} && input.value === 'Draft restored from bare root'")
    assert chrome_page.eval("$('notice').hidden && view.session === view.state.id")
    assert not chrome_page.exceptions


def test_sidebar_text_and_centered_horse_logo_render_in_both_themes(client, chrome_page):
    sid = wb.create(client)
    start(chrome_page, client, sid)
    chrome_page.eval("applyTheme('light')")
    chrome_page.wait_for("document.querySelector('.welcome-mark')?.complete && "
                         "new URL(document.querySelector('.welcome-mark').src).pathname === "
                         "'/ultimateharness-logo.png'")
    light = chrome_page.eval("""(() => {
      const image = document.querySelector('.welcome-mark');
      const rect = image.getBoundingClientRect();
      const sidebar = document.querySelector('#side .brand');
      const wordmark = sidebar.querySelector('.logo-wordmark');
      const range = document.createRange();
      range.selectNodeContents(wordmark);
      const wordRects = [...range.getClientRects()];
      const collapse = document.querySelector('#hide-side').getBoundingClientRect();
      const wordStyle = getComputedStyle(wordmark);
      return {shown: getComputedStyle(image).display !== 'none', width: rect.width, height: rect.height,
        widthNatural: image.naturalWidth, background: getComputedStyle(image).backgroundColor,
        src: new URL(image.src).pathname, sidebarText: sidebar.textContent.trim(),
        sidebarImages: sidebar.querySelectorAll('img').length, inWelcome: Boolean(image.closest('#log .welcome')),
        fontFamily: wordStyle.fontFamily, fontSize: wordStyle.fontSize, fontWeight: wordStyle.fontWeight,
        color: wordStyle.color, lines: wordRects.length, textRight: wordRects[0]?.right,
        collapseLeft: collapse.left, favicon: new URL(document.querySelector('#app-favicon').href).pathname,
        faviconType: document.querySelector('#app-favicon').type};
    })()""")
    assert light["shown"] and light["src"] == "/ultimateharness-logo.png" and light["inWelcome"]
    assert light["widthNatural"] == 1664 and light["width"] == 217
    assert abs(light["height"] / light["width"] - 1360 / 1664) < 0.01
    assert light["background"] == "rgba(0, 0, 0, 0)"
    assert light["sidebarText"] == "UltimateHarness" and light["sidebarImages"] == 0
    assert light["fontFamily"].endswith("serif")
    assert light["fontSize"] == "20px" and light["fontWeight"] == "700"
    assert light["color"] == "rgb(37, 37, 31)" and light["lines"] == 1
    assert light["textRight"] + 4 <= light["collapseLeft"]
    assert light["favicon"] == "/ultimate-favicon.svg" and light["faviconType"] == "image/svg+xml"

    chrome_page.eval("applyTheme('dark')")
    chrome_page.wait_for("document.querySelector('.welcome-mark')?.complete && "
                         "new URL(document.querySelector('.welcome-mark').src).pathname === "
                         "'/ultimateharness-logo-dark.png'")
    dark = chrome_page.eval("""(() => {
      const image = document.querySelector('.welcome-mark');
      const rect = image.getBoundingClientRect();
      const wordmark = document.querySelector('#side .logo-wordmark');
      return {shown: getComputedStyle(image).display !== 'none', width: rect.width, height: rect.height,
        widthNatural: image.naturalWidth, background: getComputedStyle(image).backgroundColor,
        radius: getComputedStyle(image).borderRadius, src: new URL(image.src).pathname,
        favicon: new URL(document.querySelector('#app-favicon').href).pathname,
        faviconType: document.querySelector('#app-favicon').type,
        wordmarkColor: getComputedStyle(wordmark).color};
    })()""")
    assert dark["shown"] and dark["width"] == 217
    assert dark["src"] == "/ultimateharness-logo-dark.png" and dark["widthNatural"] == 1664
    assert dark["background"] == "rgba(0, 0, 0, 0)" and dark["radius"] != "0px"
    assert dark["favicon"] == "/ultimateharness-logo-dark.png" and dark["faviconType"] == "image/png"
    assert dark["wordmarkColor"] == "rgb(240, 238, 229)"
    chrome_page.eval("applyTheme('light')")
    chrome_page.wait_for("new URL(document.querySelector('.welcome-mark').src).pathname === "
                         "'/ultimateharness-logo.png' && "
                         "new URL(document.querySelector('#app-favicon').href).pathname === "
                         "'/ultimate-favicon.svg'")
    assert not chrome_page.exceptions


@pytest.fixture()
def stopped(client, chrome_page):
    sid = wb.create(client)
    controller = client.hub.controller(sid)
    text = "Take this stopped message back"
    controller.agent.items.append(controller.agent.provider.user([{"type": "input_text", "text": text}]))
    controller.agent.journal("user", text=text)
    controller.agent.save_transcript()
    controller.agent.interrupted()
    controller.mine()  # Fixture setup is not an external edit that should redraw the page during a click.
    start(chrome_page, client, sid)
    chrome_page.wait_for("view.stream?.readyState === EventSource.OPEN && sessionReady === null")
    yield chrome_page
    assert controller.agent.meta["model_calls"] == 0
    assert not chrome_page.exceptions


def begin_rewind(page):
    click(page, ".you .back")
    page.wait_for("dialog.open && Boolean(dialog.querySelector('.rewind-confirm:not(:disabled)'))")
    if page.eval("dialog.querySelector('[name=revert-files]').checked"):
        click(page, "#dialog [name=revert-files]")
    click(page, "#dialog .rewind-confirm")


def test_rewind_refreshes_stale_busy_state_after_stop(stopped):
    stopped.eval("setState({...view.state, busy:true, stopping:true})")
    begin_rewind(stopped)
    stopped.wait_for("input.value === 'Take this stopped message back'")
    assert stopped.eval("!view.state.busy && !view.state.stopping && $('notice').hidden")
    assert stopped.eval("!log.querySelector('.you')")


@pytest.mark.parametrize("destination", ["new", "other"])
def test_rewind_error_notice_is_cleared_on_navigation(stopped, client, destination):
    hold_requests(stopped, "path.endsWith('/rewind')")
    begin_rewind(stopped)
    stopped.eval("held[0].reject(new Error('This waits until the model is done.'))")
    stopped.wait_for("!$('notice').hidden")
    if destination == "new":
        click(stopped, "#new")
    else:
        stopped.eval(f"openSession({json.dumps(wb.create(client))})")
    assert stopped.eval("$('notice').hidden && !$('notice').textContent")


@pytest.mark.parametrize("outcome", ["error", "success"])
def test_late_rewind_response_cannot_change_another_conversation(stopped, client, outcome):
    hold_requests(stopped, "path.endsWith('/rewind')")
    begin_rewind(stopped)
    sid = wb.create(client)
    stopped.eval(f"openSession({json.dumps(sid)})")
    stopped.eval("setInput('New conversation draft')")
    if outcome == "error":
        stopped.eval("held[0].reject(new Error('This waits until the model is done.'))")
    else:
        stopped.eval("held[0].resume()")
    stopped.eval("new Promise(resolve => setTimeout(resolve, 150))")
    assert stopped.eval("$('notice').hidden && input.value === 'New conversation draft'")
    assert stopped.eval("view.session === view.state.id")
    assert stopped.eval("view.session") == sid


def test_switch_while_confirming_rewind_never_targets_the_new_session(stopped, client):
    hold_requests(stopped, "path.endsWith('/rewind')")
    click(stopped, ".you .back")
    stopped.wait_for("dialog.open")
    stopped.eval(f"openSession({json.dumps(wb.create(client))})")
    assert stopped.eval("!dialog.open && held.length === 0 && $('notice').hidden")


def test_late_stop_failure_cannot_unstop_the_new_session(stopped, client):
    hold_requests(stopped, "path.endsWith('/interrupt')")
    stopped.eval("setState({...view.state, busy:true, stopping:false}); stop()")
    stopped.eval(f"openSession({json.dumps(wb.create(client))})")
    stopped.eval("setState({...view.state, busy:true, stopping:true}); "
                 "held[0].reject(new Error('Failed to stop old conversation'))")
    assert stopped.eval("view.state.stopping && $('notice').hidden")


@pytest.mark.parametrize("leaving", [False, True])
def test_chinese_draft_larger_than_keepalive_byte_limit_saves(client, chrome_page, leaving):
    sid = wb.create(client)
    start(chrome_page, client, sid)
    chrome_page.eval("setInput('草'.repeat(30000)); keepDraft(); saveDrafts()")
    assert chrome_page.eval(f"freehandStorage.flush({json.dumps(leaving)})")
    assert chrome_page.eval("!freehandStorage.error && document.querySelector('.draft-storage-status').hidden")
    data = wb.get(client, "state")[1]
    assert json.loads(data["freehand.drafts"])[sid] == "草" * 30000
    assert not chrome_page.exceptions


@pytest.mark.parametrize("retry", ["online", "click"])
def test_failed_draft_sync_retries_and_clears_the_warning(client, chrome_page, retry):
    sid = wb.create(client)
    start(chrome_page, client, sid)
    chrome_page.eval("freehandStorage.flush()")
    chrome_page.eval("window.realFetch = fetch; window.failSave = true; fetch = (path, opts) => "
                     "path === '/api/workbench/state' && failSave ? Promise.reject(new TypeError('Failed to fetch')) "
                     ": realFetch(path, opts); setInput('Draft stays safe'); keepDraft(); saveDrafts()")
    assert not chrome_page.eval("freehandStorage.flush()")
    chrome_page.wait_for("!document.querySelector('.draft-storage-status').hidden")
    assert chrome_page.eval("input.value") == "Draft stays safe"
    chrome_page.eval("failSave = false")
    if retry == "online":
        chrome_page.eval("dispatchEvent(new Event('online'))")
    else:
        click(chrome_page, ".draft-storage-status")
    chrome_page.wait_for("document.querySelector('.draft-storage-status').hidden")
    assert not chrome_page.eval("freehandStorage.error")
    assert json.loads(wb.get(client, "state")[1]["freehand.drafts"])[sid] == "Draft stays safe"
    assert not chrome_page.exceptions


@pytest.mark.parametrize("outcome", ["error", "success"])
def test_late_connection_probe_cannot_revive_old_session_or_notice(stopped, client, outcome):
    hold_requests(stopped, "path === '/api/ping'")
    stopped.eval("watchServer(view.session, view.stream)")
    stopped.wait_for("held.length === 1")
    sid = wb.create(client)
    stopped.eval(f"openSession({json.dumps(sid)})")
    if outcome == "error":
        stopped.eval("held[0].reject(Object.assign(new Error('Old connection is gone'), {code:'gone'}))")
    else:
        stopped.eval("held[0].resolve({ok:true})")
    stopped.eval("new Promise(resolve => setTimeout(resolve, 150))")
    assert stopped.eval("view.session") == sid
    assert stopped.eval("$('notice').hidden")


def test_failed_connection_probe_does_not_pretend_running_turn_is_idle(stopped):
    hold_requests(stopped, "path === '/api/ping'")
    stopped.eval("view.stream.close(); setState({...view.state, busy:true, stopping:true}); "
                 "watchServer(view.session, view.stream)")
    stopped.wait_for("held.length === 1")
    stopped.eval("held[0].reject(Object.assign(new Error('Connection interrupted'), {code:'gone'}))")
    stopped.wait_for("!$('notice').hidden")
    assert stopped.eval("view.state.busy && view.state.stopping")


def test_stale_warning_requires_a_replaced_server_instance(client, chrome_page):
    sid = wb.create(client)
    start(chrome_page, client, sid)
    chrome_page.eval("setInput('Keep this draft'); keepDraft()")
    chrome_page.eval("window.freehandAuthHeaders = () => ({Authorization:'Bearer invalid'}); "
                     "loadOverview().catch(error => notice(error.message))")
    chrome_page.wait_for("!$('notice').hidden")
    assert "server that has since restarted" not in chrome_page.eval("$('notice').textContent")
    assert chrome_page.eval("input.value") == "Keep this draft"
    assert chrome_page.eval("view.session") == sid

    chrome_page.eval("notice(''); window.freehandAuthHeaders = () => "
                     f"({{Authorization:'Bearer {client.hub.token}'}})")
    client.hub.instance_id = "replaced-server-instance"
    chrome_page.eval("loadOverview().catch(error => notice(error.message))")
    chrome_page.wait_for("$('notice').textContent.includes('server that has since restarted')")
    assert chrome_page.eval("input.value") == "Keep this draft"
    assert chrome_page.eval("view.session") == sid
