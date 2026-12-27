"""Reasoning efforts per model and service, from the catalog's reasoning_options; no inference calls."""
from __future__ import annotations

import pytest

from ultimateharness import modelmetadata, session, display as ui
from ultimateharness.runtime import auth, providers
from test_provider_conformance import _dummy_agent
import test_workbench as wb

client = wb.client
KIMI = "https://api.moonshot.ai/v1"


def use_kimi(model="kimi-k3.1-pro", effort=None):
    for key, value in {"provider": "openai-chat", "api_base": KIMI, "api_key_env": "MOONSHOT_API_KEY",
                       "model": model, "reasoning_effort": effort}.items():
        if value is not None:
            session.save_setting(key, value)


@pytest.mark.parametrize("options, levels", [
    ([{"type": "effort", "values": ["low", "high", "max"]}], "low high max"),
    ([{"type": "toggle"}], "none high"),                            # off, and on at the default level
    ([{"type": "toggle"}, {"type": "effort", "values": ["max", "minimal", "high"]}], "none high max"),
    ([{"type": "effort", "values": ["max", "none", "low"]}], "none low max"),
    ([], ""),                                                       # thinks, but cannot be set
    ([{"type": "budget_tokens", "min": 1024}], None),               # no Freehand setting for a budget
    (None, None), ("toggle", None), ([{"type": "effort", "values": "low"}], None)])
def test_catalog_reasoning_options_become_freehand_levels(options, levels):
    assert modelmetadata.effort_levels(options) == levels


def test_levels_are_kept_per_service_and_looked_up_by_the_api_host():
    def entry(*options):
        return {"reasoning_options": list(options)}
    effort = lambda *values: {"type": "effort", "values": list(values)}         # noqa: E731
    catalog = {"moonshotai": {"api": KIMI, "models": {"kimi-k3": entry(effort("low", "high", "max"))}},
               "resale": {"api": "https://resale.example/v1", "models": {"kimi-k3": entry({"type": "toggle"})}},
               "anthropic": {"models": {"claude-x": entry(effort("low", "max"))}},
               "google-vertex": {"models": {"claude-x@default": entry()}},
               "twins-a": {"api": "https://twins.example/a", "models": {"m": entry(effort("low", "high"))}},
               "twins-b": {"api": "https://twins.example/b", "models": {"m": entry(effort("high", "max"))}},
               "budget": {"api": "https://budget.example", "models": {"m": entry({"type": "budget_tokens"})}},
               "broken": None}
    table = modelmetadata.build_efforts(catalog)
    assert table == {"api.moonshot.ai": {"kimi-k3": "low high max"}, "resale.example": {"kimi-k3": "none high"},
                     "anthropic": {"claude-x": "low max"}, "google-vertex": {"claude-x@default": ""},
                     "twins.example": {"m": "high"}}                # one host, two providers: what both accept

    def look(base, model):
        return modelmetadata.efforts([table], base, model)
    assert look(KIMI, "kimi-k3") == ["low", "high", "max"]
    assert look("https://resale.example/v1", "moonshotai/kimi-k3") == ["none", "high"]
    assert look("https://api.anthropic.com", "claude-x") == ["low", "max"]          # a provider without an address
    assert look("https://aiplatform.googleapis.com/v1/projects/p/locations/global", "claude-x") == []
    assert look("http://127.0.0.1:4000/v1", "kimi-k3") is None                       # a gateway: not known
    assert look("", "kimi-k3") is None and look(KIMI, "") is None
    assert modelmetadata.clean_efforts({"h": {"m": "low max", "bad": "loud", "n": 3}, "x": []}) == {"h": {"m": "low max"}}


def test_the_bundled_snapshot_has_the_levels_the_services_document():
    def look(base, model):
        return modelmetadata.efforts([modelmetadata.bundled_efforts()], base, model)
    assert look(KIMI, "kimi-k3.1-pro") == ["low", "high", "max"]
    assert look("https://open.bigmodel.cn/api/paas/v4", "glm-5.2") == ["none", "high", "max"]
    assert look("https://api.minimax.io/v1", "MiniMax-M3") == ["none", "high"]
    assert look("https://api.minimax.cn/v1", "MiniMax-M4") == ["low", "medium", "high", "xhigh", "max"]


@pytest.mark.parametrize("effort, levels, sent", [
    ("medium", ["low", "high", "max"], "low"),                      # unsupported: the nearest lower level, never up
    ("xhigh", ["low", "high", "max"], "high"),
    ("low", ["high", "max"], None),                                 # no lower level: omitted
    ("none", ["low", "high", "max"], None),                         # never turn an enabled level into "none"
    ("max", ["none", "low", "medium", "high", "xhigh"], "xhigh"),
    ("high", ["low", "high"], "high"),
    ("high", [], None)])                                            # cannot be set: omitted
