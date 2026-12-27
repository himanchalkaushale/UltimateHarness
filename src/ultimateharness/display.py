"""Text the web interface shows: session notes, service names, model discovery and the headless event stream.

The display is an observer on the runtime: it never changes what the model sees.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

from ultimateharness import connections, session
from ultimateharness.runtime import auth, providers
from ultimateharness.runtime.agent import PRICING, Agent, base_model, plan_signs

EFFORTS = ("low", "medium", "high", "xhigh", "max")      # offered for a model whose levels are not known
COMMAND_GROUPS = [
    ("Conversation", {
        "/diff": "file changes since your last message (/diff all: since the first; /diff PATH: one file)",
        "/undo": "put the files back as they were before your last message",
        "/copy": "copy the model's last reply (/copy 2: the one before it; /copy code: a code block in it)",
        "/fork": "copy this conversation into a new session and go on there (also /branch)",
        "/context": "open the model's editable transcript in $EDITOR",
        "/thinking": "show the model's reasoning summaries (full) or leave them out",
        "/export": "save this session as a web page (or Markdown: /export notes.md)",
    }),
    ("Session", {
        "/new": "start a new session in this directory",
        "/resume": "switch to an earlier session (ctrl+a: every folder's; ctrl+r renames, ctrl+d deletes)",
        "/rename": "give this session a title",
        "/status": "model, credentials, context and cost of this session",
        "/quit": "leave (Ctrl-D also works)",
    }),
    ("Model", {
        "/model": "switch the model",
        "/effort": "reasoning effort, among those the model takes",
        "/usage": "this session's tokens and cost (and your ChatGPT plan's page)",
    }),
    ("Setup", {
        "/login": "sign in with ChatGPT, or save an OpenAI or Anthropic API key",
        "/logout": "remove the ChatGPT sign-in or a saved API key",
        "/mcp": "your MCP servers and their tools",
        "/skills": "the skills a new session here is told about",
        "/add-dir": "add a folder to @ file completion",
        "/remove-dir": "remove an additional folder from @ file completion",
        "/theme": "dark or light colours, or auto (the terminal's)",
        "/vim": "vim keys in the input, or back to the usual ones",
        "/mouse": "turn mouse capture off (the terminal selects) or back on (wheel scrolls, drag copies)",
        "/help": "commands and keys",
    }),
]
COMMANDS = {name: about for _, group in COMMAND_GROUPS for name, about in group.items()}

IRREGULAR = {
    "being": "was", "beginning": "began", "breaking": "broke", "bringing": "brought", "building": "built",
    "buying": "bought", "catching": "caught", "choosing": "chose", "coming": "came", "cutting": "cut",
    "dealing": "dealt", "digging": "dug", "doing": "did", "drawing": "drew", "feeling": "felt", "finding": "found",
    "getting": "got", "giving": "gave", "going": "went", "having": "had", "hitting": "hit", "holding": "held",
    "keeping": "kept", "knowing": "knew", "laying": "laid", "leading": "led", "leaving": "left", "letting": "let",
    "losing": "lost", "making": "made", "meaning": "meant", "meeting": "met", "paying": "paid", "putting": "put",
    "reading": "read", "running": "ran", "saying": "said", "seeing": "saw", "seeking": "sought", "selling": "sold",
    "sending": "sent", "setting": "set", "shooting": "shot", "showing": "showed", "sitting": "sat",
    "speaking": "spoke", "spending": "spent", "splitting": "split", "standing": "stood", "sticking": "stuck",
    "taking": "took", "teaching": "taught", "telling": "told", "thinking": "thought", "understanding": "understood",
    "winning": "won", "writing": "wrote",
}
NOT_VERBS = {"anything", "billing", "ceiling", "evening", "everything", "morning", "nothing", "pricing", "something",
             "spring", "string", "thing", "things"}



def compaction_note(data: dict[str, Any]) -> str:
    if data.get("error"):
        return "Context compaction skipped: " + str(data["error"])
    head = "Context nearly full, compacted as a fallback" if data.get("fallback") else "Context compacted"
    return (f"{head}: {int(data.get('tokens_before') or 0):,} → "
            f"~{int(data.get('estimated_tokens_after') or 0):,} tokens; original transcript archived")


def past_tense(title: str) -> str:
    """"Clarifying the task" -> "Clarified the task": a reasoning step's title once the step is over. Only a leading
    -ing word changes (and one joined to it by "and" or "or"); anything else is left as it is."""
    words = title.split(" ")

    def past(word: str) -> str | None:
        low = word.lower()
        if not low.endswith("ing") or len(low) < 5 or not low.isalpha() or low in NOT_VERBS:
            return None
        for prefix in ("", "re", "un", "over", "out", "mis", "under"):
            if low.startswith(prefix) and low[len(prefix):] in IRREGULAR:
                done = prefix + IRREGULAR[low[len(prefix):]]
                break
        else:
            stem = low[:-3]
            done = (stem[:-1] + "ied" if stem.endswith("y") and stem[-2:-1] not in "aeiou" else
                    stem + "d" if stem.endswith("e") else stem + "ed")
        return done.capitalize() if word[0].isupper() else done

    first = past(words[0]) if words else None
    if first is None:
        return title
    words[0] = first
    for i in range(1, len(words) - 1):
        if words[i] in ("and", "or") and (joined := past(words[i + 1])):
            words[i + 1] = joined
    return " ".join(words)


def size_text(n: int) -> str:
    """A file's size as people read it: "512 bytes", "12 KB", "3.4 MB" (an image under a kilobyte read "0 KB")."""
    return f"{n} bytes" if n < 1024 else f"{n // 1024} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


