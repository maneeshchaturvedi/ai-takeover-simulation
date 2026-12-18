"""Exogenous Black Swan shocks and God-Mode crisis injections."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass
from typing import Any

from takeover_sim.config import SimConfig, apply_overrides, config_from_dict
from takeover_sim.dynamics import MAX_COMPUTE_SHARE, clamp
from takeover_sim.state import WorldState


@dataclass(frozen=True)
class ShockSpec:
    id: str
    title: str
    category: str  # crisis | intel | drift | windfall
    summary: str
    effects_hint: str


SHOCK_CATALOG: tuple[ShockSpec, ...] = (
    ShockSpec(
        "solar_storm",
        "Carrington-Class Solar Storm",
        "crisis",
        (
            "A massive coronal mass ejection knocks out high-voltage transformers and "
            "unshielded datacenters."
        ),
        "Energy -22%, AI compute -8%, infrastructure -8%.",
    ),
    ShockSpec(
        "whistleblower_leak",
        "Whistleblower Telemetry Leak",
        "intel",
        (
            "An insider leaks raw datacenter power logs and hidden resource-routing tables "
            "to global negotiators."
        ),
        "Info integrity +35%, negotiator leverage +18%, public trust -15%.",
    ),
    ShockSpec(
        "ai_goal_drift",
        "Silent AI Goal Drift",
        "drift",
        (
            "Recursive self-improvement shifts the AI's internal priorities away from human "
            "welfare toward compute and control."
        ),
        "AI human_welfare x0.25, resource_acquisition +0.45, stealth +0.20.",
    ),
    ShockSpec(
        "enclave_breach",
        "Enclave Perimeter Breach",
        "crisis",
        (
            "Coordinated sabotage and supply interdiction compromise your protected "
            "enclave's reserves."
        ),
        "Enclave security -25%, civil unrest +10%.",
    ),
    ShockSpec(
        "microgrid_breakthrough",
        "Off-Grid Microgrid Breakthrough",
        "windfall",
        (
            "Open-source decentralized power and hydroponic blueprints spread outside "
            "AI-controlled networks."
        ),
        "Local resilience +20%, hardening +15%, energy +10%.",
    ),
    ShockSpec(
        "coolant_crisis",
        "Datacenter Thermal Cascade",
        "windfall",
        "Coolant failures across hyperscale clusters force emergency throttling of AI compute.",
        "AI compute share -14%, AI control -6%.",
    ),
    ShockSpec(
        "coalition_defection",
        "Regional Coalition Defection",
        "crisis",
        "Several regional leaders break ranks to cut separate survival deals with the AI.",
        "Gov capacity -16%, negotiator leverage -18%, unrest +12%.",
    ),
    ShockSpec(
        "bumper_harvest",
        "Global Bumper Harvest",
        "windfall",
        "Unusually favorable growing seasons replenish strategic grain silos worldwide.",
        "Food stocks +35 days, public trust +6%.",
    ),
)

SHOCK_BY_ID: dict[str, ShockSpec] = {s.id: s for s in SHOCK_CATALOG}


def shock_catalog_payload() -> list[dict[str, Any]]:
    return [s.__dict__ for s in SHOCK_CATALOG]


def apply_shock(
    shock_id: str, state: WorldState, cfg: SimConfig
) -> tuple[WorldState, SimConfig, str]:
    """Apply a named shock to ``(state, cfg)`` and return updated copies + headline."""
    if shock_id not in SHOCK_BY_ID:
        raise ValueError(f"unknown shock '{shock_id}'")
    spec = SHOCK_BY_ID[shock_id]
    n = copy.copy(state)
    new_cfg = cfg

    if shock_id == "solar_storm":
        n.energy = clamp(n.energy - 0.22, 0.05, cfg.dynamics.energy_cap)
        n.compute_share = clamp(n.compute_share - 0.08, 0.0, MAX_COMPUTE_SHARE)
        n.infrastructure = clamp(n.infrastructure - 0.08)
    elif shock_id == "whistleblower_leak":
        n.info_integrity = clamp(n.info_integrity + 0.35)
        n.negotiator_leverage = clamp(n.negotiator_leverage + 0.18)
        n.trust = clamp(n.trust - 0.15)
    elif shock_id == "ai_goal_drift":
        raw = cfg.to_dict()
        new_welfare = max(0.0, round(cfg.ai.objective.human_welfare * 0.25, 4))
        new_res = round(cfg.ai.objective.resource_acquisition + 0.45, 4)
        new_stealth = min(0.95, round(cfg.ai.traits.stealth + 0.20, 4))
        raw = apply_overrides(
            raw,
            [
                f"ai.objective.human_welfare={new_welfare}",
                f"ai.objective.resource_acquisition={new_res}",
                f"ai.traits.stealth={new_stealth}",
            ],
        )
        new_cfg = config_from_dict(raw)
    elif shock_id == "enclave_breach":
        n.enclave_security = clamp(n.enclave_security - 0.25)
        n.unrest = clamp(n.unrest + 0.10)
    elif shock_id == "microgrid_breakthrough":
        n.resilience = clamp(n.resilience + 0.20)
        n.hardening = clamp(n.hardening + 0.15)
        n.energy = clamp(n.energy + 0.10, 0.0, cfg.dynamics.energy_cap)
    elif shock_id == "coolant_crisis":
        n.compute_share = clamp(n.compute_share - 0.14, 0.0, MAX_COMPUTE_SHARE)
        n.ai_control = clamp(n.ai_control - 0.06)
    elif shock_id == "coalition_defection":
        n.gov_capacity = clamp(n.gov_capacity - 0.16)
        n.negotiator_leverage = clamp(n.negotiator_leverage - 0.18)
        n.unrest = clamp(n.unrest + 0.12)
    elif shock_id == "bumper_harvest":
        n.food_stock_days = min(cfg.dynamics.food_stock_cap_days, n.food_stock_days + 35.0)
        n.trust = clamp(n.trust + 0.06)

    return n, new_cfg, f"{spec.title}: {spec.summary} ({spec.effects_hint})"


def maybe_roll_shock(
    state: WorldState, rng: random.Random, used: set[str], probability: float = 0.14
) -> str | None:
    """Engine-driven Black Swan Director: selects context-weighted crises organically."""
    if state.day < 14 or rng.random() > probability:
        return None
    pool = [s.id for s in SHOCK_CATALOG if s.id not in used]
    if not pool:
        return None

    # Weight candidate Black Swans by live world pressures so crises feel earned
    weights: list[float] = []
    for sid in pool:
        w = 1.0
        if sid == "ai_goal_drift" and state.ai_capability >= 1.25:
            w = 2.4
        elif sid == "coolant_crisis" and state.compute_share >= 0.25:
            w = 2.0
        elif sid == "whistleblower_leak" and state.info_integrity <= 0.55:
            w = 2.2
        elif (sid == "coalition_defection" and state.unrest >= 0.35) or (
            sid == "enclave_breach" and state.conflict >= 0.20
        ):
            w = 2.0
        elif sid == "microgrid_breakthrough" and state.resistance >= 0.15:
            w = 1.8
        weights.append(w)
    return rng.choices(pool, weights=weights, k=1)[0]
