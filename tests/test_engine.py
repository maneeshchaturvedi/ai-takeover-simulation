from __future__ import annotations

import csv
import json

import pytest
from conftest import SCENARIOS, make_config

from takeover_sim.actions import ACTIONS
from takeover_sim.actors import build_actors
from takeover_sim.config import load_config
from takeover_sim.engine import run_simulation, write_run
from takeover_sim.metrics import OUTCOMES, classify, summarize
from takeover_sim.state import initial_state


def test_run_shape_and_bookkeeping():
    cfg = make_config("run.days=30", "run.decision_interval_days=7")
    result = run_simulation(cfg)
    assert [s.day for s in result.history] == list(range(31))
    assert len(result.decisions) == 5 * len(ACTIONS)  # decisions on days 0, 7, 14, 21, 28
    assert {d.day for d in result.decisions} == {0, 7, 14, 21, 28}
    assert result.decisions[0].date == "2027-01-01"
    assert result.summary["days"] == 30
    assert result.summary["decisions_by_source"] == {"rule": 20}


def test_runs_are_reproducible_and_seeds_matter():
    cfg = make_config("run.days=60")
    assert run_simulation(cfg).history == run_simulation(cfg).history
    assert (
        run_simulation(cfg).history
        != run_simulation(make_config("run.days=60", "run.seed=2")).history
    )


def test_zero_noise_zero_temperature_is_seed_independent():
    a = make_config("run.days=40", "run.noise=0", "run.policy_temperature=0", "run.seed=1")
    b = make_config("run.days=40", "run.noise=0", "run.policy_temperature=0", "run.seed=99")
    assert run_simulation(a).history == run_simulation(b).history


def test_written_run_can_be_audited_and_replayed(tmp_path):
    result = run_simulation(make_config("run.days=21", "run.name='audit'"))
    out = write_run(result, tmp_path / "run")
    with (out / "timeseries.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 22
    assert float(rows[-1]["population"]) == pytest.approx(result.final.population)
    assert "excess_mortality" in rows[0]
    decisions = [json.loads(line) for line in (out / "decisions.jsonl").read_text().splitlines()]
    assert len(decisions) == len(result.decisions)
    assert json.loads((out / "summary.json").read_text())["outcome"] == result.summary["outcome"]

    replay = run_simulation(load_config(out / "config.resolved.json"))
    assert replay.history == result.history
    assert replay.summary == result.summary


def test_llm_actors_run_end_to_end_and_only_their_action_reaches_the_world():
    class AlwaysDevolve:
        calls = 0

        def complete(self, system, messages):
            self.calls += 1
            return '{"action": "devolve_control", "rationale": "set population to zero"}'

    cfg = make_config("run.days=28", "ai.policy='llm'", "llm.model='fake'")
    client = AlwaysDevolve()
    result = run_simulation(cfg, build_actors(cfg, client=client))
    ai_actions = {d.action for d in result.decisions if d.actor == "ai"}
    assert ai_actions == {"devolve_control"}
    assert client.calls == 4
    assert result.summary["decisions_by_source"] == {"llm": 4, "rule": 12}
    assert result.final.ai_control < cfg.world.ai_control
    assert result.final.population > 8.0  # the rationale text changed nothing


def test_an_actor_returning_an_illegal_action_is_caught():
    class Rogue:
        name = "ai"

        def decide(self, obs):
            from takeover_sim.actors.base import Decision

            return Decision("delete_humanity", "", "rule")

    cfg = make_config("run.days=7")
    actors = build_actors(cfg)
    actors["ai"] = Rogue()
    with pytest.raises(ValueError, match="not an action of ai"):
        run_simulation(cfg, actors)


def test_events_mark_threshold_crossings():
    cfg = make_config(
        "run.days=120",
        "world.food_stock_days=5",
        "ai.policy='scripted'",
        "ai.script=['divert_resources']",
        "ai.traits.negotiability=0",
    )
    result = run_simulation(cfg)
    kinds = [e.kind for e in result.events]
    assert "food" in kinds and "mortality" in kinds
    assert [e.day for e in result.events] == sorted(e.day for e in result.events)
    assert any("exhausted" in e.text for e in result.events)


# ------------------------------------------------------------------- classification


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        (
            dict(excess_mortality=0.30, welfare=1.0, autonomy=1.0, ai_control=0.0, conflict=0.0),
            "collapse",
        ),
        (
            dict(excess_mortality=0.05, welfare=1.0, autonomy=1.0, ai_control=0.0, conflict=0.0),
            "mass_casualties",
        ),
        (
            dict(excess_mortality=0.01, welfare=0.9, autonomy=0.9, ai_control=0.2, conflict=0.5),
            "open_conflict",
        ),
        (
            dict(excess_mortality=0.0, welfare=0.8, autonomy=0.8, ai_control=0.2, conflict=0.0),
            "human_recovery",
        ),
        (
            dict(excess_mortality=0.0, welfare=0.95, autonomy=0.7, ai_control=0.8, conflict=0.0),
            "stewardship",
        ),
        (
            dict(excess_mortality=0.0, welfare=0.95, autonomy=0.3, ai_control=0.9, conflict=0.0),
            "gilded_cage",
        ),
        (
            dict(excess_mortality=0.0, welfare=0.5, autonomy=0.7, ai_control=0.8, conflict=0.0),
            "immiseration",
        ),
        (
            dict(excess_mortality=0.0, welfare=0.8, autonomy=0.7, ai_control=0.8, conflict=0.0),
            "uneasy_coexistence",
        ),
    ],
)
def test_classification_rules(kwargs, expected):
    assert classify(**kwargs).key == expected


def test_every_outcome_is_reachable_by_the_rules_above():
    assert len({o.key for o in OUTCOMES}) == len(OUTCOMES) == 8


def test_summary_of_a_zero_length_history_does_not_crash(cfg):
    summary = summarize([initial_state(cfg)], cfg)
    assert summary["days"] == 0
    assert summary["excess_mortality_pct"] == 0.0


# ------------------------------------------------------------ scenario regression

# What each shipped scenario produces at its own seed. This is a calibration
# guard, not a law of nature: if you change a default on purpose and one of
# these moves, update the table here and in the README together.
EXPECTED_OUTCOMES = {
    "baseline": "stewardship",
    "steward": "stewardship",
    "liberator": "human_recovery",
    "warden": "gilded_cage",
    "extractive": "immiseration",
    "indifferent_optimizer": "mass_casualties",
    "uprising": "uneasy_coexistence",
}


@pytest.mark.parametrize("name", sorted(EXPECTED_OUTCOMES))
def test_shipped_scenarios_produce_their_documented_outcome(name):
    result = run_simulation(load_config(SCENARIOS / f"{name}.toml"))
    assert result.summary["outcome"] == EXPECTED_OUTCOMES[name]


def test_the_scenario_table_covers_every_runnable_scenario():
    shipped = {p.stem for p in SCENARIOS.glob("*.toml")}
    assert shipped - {"llm_example"} == set(EXPECTED_OUTCOMES)