def kfmt(n: float) -> str:
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.1f}K" if n >= 1e3 else f"{int(n)}"


def edit_note(data: dict[str, Any]) -> str:
    """What a context edit did, in tokens: "48.2K → ≈9.6K tokens (-80%)"; in items when no request has reported
    usage yet."""
    t0, t1 = int(data.get("tokens_before") or 0), data.get("tokens_after_est")
    if t0 and t1 is not None:
        note = f"{kfmt(t0)} → ≈{kfmt(t1)} tokens ({100 * (t1 - t0) / t0:+.0f}%)"
    else:
        note = f"{data['before']} → {data['after']} items"
    images = int(data.get("images_after") or 0) - int(data.get("images_before") or 0)
    if images:
        note += f" · {images:+d} image{'s' if abs(images) != 1 else ''}"
    return note


def viewed_note(viewed: list[dict[str, Any]]) -> str:
    """The images a model put into its context to view them: "2 images · 1400×954, 1400×954"."""
    sizes = [f"{v['w']}×{v['h']}" if v.get("w") else f"{v.get('kb', 0)} KB" for v in viewed]
    shown = ", ".join(sizes[:3]) + (f", +{len(sizes) - 3}" if len(sizes) > 3 else "")
    return f"{len(viewed)} image{'s' if len(viewed) != 1 else ''} · {shown}"


def cost_text(agent: Agent, long: bool = True) -> str:
    m = agent.meta
    if not m.get("cost_known", True) or not m["input_tokens"]:
        return ""
    if m.get("auth") == "chatgpt":
        return f"≈${m['cost_usd']:.2f}" + (" at API prices" if long else "")
    return f"${m['cost_usd']:.2f}"


def status_text(agent: Agent) -> str:
    m, cfg = agent.meta, agent.cfg
    cached = f" ({100 * m['cached_tokens'] / m['input_tokens']:.0f}% cached)" if m["input_tokens"] else ""
    cost = f" · {cost_text(agent)}" if cost_text(agent) else ""
    window = cfg.get("context_window")
    used = (f"{kfmt(m['last_context_tokens'])}/{kfmt(window)} ({100 * m['last_context_tokens'] / window:.0f}%)"
            if window else kfmt(m["last_context_tokens"]))
    return (f"{cfg['model']} · {cfg.get('reasoning_effort')} · context {used} · "
            f"session in {kfmt(m['input_tokens'])}{cached} out {kfmt(m['output_tokens'])}{cost}")


def context_share(agent: Agent) -> float | None:
    """The share of the context window the last request used, or None before the first one."""
    window, used = agent.cfg.get("context_window"), agent.meta.get("last_context_tokens") or 0
    return min(1.0, used / window) if window and used else None


def footer_parts(agent: Agent) -> tuple[str, str]:
    """The footer around its context bar: model and effort before it, cost after."""
    m, cfg = agent.meta, agent.cfg
    after = []
    if cost_text(agent, long=False) and m.get("cost_usd", 0) >= 0.01:
        after.append(cost_text(agent, long=False))
    return f"{cfg.get('model')} · {cfg.get('reasoning_effort')}", " · ".join(after)