def test_an_effort_a_model_does_not_take_goes_down_never_up(effort, levels, sent):
    plan = providers.plan_effort(providers.CHAT, "api.sarvam.ai", "deepseekv4.1-flash-1214", effort, levels)
    assert plan.sent == sent
    if sent is None:
        assert plan.fields == {} and plan.warning
    else:
        assert plan.fields == {"reasoning_effort": sent}


def test_new_sessions_and_model_switches_keep_the_wanted_effort(tmp_path):
    use_kimi(effort="medium")
    cfg = session.new_config(tmp_path, interactive=True)
    # The wanted effort is kept; effort_plan decides what is sent for the model.
    assert cfg["reasoning_effort"] == "medium" and session.model_efforts(cfg) == ["low", "high", "max"]
    assert session.effort_plan(cfg).sent == "low"
    # model_changes never rewrites the wanted effort
    assert "reasoning_effort" not in session.model_changes({**cfg, "reasoning_effort": "xhigh"}, "kimi-k3.1-pro")
    assert "reasoning_effort" not in session.model_changes(cfg, "kimi-k2.7-code")     # set by the model
    assert session.model_efforts(cfg, "kimi-k2.7-code") == []
    # a gateway: the model name still has a mapping (kimi-k3), levels unknown -> the generic list, unverified
    assert session.model_efforts({**cfg, "api_base": "http://127.0.0.1:4000/v1"}) == list(ui.EFFORTS)
    assert session.effort_plan({**cfg, "api_base": "http://127.0.0.1:4000/v1"}).unverified is True


def test_catalog_sync_stores_the_levels_and_a_model_list_refresh_keeps_them(monkeypatch):
    catalog = {"svc": {"api": "https://svc.example/v1", "models": {"m": {
        "limit": {"context": 1000, "output": 100}, "reasoning_options": [{"type": "toggle"}]}}}}
    monkeypatch.setattr(auth, "get_json", lambda *a, **kw: catalog)
    assert session.sync_catalog() == 1
    assert session.model_efforts({"api_base": "https://svc.example/v1"}, "m") == ["off", "on"]
    monkeypatch.setattr(auth, "get_json", lambda *a, **kw: {"data": [{"id": "m"}]})
    session.refresh_models("token", "https://svc.example/v1", providers.CHAT)
    assert session.model_efforts({"api_base": "https://svc.example/v1"}, "m") == ["off", "on"]


def test_a_model_list_reads_the_synced_levels_once_however_many_models_it_has(tmp_path, monkeypatch):
    catalog = {"svc": {"api": "https://svc.example/v1", "models": {"m": {
        "limit": {"context": 1000, "output": 100}, "reasoning_options": [{"type": "toggle"}]}}}}
    monkeypatch.setattr(auth, "get_json", lambda *a, **kw: catalog)
    assert session.sync_catalog() == 1
    for key, value in {"provider": "openai-chat", "api_base": "https://svc.example/v1", "model": "m"}.items():
        session.save_setting(key, value)
    cfg = session.new_config(tmp_path, interactive=True)
    names = ["m", *(f"other-{i}" for i in range(50))]
    monkeypatch.setattr(ui, "models_now", lambda cfg: names)
    reads, read = [], session.models_cache
    monkeypatch.setattr(session, "models_cache", lambda: reads.append(1) or read())
    efforts = ui.models_reply(cfg)["efforts"]
    # The synced catalog is megabytes: parsed again for every listed model, it held the picker up for seconds.
    assert len(reads) == 1
    # svc.example has no effort mapping: no options are offered (rule 3)
    assert efforts["m"] == [] and efforts["other-0"] == []
    assert efforts == {name: session.model_efforts(cfg, name) for name in names}


def test_a_new_session_looks_its_context_window_up_once(tmp_path, monkeypatch):
    looked, lookup = [], session.context_window
    monkeypatch.setattr(session, "context_window", lambda *a, **kw: looked.append(lookup(*a, **kw)) or looked[-1])
    cfg = session.new_config(tmp_path, interactive=True)
    # Each lookup parses the synced catalog: the second one was for a value that was never used.
    assert looked == [cfg["context_window"]]


