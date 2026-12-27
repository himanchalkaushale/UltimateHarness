"""Per-model prices with cache writes and the long-context tier; how reasoning summaries and costs are shown."""
from __future__ import annotations


import pytest

from fakes import load_runtime
from ultimateharness import display as ui


def charge(tmp_path, model, usage, pricing=None):
    mod = load_runtime(tmp_path / "s")
    agent = mod.Agent(tmp_path / "s")
    agent.cfg.update(model=model, pricing_per_token=pricing)
    agent.account({"usage": usage})
    return agent.meta


def usage(inp, cached=0, written=0, out=0):
    return {"input_tokens": inp, "output_tokens": out,
            "input_tokens_details": {"cached_tokens": cached, "cache_write_tokens": written}}


def test_gpt_6_1_sol_bills_reads_writes_and_plain_input_separately(tmp_path):
    m = charge(tmp_path, "gpt-6.1-sol", usage(100_000, cached=80_000, written=15_000, out=2_000))
    expected = 5_000 * 2e-6 + 80_000 * 0.1e-6 + 15_000 * 2.5e-6 + 2_000 * 10e-6
    assert m["cost_usd"] == pytest.approx(expected) and m["cost_known"] is True
    assert m["cache_write_tokens"] == 15_000


def test_requests_above_272k_input_use_the_long_context_rates(tmp_path):
    m = charge(tmp_path, "gpt-6-astra", usage(300_000, cached=200_000, out=1_000))
    assert m["cost_usd"] == pytest.approx(100_000 * 20e-6 + 200_000 * 2e-6 + 1_000 * 75e-6)


def test_a_flat_price_without_cache_write_bills_writes_as_plain_input(tmp_path):
    """An explicit flat rate without a cache write price bills writes as ordinary input."""
    flat = {"input": 1e-5, "cached_input": 1e-6, "output": 5e-5}
    m = charge(tmp_path, "gpt-6-astra", usage(10_000, cached=6_000, written=3_000, out=100), pricing=flat)
    assert m["cost_usd"] == pytest.approx(4_000 * 1e-5 + 6_000 * 1e-6 + 100 * 5e-5)


def summary_events(text):
    yield "response.reasoning_summary_part.added", {}
    for i in range(0, len(text), 7):
        yield "response.reasoning_summary_text.delta", {"delta": text[i:i + 7]}
    yield "response.reasoning_summary_part.done", {}
    yield "response.output_item.done", {"item": {"type": "reasoning"}}


def test_plan_sign_in_cost_is_labelled_as_api_equivalent(tmp_path):
    mod = load_runtime(tmp_path / "s")
    agent = mod.Agent(tmp_path / "s")
    agent.meta.update(input_tokens=1000, cost_usd=0.42, auth="chatgpt")
    assert "≈$0.42 at API prices" in ui.status_text(agent)
    agent.meta["auth"] = "api_key"
    assert "· $0.42" in ui.status_text(agent) and "API prices" not in ui.status_text(agent)