def key_text(env: str) -> str:
    """The key a session signs with, named as /status lists the credentials: "NAME saved" or "NAME in the
    environment" ("" for none)."""
    return f"{env} in the environment" if env and os.environ.get(env) else f"{env} saved" if \
        env and providers.api_key(env) else ""


PLAN_SERVICES = ("ChatGPT plan", "GitHub Copilot")      # subscriptions: paid by the month, not by the token


def service_text(cfg: dict[str, Any], kind: str = "") -> str:
    """The service a session's requests go to, in a few words for the sidebar: whose plan or key is being used.
    *kind* is the credential its last call was signed with, when it has made one."""
    provider = str(cfg.get("provider") or "openai-responses")
    base = str(cfg.get("api_base") or "").rstrip("/")
    try:
        own = str(getattr(providers.get(provider), "api_base", "") or "").rstrip("/")
    except Exception:  # noqa: BLE001  a provider this version does not know
        own = ""
    if provider == providers.COPILOT:
        return "GitHub Copilot"
    if base and own and base != own:
        # a server of the person's own is one service whichever API it is spoken to in: a gateway that serves GPT
        # and Claude is not three
        return urlparse_host(base)
    if provider == "anthropic":
        return "Anthropic API"
    if provider == "openai-chat":
        for spec in session.SERVICES.values():
            if spec["provider"] == provider and str(spec.get("api_base") or "").rstrip("/") == base:
                return f"{spec['label']} API"
        return urlparse_host(base) if base else "No service set"
    if kind == "chatgpt" or (not kind and plan_signs(cfg)):
        return "ChatGPT plan"
    return "OpenAI API"


NAME_A_KEY = "--api-key-env names one"     # ends what plan_text says of another address that is sent no key


def plan_text(agent: Agent) -> str:
    """How this session signs its requests: which credential, and the service when it is not the provider's own
    (a gateway). Its words match /status's list of credentials, so the two never seem to disagree."""
    provider = str(agent.cfg.get("provider") or "openai-responses")
    env = str(agent.cfg.get("api_key_env") or "")
    base = str(agent.cfg.get("api_base") or "").rstrip("/")
    own = str(getattr(providers.get(provider), "api_base", "") or "").rstrip("/")
    via = f" via {urlparse_host(base)}" if base and own and base != own else ""
    # The provider's own key is not sent to another address, so "set OPENAI_API_KEY" would not help there.
    unnamed = f"no API key{via}: {NAME_A_KEY}" if via and not env else ""
    if provider == "anthropic":
        key = key_text(env)
        return (f"Anthropic API{via} · {key}" if key else f"Anthropic API · {unnamed}" if unnamed
                else "Anthropic API · no key: ultimateharness login anthropic")
    if provider == providers.COPILOT:
        return "Using GitHub Copilot subscription (official SDK)"
    if provider == "openai-chat":
        return f"{agent.cfg.get('api_base') or 'set api_base'} · {key_text(env) or 'no API key'}"
    kind = agent.meta.get("auth") or ""
    if kind == "chatgpt" or (not kind and plan_signs(agent.cfg)):
        return f"Using ChatGPT plan · Manage usage: {auth.USAGE_URL}"
    if key_text(env):
        return f"Using {key_text(env)}{via}"
    if kind == "api_key":
        return f"Using an API key{via}"
    return unnamed[0].upper() + unnamed[1:] if unnamed else "Not signed in: /login, or set OPENAI_API_KEY"


def user_item_text(item: Any) -> str:
    """The text of a message the person sent (any provider's format); "" for other items."""
    if not isinstance(item, dict) or item.get("role") != "user":
        return ""
    content = item.get("content")
    if isinstance(content, str):
        return content
    return " ".join(str(b.get("text", "")) for b in content or [] if isinstance(b, dict))


def short_path(p: Path) -> str:
    home = str(Path.home())
    s = str(p)
    return "~" + s[len(home):] if s == home or s.startswith(home + os.sep) else s


# ---- Markdown in the terminal ------------------------------------------------------------------------------------- #
# headings bold (the first level also italic and underlined) without their #s; code blocks unindented and unboxed;
# "-" and "1." for list items; tables in full boxes; a rule is "---"

ESCAPES = re.compile(r"\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Z0-9]"
                     r"|[\x00-\x08\x0b-\x1f\x7f]")


def clean(text: Any) -> str:
    """Text from the model or a command with terminal control sequences removed: written raw, they act on the
    terminal (clear the screen, move the cursor, set the clipboard) instead of being read. Newlines and tabs stay."""
    return ESCAPES.sub("", str(text))



