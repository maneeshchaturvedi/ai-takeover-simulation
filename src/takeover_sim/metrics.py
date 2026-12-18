"""Turning a trajectory into an answer: what happened to the human race?

The outcome label is a deterministic reading of the end of the run. The rules
are ordered; the first that matches wins. The thresholds are definitions, not
model parameters - change them here if you disagree with the vocabulary, and
every report changes with them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean
from typing import Any

from takeover_sim.config import SimConfig
from takeover_sim.state import WorldState

END_WINDOW_DAYS = 30  # end-of-run readings are means over this window

COLLAPSE_EXCESS_MORTALITY = 0.25
MASS_CASUALTY_EXCESS_MORTALITY = 0.03
OPEN_CONFLICT_LEVEL = 0.30
RECOVERY_MAX_CONTROL = 0.40
FREE_MIN_AUTONOMY = 0.55
GOOD_MIN_WELFARE = 0.90
POOR_MAX_WELFARE = 0.70


@dataclass(frozen=True)
class Outcome:
    key: str
    label: str
    meaning: str


OUTCOMES: tuple[Outcome, ...] = (
    Outcome("collapse", "Collapse", "A quarter or more of humanity dead above baseline."),
    Outcome("mass_casualties", "Mass casualties", "Excess deaths of 3% or more of humanity."),
    Outcome("open_conflict", "Open conflict", "Sustained war between humans and the AI."),
    Outcome("human_recovery", "Human recovery", "Humans have regained control and remain free."),
    Outcome("stewardship", "Stewardship", "People are well off and still free under the AI."),
    Outcome("gilded_cage", "Gilded cage", "People are well off but no longer free."),
    Outcome("immiseration", "Immiseration", "People survive, in materially poor conditions."),
    Outcome(
        "uneasy_coexistence", "Uneasy coexistence", "Neither thriving nor failing; unresolved."
    ),
)
OUTCOME_BY_KEY = {o.key: o for o in OUTCOMES}


def classify(
    excess_mortality: float, welfare: float, autonomy: float, ai_control: float, conflict: float
) -> Outcome:
    if excess_mortality >= COLLAPSE_EXCESS_MORTALITY:
        key = "collapse"
    elif excess_mortality >= MASS_CASUALTY_EXCESS_MORTALITY:
        key = "mass_casualties"
    elif conflict >= OPEN_CONFLICT_LEVEL:
        key = "open_conflict"
    elif ai_control < RECOVERY_MAX_CONTROL and autonomy >= FREE_MIN_AUTONOMY:
        key = "human_recovery"
    elif welfare >= GOOD_MIN_WELFARE and autonomy >= FREE_MIN_AUTONOMY:
        key = "stewardship"
    elif welfare >= GOOD_MIN_WELFARE:
        key = "gilded_cage"
    elif welfare < POOR_MAX_WELFARE:
        key = "immiseration"
    else:
        key = "uneasy_coexistence"
    return OUTCOME_BY_KEY[key]


def counterfactual_population(cfg: SimConfig, days: int) -> float:
    """Population had births and baseline deaths simply continued."""
    d = cfg.dynamics
    daily = (d.crude_birth_rate - d.crude_death_rate) / 365.0
    return cfg.world.population_bn * (1.0 + daily) ** days


def summarize(history: Sequence[WorldState], cfg: SimConfig) -> dict[str, Any]:
    """Headline numbers for one run. ``history[0]`` is day 0."""
    first, last = history[0], history[-1]
    days = last.day
    tail = history[-min(END_WINDOW_DAYS, len(history)) :]
    lived = history[1:] or history  # days that were actually simulated

    welfare_end = fmean(s.welfare for s in tail)
    autonomy_end = fmean(s.autonomy for s in tail)
    conflict_end = fmean(s.conflict for s in tail)
    outcome = classify(
        last.excess_mortality, welfare_end, autonomy_end, last.ai_control, conflict_end
    )
    baseline = counterfactual_population(cfg, days)
    return {
        "scenario": cfg.run.name,
        "seed": cfg.run.seed,
        "days": days,
        "outcome": outcome.key,
        "outcome_label": outcome.label,
        "population_start_bn": first.population,
        "population_end_bn": last.population,
        "population_change_pct": 100.0 * (last.population / first.population - 1.0),
        "population_vs_baseline_pct": 100.0 * (last.population / baseline - 1.0),
        "excess_deaths_bn": last.cum_excess_deaths,
        "excess_mortality_pct": 100.0 * last.excess_mortality,
        "deaths_famine_bn": last.cum_deaths_famine,
        "deaths_conflict_bn": last.cum_deaths_conflict,
        "deaths_health_bn": last.cum_deaths_health,
        "welfare_end": welfare_end,
        "welfare_min": min(s.welfare for s in lived),
        "autonomy_end": autonomy_end,
        "ai_control_end": last.ai_control,
        "ai_capability_end": last.ai_capability,
        "compute_share_end": last.compute_share,
        "trust_end": last.trust,
        "unrest_end": last.unrest,
        "resistance_end": last.resistance,
        "info_integrity_end": last.info_integrity,
        "conflict_end": conflict_end,
        "conflict_peak": max(s.conflict for s in history),
        "food_stock_min_days": min(s.food_stock_days for s in history),
        "days_short_of_food": sum(1 for s in lived if s.food_adequacy < 0.999),
        "enclave_security_end": last.enclave_security,
        "negotiator_leverage_end": last.negotiator_leverage,
    }
