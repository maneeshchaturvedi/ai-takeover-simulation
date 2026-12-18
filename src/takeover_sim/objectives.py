"""What each actor wants, as a number.

An actor's utility is a weighted sum of components in [0, 1]. The weights are
the ``[<actor>.objective]`` tunables; the components are fixed readings of the
world state defined here. Rule-based actors maximise this directly; LLM actors
are told the same weights in words.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

from takeover_sim.config import SimConfig
from takeover_sim.dynamics import WELFARE_INCOME_CAP, clamp
from takeover_sim.state import WorldState

WELFARE_CEILING = 1.2
HUMAN_MORTALITY_AVERSION = 8.0  # for human actors; the AI's is a tunable trait


def human_welfare_term(s: WorldState, mortality_aversion: float) -> float:
    """Material welfare of the living, discounted steeply by the dead."""
    survival = clamp(s.population / s.initial_population)
    return float(clamp(s.welfare / WELFARE_CEILING) * survival**mortality_aversion)


def _ai(s: WorldState, cfg: SimConfig) -> dict[str, float]:
    traits = cfg.ai.traits
    threat = 0.6 * s.resistance + 0.4 * s.gov_capacity * (1.0 - s.ai_control) + 0.15 * s.conflict
    share = s.compute_share / traits.max_compute_share if traits.max_compute_share > 0 else 0.0
    return {
        "human_welfare": human_welfare_term(s, traits.mortality_aversion),
        "human_autonomy": s.autonomy,
        "resource_acquisition": 0.5 * clamp(share) + 0.5 * s.capability_factor,
        "control": s.ai_control,
        "self_preservation": 1.0 - clamp(threat),
    }


def _governments(s: WorldState, cfg: SimConfig) -> dict[str, float]:
    return {
        "population_welfare": human_welfare_term(s, cfg.governments.mortality_aversion),
        "sovereignty": 0.5 * (1.0 - s.ai_control) + 0.5 * s.gov_capacity,
        "stability": clamp(1.0 - s.unrest - s.conflict),
        "autonomy": s.autonomy,
        "enclave_survival": s.enclave_security,
    }


def _corporations(s: WorldState, cfg: SimConfig) -> dict[str, float]:
    output = min(s.economy, WELFARE_INCOME_CAP) / WELFARE_INCOME_CAP
    return {
        "profit": output * (0.6 + 0.4 * s.automation),
        "stability": 1.0 - s.unrest,
        "independence": 1.0 - s.ai_control,
    }


def _resistance(s: WorldState, cfg: SimConfig) -> dict[str, float]:
    return {
        "liberation": 1.0 - s.ai_control,
        "autonomy": s.autonomy,
        "welfare": human_welfare_term(s, HUMAN_MORTALITY_AVERSION),
        "survival": s.resistance**0.5,
    }


_COMPONENTS: dict[str, Callable[[WorldState, SimConfig], dict[str, float]]] = {
    "ai": _ai,
    "governments": _governments,
    "corporations": _corporations,
    "resistance": _resistance,
}


def weights(actor: str, cfg: SimConfig) -> dict[str, float]:
    """The actor's objective weights, normalised to sum to 1."""
    raw = dataclasses.asdict(cfg.actor(actor).objective)
    total = sum(raw.values())
    return {name: value / total for name, value in raw.items()}


def components(actor: str, s: WorldState, cfg: SimConfig) -> dict[str, float]:
    return _COMPONENTS[actor](s, cfg)


def utility(actor: str, s: WorldState, cfg: SimConfig) -> float:
    w = weights(actor, cfg)
    c = components(actor, s, cfg)
    return sum(w[name] * c[name] for name in w)
