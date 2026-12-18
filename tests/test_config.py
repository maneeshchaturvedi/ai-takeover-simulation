from __future__ import annotations

import json

import pytest
from conftest import SCENARIOS, make_config

from takeover_sim.config import (
    ConfigError,
    SimConfig,
    apply_overrides,
    config_from_dict,
    iter_params,
    load_config,
    parse_value,
)


def test_defaults_are_valid_and_within_their_own_ranges():
    config_from_dict({})
    for info in iter_params():
        assert info.doc, f"{info.path} has no documentation"
        if isinstance(info.default, (int, float)) and not isinstance(info.default, bool):
            if info.lo is not None:
                assert info.default >= info.lo, info.path
            if info.hi is not None:
                assert info.default <= info.hi, info.path
        if info.choices is not None:
            assert info.default in info.choices, info.path


def test_unknown_key_is_rejected_with_a_suggestion():
    with pytest.raises(ConfigError, match="human_welfare"):
        config_from_dict({"ai": {"objective": {"human_wellfare": 1.0}}})


def test_unknown_section_is_rejected():
    with pytest.raises(ConfigError, match="unknown parameter 'wrold'"):
        config_from_dict({"wrold": {}})


@pytest.mark.parametrize(
    "raw",
    [
        {"world": {"ai_control": 1.5}},
        {"world": {"ai_control": -0.1}},
        {"run": {"days": 0}},
        {"world": {"ai_control": "high"}},
        {"world": {"ai_control": True}},
        {"run": {"days": 10.5}},
        {"ai": {"policy": "magic"}},
        {"world": {"ai_control": float("nan")}},
        {"run": {"start_date": "not-a-date"}},
        {"world": 3},
    ],
)
def test_bad_values_are_rejected(raw):
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_cross_field_checks():
    with pytest.raises(ConfigError, match="max_compute_share"):
        make_config("world.compute_share=0.7", "ai.traits.max_compute_share=0.6")
    with pytest.raises(ConfigError, match="at least one weight"):
        config_from_dict(
            {"corporations": {"objective": {"profit": 0, "stability": 0, "independence": 0}}}
        )


def test_policy_requirements():
    with pytest.raises(ConfigError, match="script is empty"):
        make_config("governments.policy='scripted'")
    with pytest.raises(ConfigError, match="not an action of governments"):
        make_config("governments.policy='scripted'", "governments.script=['wage_war']")
    with pytest.raises(ConfigError, match=r"llm\.model"):
        make_config("ai.policy='llm'")
    assert make_config("ai.policy='llm'", "llm.model='m'").ai.policy == "llm"


def test_override_values_parse_like_toml():
    assert parse_value("0.5") == 0.5
    assert parse_value("12") == 12
    assert parse_value("true") is True
    assert parse_value("'text'") == "text"
    assert parse_value("bare-word") == "bare-word"
    assert parse_value("['a', 'b']") == ["a", "b"]


def test_overrides_apply_and_do_not_mutate_the_input():
    raw = {"world": {"ai_control": 0.5}}
    out = apply_overrides(raw, ["world.ai_control=0.9", "ai.objective.control=2"])
    assert raw == {"world": {"ai_control": 0.5}}
    cfg = config_from_dict(out)
    assert cfg.world.ai_control == 0.9
    assert cfg.ai.objective.control == 2.0


@pytest.mark.parametrize("bad", ["world.ai_control", "=3", "world..x=1"])
def test_malformed_overrides_are_rejected(bad):
    with pytest.raises(ConfigError):
        apply_overrides({}, [bad])


def test_override_through_a_value_is_rejected():
    with pytest.raises(ConfigError, match="not a section"):
        apply_overrides({"run": {"days": 5}}, ["run.days.x=1"])


def test_extends_merges_child_over_parent(tmp_path):
    (tmp_path / "parent.toml").write_text(
        '[run]\nname = "parent"\ndays = 30\n[world]\nai_control = 0.4\n'
    )
    (tmp_path / "child.toml").write_text('extends = "parent.toml"\n[run]\nname = "child"\n')
    cfg = load_config(tmp_path / "child.toml", ["world.trust=0.9"])
    assert (cfg.run.name, cfg.run.days) == ("child", 30)
    assert cfg.world.ai_control == 0.4
    assert cfg.world.trust == 0.9


def test_circular_extends_is_an_error_not_a_hang(tmp_path):
    (tmp_path / "a.toml").write_text('extends = "b.toml"\n')
    (tmp_path / "b.toml").write_text('extends = "a.toml"\n')
    with pytest.raises(ConfigError, match="too deep"):
        load_config(tmp_path / "a.toml")


def test_missing_and_malformed_files(tmp_path):
    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path / "nope.toml")
    (tmp_path / "bad.toml").write_text("[run\n")
    with pytest.raises(ConfigError):
        load_config(tmp_path / "bad.toml")


def test_resolved_config_round_trips_through_json(tmp_path):
    cfg = make_config("governments.policy='scripted'", "governments.script=['hold','negotiate']")
    path = tmp_path / "config.resolved.json"
    path.write_text(json.dumps(cfg.to_dict()))
    again = load_config(path)
    assert isinstance(again, SimConfig)
    assert again == cfg


@pytest.mark.parametrize("path", sorted(SCENARIOS.glob("*.toml")), ids=lambda p: p.stem)
def test_every_shipped_scenario_loads(path):
    cfg = load_config(path)
    assert cfg.run.description, "shipped scenarios should describe themselves"