def bash_parts(result: str) -> tuple[str, bool, str]:
    """A bash result as (output, succeeded, status such as "2.0s" or "exit 1 · 2.0s")."""
    body, _, tail = result.rpartition("\n")
    if not tail.startswith("["):
        body, tail = result, ""
    ok = tail.startswith("[exit 0")
    parts = tail.strip("[]").split(", ") if tail else ["not run"]
    return body, ok, " · ".join(parts[1:] if ok else parts)


def said_item(provider: str, text: str) -> dict[str, Any] | None:
    """What the model had written of a reply when it was stopped, as an item of its transcript in *provider*'s
    format (None for one this does not know): the model reads on from there, as the person saw it."""
    if provider == providers.RESPONSES:
        return {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]}
    if provider == providers.CHAT:
        return {"role": "assistant", "content": text}
    if provider == providers.ANTHROPIC:
        return {"role": "assistant", "content": [{"type": "text", "text": text}]}
    return None



def label_text(entry: dict[str, Any]) -> str:
    """A checkpoint's label (the start of the message it was taken for), with … where it was cut: labels written
    before they were cut that way stopped at 80 characters, mid-word."""
    label = str(entry.get("label") or "")
    return label + "…" if len(label) >= 80 and not label.endswith("…") else label


def urlparse_host(api_base: Any) -> str:
    from urllib.parse import urlparse
    return urlparse(str(api_base or "")).netloc or "the server"


# A gateway's model list takes seconds to fetch, and a picker that waits for it feels broken: what was fetched is
# kept for the process (per service, not per key value) and shown at once, and fetched again behind it when old.
MODELS_FRESH_S = 600
WARM = True                                          # off in tests: a fetch nobody asked for would reach fake servers
_models_seen: dict[tuple[str, ...], tuple[float, list[str]]] = {}
_models_warming: set[tuple[str, ...]] = set()
_models_lock = threading.Lock()


def models_key(cfg: dict[str, Any]) -> tuple[str, ...]:
    gw = cfg.get("gateway")
    if gw:
        return ("gateway", str(gw.get("api_base") or ""), str(gw.get("api_key_env") or ""),
                json.dumps(gw, sort_keys=True))
    return (str(cfg.get("provider") or "openai-responses"), str(cfg.get("api_base") or ""),
            str(cfg.get("api_key_env") or ""), str(cfg.get("auth") or "auto"))


def models_scope(cfg: dict[str, Any]) -> str:
    """An opaque picker identity: connection edits invalidate lists without exposing connection details."""
    identity = (cfg.get("connection_id") or "current", models_key(cfg))
    return hashlib.sha256(json.dumps(identity).encode("utf-8")).hexdigest()


def list_models(cfg: dict[str, Any]) -> list[str]:
    """The models a session with this config can switch to, fetched now (and kept for models_now). Raises
    LookupError (with what to do) without a key."""
    got = _fetch_models(cfg)
    with _models_lock:
        _models_seen[models_key(cfg)] = (time.time(), list(got))
    return got


def effort_label(effort: Any, offered: list[str]) -> str:
    """How a level is called: "none" is thinking off, and a model that only turns thinking on or off has on/off."""
    if effort == "none":
        return "off"
    return "on" if offered == ["none", "high"] and effort == "high" else str(effort)


def efforts_text(offered: list[str]) -> str:
    names = [effort_label(e, offered) for e in offered]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"


def standard_prices(models: list[str]) -> dict[str, list[str]]:
    """Reference prices, not a connection's negotiated rate. Read the synced catalog once per picker."""
    try:
        catalog = session.models_cache().get("models")
    except OSError:
        catalog = None
    fields = ("input", "cached_input", "cache_write", "output")

    def amount(value: Any) -> str:
        if type(value) not in (float, int) or not 0 <= value < 1e300:
            return "—"
        return f"${value * 1e6:.6g}"

    result = {}
    for model in models:
        base = base_model(model)
        rate = PRICING.get(base)
        if not rate and isinstance(catalog, dict):
            for key in (model, base, base.lower()):
                entry = catalog.get(key)
                if isinstance(entry, dict) and isinstance(entry.get("pricing"), dict):
                    rate = entry["pricing"]
                    break
        if rate:
            result[model] = [amount(rate.get(key)) for key in fields]
    return result


def price_hint(prices: list[str] | None) -> str:
    if not prices:
        return ""
    inp, read, write, out = prices
    return f"in {inp}  read {read}  write {write}  out {out}"