def test_the_browser_is_offered_and_may_set_only_the_efforts_of_the_model(client, monkeypatch):
    use_kimi(effort="medium")
    assert client.request("/api/state")[1]["efforts"] == ["low", "high", "max"]
    sid = wb.create(client)
    state = client.request(f"/api/sessions/{sid}")[1]["state"]
    assert state["efforts"] == ["low", "high", "max"] and state["reasoning_effort"] == "medium"
    assert state["wanted_effort"] == "medium" and state["sent_effort"] == "low"
    status, error = client.request(f"/api/sessions/{sid}/config", {"key": "reasoning_effort", "value": "medium"})
    assert status == 409 and "low, high or max" in str(error)
    assert client.request(f"/api/sessions/{sid}/config", {"key": "reasoning_effort", "value": "max"})[0] == 200
    changed = client.request(f"/api/sessions/{sid}/config", {"key": "model", "value": "kimi-k2.6"})[1]["state"]
    assert changed["efforts"] == ["off", "on"] and changed["reasoning_effort"] == "max"
    monkeypatch.setattr(ui, "list_models", lambda cfg: ["kimi-k3.1-pro", "kimi-k2.7-code"])
    assert client.request(f"/api/sessions/{sid}/models")[1]["efforts"] == {
        "kimi-k3.1-pro": ["low", "high", "max"], "kimi-k2.7-code": []}


def test_names_said_for_the_levels():
    assert ui.effort_label("none", ["none", "high"]) == "off" and ui.effort_label("high", ["none", "high"]) == "on"
    assert ui.effort_label("high", ["none", "high", "max"]) == "high"
    assert ui.efforts_text(["low", "high", "max"]) == "low, high or max"


@pytest.mark.parametrize("model", ["claude-opus-5-5", "claude-haiku-5-5"])
def test_claude_turns_thinking_off_for_none_instead_of_sending_an_effort_it_rejects(model):
    params = providers.Anthropic().params(_dummy_agent(model, "https://api.anthropic.com", effort="none"))
    assert params["thinking"] == {"type": "disabled"} and "output_config" not in params


def test_mistral_medium_35_defaults_fit_without_changing_other_services(tmp_path):
    overrides = {"provider": "openai-chat", "api_base": "https://api.mistral.ai/v1",
                 "model": "mistral-medium-3.5"}
    cfg = session.new_config(tmp_path, interactive=False, overrides=overrides)
    assert cfg["reasoning_effort"] == "high"
    cfg = session.new_config(tmp_path, interactive=False, overrides={**overrides, "reasoning_effort": "none"})
    assert cfg["reasoning_effort"] == "none"
    assert session.model_efforts({**cfg, "api_base": "https://gateway.example/v1"}) == list(ui.EFFORTS)
    assert session.model_efforts({**cfg, "api_base": "https://api.cortecs.ai/v1"}) == []


def test_a_service_that_publishes_its_models_efforts_has_them_offered(monkeypatch):
    # Sarvam's /v2/models lists each model's reasoning.efforts; the picker offers what the service says.
    listing = {"object": "list", "data": [
        {"id": "deepseekv4.1-flash-1214", "reasoning": {"efforts": ["none", "low", "high", "max"]}},
        {"id": "kimi-k3.1-pro", "reasoning": {"efforts": ["low", "medium", "high", "max"]}},
        {"id": "plain-model"},
    ]}
    monkeypatch.setattr(auth, "get_json", lambda url, token=None, timeout=5: listing)
    listed = auth.list_models("k", "https://api.sarvam.ai/v2")
    assert listed[0]["efforts"] == ["none", "low", "high", "max"]
    assert listed[1]["efforts"] == ["low", "medium", "high", "max"]
    assert "efforts" not in listed[2]
    session.remember_efforts("https://api.sarvam.ai/v2", listed)
    cfg = {"api_base": "https://api.sarvam.ai/v2", "model": "deepseekv4.1-flash-1214"}
    assert session.model_efforts(cfg) == ["none", "low", "high", "max"]
    assert session.model_efforts(cfg, "kimi-k3.1-pro") == ["low", "medium", "high", "max"]


def test_published_efforts_win_over_the_catalog_and_keep_only_settable_levels(monkeypatch):
    session.remember_efforts("https://api.sarvam.ai/v2", [
        {"slug": "deepseekv4.1-flash-1214", "efforts": ["none", "low", "high", "max"]},
        {"slug": "odd", "efforts": ["bogus", "high"]},
    ])
    cfg = {"api_base": "https://api.sarvam.ai/v2", "model": "deepseekv4.1-flash-1214"}
    assert session.model_efforts(cfg) == ["none", "low", "high", "max"]
    assert session.model_efforts(cfg, "odd") == ["high"]          # an unknown level is dropped, not offered
    # another host is untouched: the catalog still answers for it
    assert session.model_efforts({"api_base": "https://api.moonshot.ai/v1", "model": "kimi-k3.1-pro"}) == \
        ["low", "high", "max"]


def test_model_discovery_remembers_the_levels_the_service_publishes(monkeypatch):
    monkeypatch.setattr(auth, "list_models", lambda token, base: [
        {"slug": "deepseekv4.1-flash-1214", "name": "deepseekv4.1-flash-1214",
         "efforts": ["none", "low", "high", "max"]}])
    cfg = {"provider": "openai-chat", "api_base": "https://api.sarvam.ai/v2", "model": "deepseekv4.1-flash-1214"}
    assert ui._fetch_models(cfg) == ["deepseekv4.1-flash-1214"]
    assert session.model_efforts(cfg) == ["none", "low", "high", "max"]


