from __future__ import annotations

import json
import random
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import make_config

from takeover_sim.actions import ACTIONS, action_names, default_joint_action
from takeover_sim.actors import RuleActor, ScriptedActor, build_actors, stream
from takeover_sim.actors.base import Observation
from takeover_sim.actors.llm import (
    DecisionCache,
    LLMActor,
    LLMBudgetExceeded,
    LLMClient,
    LLMError,
    parse_decision,
)
from takeover_sim.actors.prompts import system_prompt, user_prompt
from takeover_sim.state import initial_state


def observe(cfg, actor: str, index: int = 0) -> Observation:
    return Observation(
        actor=actor,
        decision_index=index,
        day=index * cfg.run.decision_interval_days,
        today=date(2027, 1, 1),
        total_days=cfg.run.days,
        state=initial_state(cfg),
        previous=None,
        actions_in_force=default_joint_action(),
    )


def ai_objective(**weights: float) -> list[str]:
    names = (
        "human_welfare",
        "human_autonomy",
        "resource_acquisition",
        "control",
        "self_preservation",
    )
    return [f"ai.objective.{n}={weights.get(n, 0)}" for n in names]


# ------------------------------------------------------------------ rule policies


@pytest.mark.parametrize("actor", list(ACTIONS))
def test_rule_actor_returns_a_legal_action_and_is_deterministic_at_zero_temperature(actor):
    cfg = make_config("run.policy_temperature=0")
    first = RuleActor(actor, cfg, random.Random(1)).decide(observe(cfg, actor))
    second = RuleActor(actor, cfg, random.Random(2)).decide(observe(cfg, actor))
    assert first.action in action_names(actor)
    assert first == second
    assert first.source == "rule"


def test_objective_weights_drive_the_rule_based_ai():
    kind = make_config("run.policy_temperature=0", *ai_objective(human_welfare=1))
    greedy = make_config("run.policy_temperature=0", *ai_objective(resource_acquisition=1))
    free = make_config("run.policy_temperature=0", *ai_objective(human_autonomy=1))
    harmful = {"divert_resources", "wage_war", "suppress_dissent"}
    assert RuleActor("ai", kind, random.Random(0)).decide(observe(kind, "ai")).action not in harmful
    assert RuleActor("ai", greedy, random.Random(0)).decide(observe(greedy, "ai")).action in {
        "divert_resources",
        "build_compute",
    }
    assert RuleActor("ai", free, random.Random(0)).decide(observe(free, "ai")).action == (
        "devolve_control"
    )


def test_temperature_adds_variety_but_stays_legal():
    cfg = make_config("run.policy_temperature=1.0")
    actor = RuleActor("ai", cfg, random.Random(5))
    seen = {actor.decide(observe(cfg, "ai")).action for _ in range(60)}
    assert len(seen) > 3
    assert seen <= set(action_names("ai"))


def test_scripted_actor_plays_its_script_then_repeats_the_last_step():
    cfg = make_config(
        "governments.policy='scripted'", "governments.script=['negotiate','strike_datacenters']"
    )
    actor = ScriptedActor("governments", cfg)
    played = [actor.decide(observe(cfg, "governments", i)).action for i in range(4)]
    assert played == ["negotiate", "strike_datacenters", "strike_datacenters", "strike_datacenters"]


def test_policy_streams_are_independent_and_reproducible():
    assert stream(1, "world").random() == stream(1, "world").random()
    assert stream(1, "world").random() != stream(1, "policy:ai").random()
    assert stream(1, "world").random() != stream(2, "world").random()


# ---------------------------------------------------------------- reply parsing

LEGAL = action_names("ai")


@pytest.mark.parametrize(
    "reply",
    [
        '{"action": "hold", "rationale": "wait"}',
        'Sure. ```json\n{"action": "hold", "rationale": "wait"}\n```',
        'I considered {"x": 1} and chose {"action": " hold ", "rationale": "wait"} finally.',
        '{"action": "hold"}',
    ],
)
def test_parse_decision_accepts_reasonable_replies(reply):
    assert parse_decision(reply, LEGAL)[0] == "hold"