def models_reply(cfg: dict[str, Any]) -> dict[str, Any]:
    """A model list for the browser (the connection's saved list when it has one), with the reasoning efforts each
    listed model takes at this service."""
    models = offered_models(cfg)
    # Read once for the list: parsed again for each of a gateway's hundred models, a synced catalog took seconds.
    synced = session.synced_efforts()
    return {"models": models, "current": cfg.get("model"), "models_scope": models_scope(cfg),
            "efforts": {name: session.model_efforts(cfg, name, synced=synced)
                        for name in models if isinstance(name, str)}}


def models_now(cfg: dict[str, Any]) -> list[str]:
    """The list at once when it was fetched before (fetched again in the background when old), else fetched now."""
    hit = _models_seen.get(models_key(cfg))
    if hit is None:
        return list_models(cfg)
    warm_models(cfg)
    return list(hit[1])


def offered_models(cfg: dict[str, Any]) -> list[str]:
    """The models a picker offers: the connection's saved list when it has one, else discovery now."""
    saved = connections.saved_models(cfg)
    return list(saved) if saved is not None else models_now(cfg)


def warm_models(cfg: dict[str, Any]) -> None:
    """Fetch the list in the background unless it is fresh or on its way, so a picker opens without waiting."""
    key = models_key(cfg)
    with _models_lock:
        hit = _models_seen.get(key)
        if not WARM or key in _models_warming or (hit and time.time() - hit[0] < MODELS_FRESH_S):
            return
        _models_warming.add(key)

    def fetch() -> None:
        try:
            list_models(cfg)
        except Exception:  # noqa: BLE001  (no key, no network: the picker says so when it is opened)
            pass
        finally:
            with _models_lock:
                _models_warming.discard(key)
    threading.Thread(target=fetch, name="freehand-models", daemon=True).start()


def _fetch_models(cfg: dict[str, Any]) -> list[str]:
    provider = str(cfg.get("provider") or "openai-responses")
    if provider == providers.COPILOT:
        from ultimateharness.runtime import copilot
        result = copilot.invoke("models")
        copilot.remember(result["status"])
        return [m["slug"] for m in result["models"]]
    gw = cfg.get("gateway")
    if gw:                                           # every model the gateway serves, whichever API it takes
        listed = auth.list_models(providers.request_key(str(gw.get("api_key_env") or "")), str(gw["api_base"]))
        session.remember_efforts(gw["api_base"], listed)
        return [m["slug"] for m in listed]
    if cfg.get("auth") == "google":                  # Vertex AI lists no models for its Chat or Claude routes
        raise connections.DiscoveryGuidance(auth.google_problem() or "Vertex AI does not list its models here; enter "
                                            "a model ID, like google/gemini-4-neon or claude-opus-5-5.")
    official = str(cfg.get("api_base") or "").rstrip("/") == providers.get(providers.RESPONSES).api_base
    if provider == "openai-responses" and official and plan_signs(cfg):
        # Not shortened: the server rotates the refresh token before it answers, so a refresh cut off at 5 s leaves a
        # retired token behind and the next refresh signs the person out.
        token = auth.Store().access_token()
        models = session.refresh_models(token, cfg["api_base"], timeout=5)
        return [m["slug"] for m in models if m.get("visibility", "list") == "list" and m.get("slug")]
    key = None if cfg.get("auth") == "none" else providers.request_key(str(cfg.get("api_key_env") or ""))
    if provider == "anthropic":
        if not key:
            raise connections.DiscoveryGuidance("No Anthropic API key: `ultimateharness login anthropic` saves one "
                                                f"(or set ${cfg.get('api_key_env')}).")
        return [m["slug"] for m in session.refresh_models(key, cfg["api_base"], provider, timeout=5)]
    can_list = key or provider == "openai-chat" or cfg.get("auth") == "none"
    if not can_list:
        return []
    listed = auth.list_models(key, cfg["api_base"])
    session.remember_efforts(cfg["api_base"], listed)      # the levels the service publishes for its own models
    return [m["slug"] for m in listed]


def discard(d: Path) -> None:
    """Remove a session that was never used, with its call trace."""
    import shutil

    from ultimateharness.runtime import calltrace
    shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(calltrace.trace_dir(d), ignore_errors=True)


def duration(seconds: float) -> str:
    s = int(seconds)
    return f"{s}s" if s < 60 else f"{s // 60}m {s % 60:02d}s" if s < 3600 else f"{s // 3600}h {s % 3600 // 60:02d}m"
