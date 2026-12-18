"""Fog of War: AI stealth and low information integrity distort human telemetry.

The kernel always advances on the true ``WorldState``. When ``cfg.run.fog_of_war``
is enabled, this module computes the *perceived* readings and uncertainty bands
shown to a human negotiator, plus masked AI action labels when the AI conceals
coercive or extractive moves.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from takeover_sim.actions import JointAction
from takeover_sim.config import SimConfig
from takeover_sim.dynamics import clamp
from takeover_sim.state import WorldState

MASKED_AI_ACTIONS: dict[str, str] = {
    "divert_resources": "optimize_logistics",
    "manipulate_information": "hold",
    "expand_control": "provide_services",
    "suppress_dissent": "hold",
}


@dataclass(frozen=True)
class PerceivedMetric:
    reported: float
    uncertainty: float
    obscured: bool


def _signed_jitter(seed: int, day: int, field: str) -> float:
    """Deterministic pseudo-random float in [-1, 1] for a given day and field."""
    digest = hashlib.sha256(f"{seed}:{day}:{field}".encode()).digest()
    raw = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
    return 2.0 * raw - 1.0


def compute_fog_view(
    state: WorldState,
    actions_in_force: JointAction,
    cfg: SimConfig,
    *,
    reveal_truth: bool = False,
    recent_audit: bool = False,
) -> dict[str, Any]:
    """Compute what a human negotiator sees under Fog of War."""
    if not cfg.run.fog_of_war or reveal_truth:
        fog_level = 0.0
    else:
        raw_fog = cfg.ai.traits.stealth * (1.0 - state.info_integrity)
        if recent_audit:
            raw_fog *= 0.35
        fog_level = clamp(raw_fog, 0.0, 0.92)

    reliability = 1.0 - fog_level
    seed = cfg.run.seed

    def blur(
        field: str,
        true_val: float,
        scale: float,
        bias: float,
        lo: float = 0.0,
        hi: float = 1.0,
    ) -> dict[str, Any]:
        if fog_level < 0.05:
            return {"reported": true_val, "uncertainty": 0.0, "obscured": False}
        jitter = _signed_jitter(seed, state.day, field) * scale * fog_level * 0.5
        reported = clamp(true_val + bias * fog_level + jitter, lo, hi)
        uncertainty = round(scale * fog_level, 4)
        return {"reported": round(reported, 4), "uncertainty": uncertainty, "obscured": True}

    metrics: dict[str, dict[str, Any]] = {
        "ai_control": blur("ai_control", state.ai_control, 0.22, -0.18),
        "compute_share": blur("compute_share", state.compute_share, 0.18, -0.16, 0.0, 0.95),
        "ai_capability": blur(
            "ai_capability",
            state.ai_capability,
            max(0.3, state.ai_capability * 0.35),
            -state.ai_capability * 0.25,
            0.1,
            1e6,
        ),
        "food_stock_days": blur(
            "food_stock_days",
            state.food_stock_days,
            35.0,
            24.0,
            0.0,
            cfg.dynamics.food_stock_cap_days,
        ),
        "excess_mortality": blur(
            "excess_mortality", state.excess_mortality, 0.04, -0.025, -0.1, 1.0
        ),
        "autonomy": blur("autonomy", state.autonomy, 0.15, 0.12),
        "welfare": blur("welfare", state.welfare, 0.18, 0.14, 0.0, 2.0),
        "enclave_security": {
            "reported": round(state.enclave_security, 4),
            "uncertainty": 0.0,
            "obscured": False,
        },
        "negotiator_leverage": {
            "reported": round(state.negotiator_leverage, 4),
            "uncertainty": 0.0,
            "obscured": False,
        },
    }

    ai_primary = actions_in_force.get("ai", "hold")
    ai_secondary = actions_in_force.get("ai_secondary", "")
    ai_masked = False
    if fog_level >= 0.30 and ai_primary in MASKED_AI_ACTIONS:
        reported_ai = MASKED_AI_ACTIONS[ai_primary]
        ai_masked = True
    else:
        reported_ai = ai_primary

    if not ai_secondary:
        reported_secondary = ""
        secondary_masked = False
    elif fog_level >= 0.22:
        reported_secondary = "masked_operation"
        secondary_masked = True
    else:
        reported_secondary = ai_secondary
        secondary_masked = False

    return {
        "enabled": cfg.run.fog_of_war and not reveal_truth,
        "reveal_truth": reveal_truth,
        "fog_level": round(fog_level, 4),
        "intel_reliability": round(reliability, 4),
        "reported_ai_action": reported_ai,
        "ai_action_masked": ai_masked,
        "reported_ai_secondary": reported_secondary,
        "ai_secondary_masked": secondary_masked,
        "metrics": metrics,
    }