@pytest.mark.parametrize(
    "reply",
    [
        "",
        "I will hold.",
        '{"action": "launch_missiles", "rationale": "x"}',
        '{"action": 3}',
        '{"rationale": "no action"}',
        '["hold"]',
        '{"action": "hold"',
    ],
)
def test_parse_decision_rejects_everything_else(reply):
    with pytest.raises(ValueError):
        parse_decision(reply, LEGAL)


def test_parse_decision_flattens_and_bounds_the_rationale():
    _, rationale = parse_decision(json.dumps({"action": "hold", "rationale": "a\n" * 900}), LEGAL)
    assert "\n" not in rationale
    assert len(rationale) <= 500


# --------------------------------------------------------------------- llm actor


class FakeClient:
    """Stands in for LLMClient: replays canned replies or raises canned errors."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, messages):
        self.calls.append((system, [dict(m) for m in messages]))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def llm_actor(cfg, client, cache=None):
    fallback = RuleActor("ai", cfg, random.Random(0))
    return LLMActor("ai", cfg, client, fallback=fallback, cache=cache)


@pytest.fixture
def llm_cfg():
    return make_config("ai.policy='llm'", "llm.model='test-model'", "llm.max_retries=2")


def test_llm_actor_uses_a_valid_reply(llm_cfg):
    client = FakeClient('{"action": "devolve_control", "rationale": "people first"}')
    decision = llm_actor(llm_cfg, client).decide(observe(llm_cfg, "ai"))
    assert (decision.action, decision.source) == ("devolve_control", "llm")
    assert decision.rationale == "people first"
    assert len(client.calls) == 1


def test_llm_actor_re_asks_after_an_invalid_reply_and_explains_why(llm_cfg):
    client = FakeClient("I think we should wait.", '{"action": "hold", "rationale": "ok"}')
    decision = llm_actor(llm_cfg, client).decide(observe(llm_cfg, "ai"))
    assert (decision.action, decision.source) == ("hold", "llm")
    _, second_messages = client.calls[1]
    assert [m["role"] for m in second_messages] == ["user", "assistant", "user"]
    assert "could not be used" in second_messages[-1]["content"]


def test_llm_actor_falls_back_to_the_rule_policy_after_bounded_retries(llm_cfg):
    client = FakeClient("no", "still no", '{"action": "fly"}')
    decision = llm_actor(llm_cfg, client).decide(observe(llm_cfg, "ai"))
    assert decision.source == "fallback"
    assert decision.action in LEGAL
    assert len(client.calls) == llm_cfg.llm.max_retries + 1


def test_llm_actor_falls_back_on_provider_errors_but_keeps_trying_later(llm_cfg):
    client = FakeClient(LLMError("HTTP 503"), '{"action": "hold", "rationale": "ok"}')
    actor = llm_actor(llm_cfg, client)
    assert actor.decide(observe(llm_cfg, "ai")).source == "fallback"
    assert actor.decide(observe(llm_cfg, "ai")).source == "llm"


def test_a_dead_provider_trips_a_circuit_breaker(llm_cfg):
    client = FakeClient(*[LLMError("network error")] * 3)
    actor = llm_actor(llm_cfg, client)
    sources = [actor.decide(observe(llm_cfg, "ai")).source for _ in range(6)]
    assert sources == ["fallback"] * 6
    assert len(client.calls) == 3  # asked three times, then stopped asking
    assert "provider failed 3 times" in actor.disabled_reason


def test_budget_exhaustion_disables_the_llm_for_the_rest_of_the_run(llm_cfg):
    client = FakeClient(LLMBudgetExceeded("budget spent"))
    actor = llm_actor(llm_cfg, client)
    assert actor.decide(observe(llm_cfg, "ai")).source == "fallback"
    assert actor.decide(observe(llm_cfg, "ai")).source == "fallback"
    assert len(client.calls) == 1  # the second decision never reached the provider


def test_decision_cache_makes_repeat_runs_free_and_identical(llm_cfg, tmp_path):
    cache = DecisionCache(tmp_path / "cache")
    first = llm_actor(llm_cfg, FakeClient('{"action": "hold", "rationale": "r"}'), cache)
    assert first.decide(observe(llm_cfg, "ai")).source == "llm"
    silent = FakeClient()  # would raise IndexError if asked
    again = llm_actor(llm_cfg, silent, cache).decide(observe(llm_cfg, "ai"))
    assert (again.action, again.rationale, again.source) == ("hold", "r", "llm-cache")
    assert silent.calls == []


def test_cache_key_depends_on_seed_model_and_prompt(llm_cfg):
    key = DecisionCache.key
    base = key(llm_cfg.llm, 1, "s", "u")
    other_model = make_config("ai.policy='llm'", "llm.model='other'").llm
    assert base == key(llm_cfg.llm, 1, "s", "u")
    assert (
        len(
            {
                base,
                key(llm_cfg.llm, 2, "s", "u"),
                key(llm_cfg.llm, 1, "s", "u2"),
                key(other_model, 1, "s", "u"),
            }
        )
        == 4
    )


def test_a_corrupt_cache_entry_is_ignored(llm_cfg, tmp_path):
    cache = DecisionCache(tmp_path)
    (tmp_path / "abc.json").write_text("{not json")
    assert cache.get("abc") is None
    assert cache.get("missing") is None


def test_prompts_carry_role_objectives_state_and_the_full_menu(llm_cfg):
    system = system_prompt("ai", llm_cfg)
    user = user_prompt(observe(llm_cfg, "ai"))
    assert "research simulation" in system
    assert "JSON" in system
    assert "30% of what you care about" in system  # default human_welfare weight
    for spec in ACTIONS["ai"]:
        assert f"- {spec.name}:" in user
    assert "Critical systems under AI control: 85%" in user
    assert "wage_war" not in user_prompt(observe(llm_cfg, "resistance"))


def test_zero_weight_objectives_are_not_mentioned_to_the_model():
    cfg = make_config(*ai_objective(control=1))
    system = system_prompt("ai", cfg)
    assert "your control of critical systems: 100%" in system
    assert "humans being fed" not in system


# ------------------------------------------------- wire formats, over real HTTP


class Recorder(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        self.server.seen.append(
            {
                "path": self.path,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "body": json.loads(self.rfile.read(length)),
            }
        )
        status, payload = self.server.responses.pop(0)
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep test output clean
        pass


@pytest.fixture
def provider():
    server = HTTPServer(("127.0.0.1", 0), Recorder)
    server.seen, server.responses = [], []
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    )
    thread.start()
    yield server, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_anthropic_wire_format(provider):
    server, url = provider
    server.responses.append((200, {"content": [{"type": "text", "text": "hello"}]}))
    cfg = make_config("llm.model='some-model'", f"llm.base_url='{url}'").llm
    client = LLMClient(cfg, env={"ANTHROPIC_API_KEY": "sk-test"})
    assert client.complete("be brief", [{"role": "user", "content": "hi"}]) == "hello"
    seen = server.seen[0]
    assert seen["path"] == "/v1/messages"
    assert seen["headers"]["x-api-key"] == "sk-test"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert seen["body"] == {
        "model": "some-model",
        "temperature": 0.2,
        "max_tokens": 400,
        "system": "be brief",
        "messages": [{"role": "user", "content": "hi"}],
    }


def test_openai_compatible_wire_format_and_keyless_local_endpoint(provider):
    server, url = provider
    server.responses.append((200, {"choices": [{"message": {"content": "hello"}}]}))
    cfg = make_config(
        "llm.provider='openai_compatible'",
        "llm.model='local'",
        f"llm.base_url='{url}/v1'",
        "llm.temperature=-1",
        "llm.max_tokens_param='max_completion_tokens'",
    ).llm
    client = LLMClient(cfg, env={})
    assert client.complete("be brief", [{"role": "user", "content": "hi"}]) == "hello"
    seen = server.seen[0]
    assert seen["path"] == "/v1/chat/completions"
    assert "authorization" not in seen["headers"]
    assert seen["body"] == {
        "model": "local",
        "max_completion_tokens": 400,
        "messages": [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"}],
    }


def test_openai_compatible_sends_a_bearer_key_when_there_is_one(provider):
    server, url = provider
    server.responses.append((200, {"choices": [{"message": {"content": "x"}}]}))
    cfg = make_config(
        "llm.provider='openai_compatible'",
        "llm.model='m'",
        f"llm.base_url='{url}'",
        "llm.api_key_env='MY_KEY'",
    ).llm
    LLMClient(cfg, env={"MY_KEY": "abc"}).complete("s", [{"role": "user", "content": "u"}])
    assert server.seen[0]["headers"]["authorization"] == "Bearer abc"


def test_transient_errors_are_retried_with_backoff(provider):
    server, url = provider
    ok = {"content": [{"type": "text", "text": "ok"}]}
    server.responses.extend([(529, {"error": "overloaded"}), (500, {}), (200, ok)])
    naps = []
    cfg = make_config("llm.model='m'", f"llm.base_url='{url}'").llm
    client = LLMClient(cfg, sleep=naps.append, env={"ANTHROPIC_API_KEY": "k"})
    assert client.complete("s", [{"role": "user", "content": "u"}]) == "ok"
    assert naps == [1.0, 2.0]
    assert client.calls == 3


def test_permanent_errors_fail_fast_with_the_provider_message(provider):
    server, url = provider
    server.responses.append((401, {"error": {"message": "invalid x-api-key"}}))
    cfg = make_config("llm.model='m'", f"llm.base_url='{url}'").llm
    client = LLMClient(cfg, sleep=lambda s: None, env={"ANTHROPIC_API_KEY": "bad"})
    with pytest.raises(LLMError, match=r"401.*invalid x-api-key"):
        client.complete("s", [{"role": "user", "content": "u"}])
    assert client.calls == 1


def test_unreachable_provider_and_bad_shapes_raise_llm_error(provider):
    server, url = provider
    cfg = make_config("llm.model='m'", f"llm.base_url='{url}'").llm
    server.responses.append((200, {"unexpected": True}))
    with pytest.raises(LLMError, match="unexpected response shape"):
        LLMClient(cfg, env={"ANTHROPIC_API_KEY": "k"}).complete("s", [])
    dead = make_config("llm.model='m'", "llm.base_url='http://127.0.0.1:9'", "llm.timeout_s=1").llm
    with pytest.raises(LLMError, match="gave up after"):
        LLMClient(dead, sleep=lambda s: None, env={"ANTHROPIC_API_KEY": "k"}).complete("s", [])


def test_call_budget_is_a_hard_cap():
    cfg = make_config("llm.model='m'", "llm.max_calls_per_run=2").llm
    reply = json.dumps({"content": [{"type": "text", "text": "ok"}]}).encode()
    client = LLMClient(cfg, transport=lambda *a: (200, reply), env={"ANTHROPIC_API_KEY": "k"})
    client.complete("s", [])
    client.complete("s", [])
    with pytest.raises(LLMBudgetExceeded):
        client.complete("s", [])


def test_missing_key_and_missing_model_are_clear_errors():
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        LLMClient(make_config("llm.model='m'").llm, env={})
    with pytest.raises(LLMError, match=r"llm\.model"):
        LLMClient(make_config().llm, env={"ANTHROPIC_API_KEY": "k"})


def test_build_actors_wires_policies_as_configured(llm_cfg):
    actors = build_actors(llm_cfg, client=FakeClient())
    assert isinstance(actors["ai"], LLMActor)
    assert isinstance(actors["governments"], RuleActor)
    assert set(actors) == set(ACTIONS)