def test_a_model_published_as_toggle_only_is_offered_off_and_on():
    # Sarvam publishes qwen38-27b with efforts ["none"]: it can be turned off, not set to a level.
    session.remember_efforts("https://api.sarvam.ai/v2", [
        {"slug": "qwen38-27b", "efforts": ["none"]},
        {"slug": "glm5.3", "efforts": ["low", "high", "max"]},
    ])
    cfg = {"api_base": "https://api.sarvam.ai/v2"}
    assert session.model_efforts(cfg, "qwen38-27b") == ["off", "on"]
    assert session.model_efforts(cfg, "glm5.3") == ["low", "high", "max"]


def test_a_model_the_catalog_says_does_not_reason_gets_no_effort_options():
    # sarvam-105b-conversations is reasoning: false in the catalog and publishes no levels: no options, not a guess.
    cfg = {"api_base": "https://api.sarvam.ai/v2", "model": "sarvam-105b-conversations"}
    assert session.model_efforts(cfg) == []
    # a model nothing is known about still gets the generic list
    assert session.model_efforts({"api_base": "https://gateway.example/v1", "model": "some-model"}) == \
        list(ui.EFFORTS)


def test_non_chat_models_are_not_offered_in_the_model_picker(monkeypatch):
    listing = {"object": "list", "data": [
        {"id": "deepseekv4.1-flash-1214", "type": "chat", "reasoning": {"efforts": ["none", "low", "high", "max"]}},
        {"id": "clef", "type": "decision"},
        {"id": "embeddinggemma-2", "type": "embedding"},
        {"id": "plain-chat", "type": "chat"},
        {"id": "no-type"},
    ]}
    monkeypatch.setattr(auth, "get_json", lambda url, token=None, timeout=5: listing)
    assert [m["slug"] for m in auth.list_models("k", "https://api.sarvam.ai/v2")] == \
        ["deepseekv4.1-flash-1214", "plain-chat", "no-type"]


def test_switching_to_a_limited_model_and_back_restores_the_wanted_effort(tmp_path):
    # kimi-k3.1-pro takes low/high/max; kimi-k2.6 is toggle-only (off/on). The wanted effort is never rewritten.
    use_kimi(model="kimi-k3.1-pro", effort="max")
    cfg = session.new_config(tmp_path, interactive=True)
    assert cfg["reasoning_effort"] == "max"
    assert session.effort_plan(cfg).sent == "max"
    limited = {**cfg, "model": "kimi-k2.6"}
    assert session.effort_plan(limited).sent == "on"          # toggle-only: on
    assert session.effort_plan(limited).options == ["off", "on"]
    back = {**cfg, "model": "kimi-k3.1-pro"}
    assert session.effort_plan(back).sent == "max"            # the wanted effort is still max
    assert back["reasoning_effort"] == "max"


def test_nested_reasoning_fields_survive_the_merge():
    # Responses: reasoning.summary must survive the effort merge
    agent = _dummy_agent("gpt-5.6-sol", "https://api.openai.com/v1", effort="high")
    agent.cfg["reasoning_summary"] = "auto"
    body = providers.Responses().body(agent, False)
    assert body["reasoning"] == {"effort": "high", "summary": "auto"}
    # Anthropic: thinking.display must survive the effort merge
    agent = _dummy_agent("claude-opus-5-5", "https://api.anthropic.com", effort="high")
    agent.cfg["reasoning_summary"] = "auto"
    params = providers.Anthropic().params(agent)
    assert params["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert params["output_config"] == {"effort": "high"}


def test_effort_warning_is_shown_once_per_session(tmp_path):
    from ultimateharness.runtime.agent import Agent
    session.remember_efforts("https://api.sarvam.ai/v2", [
        {"slug": "deepseekv4.1-flash-1214", "efforts": ["none", "low", "high", "max"]}])
    d = session.create(tmp_path, interactive=True, overrides={
        "provider": "openai-chat", "api_base": "https://api.sarvam.ai/v2",
        "model": "deepseekv4.1-flash-1214", "reasoning_effort": "medium"})
    agent = Agent(d)
    agent.start()
    seen = []
    agent.observer = lambda kind, data: seen.append((kind, data))
    agent._effort_plan = session.effort_plan(agent.cfg)
    agent._note_effort_warning()
    agent._note_effort_warning()
    assert [k for k, _ in seen] == ["effort_warning"]
    assert agent.meta["effort_warning"] and "medium" in agent.meta["effort_warning"]
