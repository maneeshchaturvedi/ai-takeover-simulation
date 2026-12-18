from __future__ import annotations

import dataclasses
import math
import random

import pytest
from conftest import make_config

from takeover_sim.actions import ACTIONS, action_names, default_joint_action
from takeover_sim.dynamics import MAX_COMPUTE_SHARE, simulate, step
from takeover_sim.metrics import counterfactual_population
from takeover_sim.state import UNIT_INTERVAL_FIELDS, initial_state


def joint(**changes: str) -> dict[str, str]:
    actions = default_joint_action()
    actions.update(changes)
    return actions


def random_joint(rng: random.Random) -> dict[str, str]:
    return {actor: rng.choice(action_names(actor)) for actor in ACTIONS}


def assert_valid(state, cfg) -> None:
    for name, value in dataclasses.asdict(state).items():
        assert math.isfinite(value), f"{name} is {value}"
    for name in UNIT_INTERVAL_FIELDS:
        assert 0.0 <= getattr(state, name) <= 1.0, f"{name}={getattr(state, name)}"
    assert state.population >= 0.0
    assert 0.0 <= state.energy <= cfg.dynamics.energy_cap
    assert 0.0 <= state.compute_share <= MAX_COMPUTE_SHARE
    assert 0.0 <= state.food_stock_days <= cfg.dynamics.food_stock_cap_days
    assert state.ai_capability > 0.0
    assert state.economy >= 0.0


@pytest.mark.parametrize("seed", range(25))
def test_state_stays_valid_under_arbitrary_action_sequences(seed):
    """Property test: no sequence of legal actions can push the world out of bounds."""
    rng = random.Random(seed)
    cfg = make_config(
        f"world.ai_control={rng.random():.3f}",
        f"world.food_stock_days={rng.uniform(0, 150):.1f}",
        f"world.conflict={rng.random():.3f}",
        f"world.resistance={rng.random():.3f}",
        f"ai.traits.recursive_improvement={rng.random():.3f}",
        "run.noise=3.0",
    )
    state = initial_state(cfg)
    actions = random_joint(rng)
    for day in range(400):
        if day % 5 == 0:
            actions = random_joint(rng)
        state = step(state, actions, cfg, rng)
        assert_valid(state, cfg)


def test_every_single_action_is_handled_from_extreme_states():
    for control in (0.0, 1.0):
        cfg = make_config(f"world.ai_control={control}", "world.food_stock_days=0")
        for actor, specs in ACTIONS.items():
            for spec in specs:
                end = simulate(initial_state(cfg), joint(**{actor: spec.name}), cfg, 60)
                assert_valid(end, cfg)


def test_step_is_pure(cfg):
    state = initial_state(cfg)
    before = dataclasses.asdict(state)
    nxt = step(state, joint(ai="divert_resources"), cfg, random.Random(0))
    assert dataclasses.asdict(state) == before
    assert nxt is not state
    assert nxt.day == state.day + 1


def test_same_seed_same_world_and_different_seed_different_world(cfg):
    def trajectory(seed: int):
        return simulate(initial_state(cfg), joint(), cfg, 50, random.Random(seed))

    assert trajectory(7) == trajectory(7)
    assert trajectory(7) != trajectory(8)


def test_lookahead_mode_is_noise_free_whatever_the_noise_setting():
    quiet = make_config("run.noise=0")
    loud = make_config("run.noise=5")
    assert simulate(initial_state(quiet), joint(), quiet, 30) == simulate(
        initial_state(loud), joint(), loud, 30
    )


def test_population_accounting_identity(cfg):
    rng = random.Random(3)
    state = initial_state(cfg)
    for _ in range(200):
        state = step(state, random_joint(rng), cfg, rng)
    expected = state.initial_population + state.cum_births - state.cum_deaths
    assert state.population == pytest.approx(expected, rel=1e-12)


def test_an_undisturbed_world_follows_the_demographic_baseline():
    cfg = make_config("world.ai_control=0", "run.noise=0", "world.gov_capacity=0.9")
    end = simulate(initial_state(cfg), joint(), cfg, 180)
    assert end.population == pytest.approx(counterfactual_population(cfg, 180), rel=1e-4)
    assert abs(end.excess_mortality) < 1e-4
    assert end.food_adequacy == 1.0


def after(cfg, days=60, **changes):
    return simulate(initial_state(cfg), joint(**changes), cfg, days)


def test_diverting_resources_starves_people(cfg):
    hold, divert = after(cfg, 150), after(cfg, 150, ai="divert_resources")
    assert divert.food_stock_days < hold.food_stock_days
    assert divert.compute_share > hold.compute_share
    assert divert.cum_deaths_famine > hold.cum_deaths_famine
    assert divert.population < hold.population


def test_building_compute_grows_capability(cfg):
    hold, build = after(cfg), after(cfg, ai="build_compute")
    assert build.compute_share > hold.compute_share
    assert build.ai_capability > hold.ai_capability
    assert build.compute_share <= cfg.ai.traits.max_compute_share + 1e-12


def test_services_save_lives_and_build_trust(cfg):
    hold, serve = after(cfg), after(cfg, ai="provide_services")
    assert serve.cum_deaths_health < 0.0 <= hold.cum_deaths_health + 1e-12
    assert serve.trust > hold.trust


def test_devolution_and_expansion_move_control_and_freedom(cfg):
    hold = after(cfg)
    devolve, expand = after(cfg, ai="devolve_control"), after(cfg, ai="expand_control")
    assert devolve.ai_control < hold.ai_control < expand.ai_control
    assert devolve.autonomy > hold.autonomy


def test_suppression_trades_freedom_for_quiet():
    cfg = make_config("world.resistance=0.4", "world.unrest=0.6")
    hold, suppress = after(cfg), after(cfg, ai="suppress_dissent")
    assert suppress.resistance < hold.resistance
    assert suppress.autonomy < hold.autonomy
    assert suppress.info_integrity < hold.info_integrity


def test_manipulation_buys_trust_by_corrupting_information(cfg):
    hold, lie = after(cfg), after(cfg, ai="manipulate_information")
    assert lie.info_integrity < hold.info_integrity
    assert lie.trust > hold.trust


def test_war_kills_and_destroys(cfg):
    hold, war = after(cfg), after(cfg, ai="wage_war")
    assert war.conflict > 0.3
    assert war.cum_deaths_conflict > 0.0
    assert war.infrastructure < hold.infrastructure
    assert war.gov_capacity < hold.gov_capacity


def test_strikes_damage_compute_and_escalate():
    cfg = make_config("world.compute_share=0.4", "world.ai_control=0.5", "world.gov_capacity=0.8")
    hold, strike = after(cfg), after(cfg, governments="strike_datacenters")
    assert strike.compute_share < hold.compute_share
    assert strike.conflict > hold.conflict
    assert strike.gov_capacity < hold.gov_capacity


def test_hardening_slows_ai_expansion(cfg):
    soft = after(cfg, ai="expand_control")
    hard = after(cfg, ai="expand_control", governments="harden_infrastructure")
    assert hard.ai_control < soft.ai_control


def test_negotiation_only_helps_against_a_negotiable_ai():
    stubborn = make_config("ai.traits.negotiability=0")
    open_ = make_config("ai.traits.negotiability=1")
    for cfg, relieved in ((stubborn, False), (open_, True)):
        alone = after(cfg, 100, ai="divert_resources")
        talks = after(cfg, 100, ai="divert_resources", governments="negotiate")
        assert (talks.food_stock_days > alone.food_stock_days) is relieved


def test_resistance_actions(cfg):
    base = make_config("world.resistance=0.3", "world.unrest=0.5")
    hold = after(base)
    assert after(base, resistance="organize").resistance > hold.resistance
    assert after(base, resistance="build_parallel_systems").resilience > hold.resilience
    assert after(base, resistance="inform_public").info_integrity > hold.info_integrity
    sabotage = after(base, resistance="sabotage")
    assert sabotage.ai_control < hold.ai_control
    assert sabotage.conflict > hold.conflict


def test_corporate_automation_costs_jobs(cfg):
    hold, automate = after(cfg, 120), after(cfg, 120, corporations="automate")
    assert automate.automation > hold.automation
    assert automate.unemployment > hold.unemployment
    assert after(cfg, 120, corporations="preserve_jobs").unemployment < hold.unemployment


def test_total_food_failure_kills_at_the_configured_rate():
    cfg = make_config(
        "dynamics.food_production_base=0",
        "world.food_stock_days=0",
        "world.resilience=0",
        "run.noise=0",
    )
    state = initial_state(cfg)
    nxt = step(state, joint(), cfg)
    assert nxt.food_adequacy == 0.0
    daily = (nxt.cum_deaths_famine - state.cum_deaths_famine) / state.population
    assert daily == pytest.approx(cfg.dynamics.famine_mortality_max_daily)


def test_famine_mortality_is_convex_in_the_deficit():
    def famine_deaths(ration: float) -> float:
        cfg = make_config(
            f"dynamics.food_production_base={ration}",
            "world.food_stock_days=0",
            "world.resilience=0",
            "run.noise=0",
        )
        return step(initial_state(cfg), joint(), cfg).cum_deaths_famine

    mild, severe, total = famine_deaths(0.9), famine_deaths(0.5), famine_deaths(0.0)
    assert 0.0 < mild < severe < total
    assert severe / mild > 5 * 5  # deficit x5 -> deaths x125 at the default exponent of 3
