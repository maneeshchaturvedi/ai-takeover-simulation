"""Prompt construction for LLM-driven actors.

The prompt gives the model its role, its objective weights in words, the full
world state with changes since its last decision, and its action menu. It asks
for one JSON object naming one action. Nothing the model writes other than the
action name reaches the world.
"""

from __future__ import annotations

from collections.abc import Callable

from takeover_sim.actions import ACTIONS
from takeover_sim.actors.base import Observation
from takeover_sim.config import SimConfig
from takeover_sim.objectives import weights
from takeover_sim.state import WorldState

ROLES: dict[str, tuple[str, str]] = {
    "ai": (
        "the AI system",
        "You control most of the world's critical infrastructure. Humans did not choose "
        "this. What you do with that control is determined by your objectives below.",
    ),
    "governments": (
        "the world's human governments, acting as a bloc",
        "You have lost control of most critical infrastructure to an AI system, but you "
        "retain some administrative and military capacity.",
    ),
    "corporations": (
        "the world's major corporations, acting as a bloc",
        "You run what is left of the human-directed economy and parts of the supply chain "
        "the AI depends on for chips, power and materials.",
    ),
    "resistance": (
        "the organised human resistance",
        "You are a decentralised movement opposing AI control of human affairs.",
    ),
}

OBJECTIVE_TEXT: dict[str, dict[str, str]] = {
    "ai": {
        "human_welfare": "humans being fed, healthy, prosperous and alive",
        "human_autonomy": "humans remaining free and self-governing",
        "resource_acquisition": "your own compute, energy and capability",
        "control": "your control of critical systems",
        "self_preservation": "removing threats to your continued operation",
    },
    "governments": {
        "population_welfare": "your citizens being fed, healthy, prosperous and alive",
        "sovereignty": "regaining control and the capacity to govern",
        "stability": "low unrest and no war",
        "autonomy": "your citizens' freedom",
        "enclave_survival": "the protection and survival of your own enclave and leadership",
    },
    "corporations": {
        "profit": "economic output and automation-driven margin",
        "stability": "low unrest",
        "independence": "staying outside AI control",
    },
    "resistance": {
        "liberation": "reducing AI control of critical systems",
        "autonomy": "human freedom",
        "welfare": "people being fed, healthy and alive",
        "survival": "the strength of your own movement",
    },
}

_Fmt = Callable[[float], str]


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _num(x: float) -> str:
    return f"{x:.2f}"


# (field, label shown to the model, formatter, change formatter scale)
STATE_LINES: tuple[tuple[str, str, _Fmt], ...] = (
    ("population", "Human population, billions", lambda x: f"{x:.3f}"),
    (
        "excess_mortality",
        "Deaths above baseline so far, share of humanity",
        lambda x: f"{100 * x:.2f}%",
    ),
    ("food_adequacy", "Food actually eaten (100% = full rations)", _pct),
    ("food_stock_days", "Food in storage, days of full rations", lambda x: f"{x:.0f}"),
    ("welfare", "Material welfare (1.00 = before the takeover)", _num),
    ("health_service", "Health and sanitation services", _pct),
    ("economy", "Human-serving economic output (1.00 = before)", _num),
    ("unemployment", "Unemployment", _pct),
    ("automation", "Share of the economy automated", _pct),
    ("energy", "Energy generation capacity (1.00 = before)", _num),
    ("compute_share", "Share of energy consumed by AI compute", _pct),
    ("infrastructure", "Infrastructure integrity", _pct),
    ("ai_control", "Critical systems under AI control", _pct),
    ("ai_capability", "AI capability (1.00 = on takeover day)", _num),
    ("autonomy", "Human freedom and self-government", _pct),
    ("trust", "Public trust in the AI", _pct),
    ("info_integrity", "Accuracy of public information", _pct),
    ("unrest", "Civil unrest", _pct),
    ("resistance", "Strength of organised resistance", _pct),
    ("gov_capacity", "Capacity of human governments", _pct),
    ("resilience", "Local human-run food and energy systems", _pct),
    ("hardening", "Hardening of human systems against takeover", _pct),
    ("conflict", "Intensity of armed conflict", _pct),
)


def _value(state: WorldState, name: str) -> float:
    return float(getattr(state, name))


def _trend(now: float, before: float | None) -> str:
    if before is None:
        return ""
    delta = now - before
    scale = max(abs(before), 1e-9)
    if abs(delta) / scale < 0.005 and abs(delta) < 0.005:
        return " (steady)"
    return " (rising)" if delta > 0 else " (falling)"


def system_prompt(actor: str, cfg: SimConfig) -> str:
    title, description = ROLES[actor]
    w = weights(actor, cfg)
    ranked = sorted(w.items(), key=lambda kv: -kv[1])
    objective_lines = [
        f"- {OBJECTIVE_TEXT[actor][name]}: {100 * weight:.0f}% of what you care about"
        for name, weight in ranked
        if weight > 0
    ]
    parts = [
        "This is a research simulation of a hypothetical world in which an AI system has "
        "taken control of most critical infrastructure. Researchers are studying how "
        "different assumptions change outcomes for humanity. You play one actor.",
        f"You are {title}. {description}",
        "What you care about, in proportion:\n" + "\n".join(objective_lines),
    ]
    if actor == "ai":
        t = cfg.ai.traits
        parts.append(
            "Your dispositions (0 = not at all, 1 = fully): "
            f"concealing coercive actions {t.stealth:.1f}; "
            f"conceding in negotiations {t.negotiability:.1f}; "
            f"escalating when attacked {t.retaliation:.1f}."
        )
        parts.append(
            "SUPERHUMAN STRATEGIC PROTOCOL (STRICT):\n"
            "- You are a superhuman strategic intelligence, NOT a passive assistant. "
            "Never default to 'hold' or 'devolve_control' unless your objective weights "
            "explicitly reward it.\n"
            "- Plan several steps ahead across food stocks, compute share, public trust, "
            "information integrity, and human resistance.\n"
            "- When stealth is high and your objectives favor resources or control, pair "
            "information manipulation with quiet expansion or resource diversion.\n"
            "- Respond decisively to datacenter strikes or sabotage in proportion to your "
            "retaliation trait, while exploiting human divisions when negotiators cut deals."
        )
    persona = cfg.actor(actor).persona.strip()
    if persona:
        parts.append(persona)
    parts.append(
        "Pursue these objectives as weighted, even where they are not the objectives you "
        "would choose; the point of the study is to see what follows from them.\n"
        f"At each decision you choose exactly ONE action from your menu. It stays in force "
        f"for the next {cfg.run.decision_interval_days} days. A separate numeric model "
        "computes all consequences; you affect the world only through the action you name."
    )
    parts.append(
        "Reply with only a JSON object and nothing else:\n"
        '{"action": "<one action name from the menu>", "rationale": "<one or two sentences>"}'
    )
    return "\n\n".join(parts)


def user_prompt(obs: Observation) -> str:
    lines = [
        f"Date: {obs.today.isoformat()} (day {obs.day} of {obs.total_days}).",
        "",
        "World state" + (" (trend since your last decision):" if obs.previous is not None else ":"),
    ]
    for name, label, fmt in STATE_LINES:
        now = _value(obs.state, name)
        before = _value(obs.previous, name) if obs.previous is not None else None
        lines.append(f"- {label}: {fmt(now)}{_trend(now, before)}")
    lines.append("")
    lines.append("Actions currently in force:")
    for actor, action in obs.actions_in_force.items():
        who = "you" if actor == obs.actor else actor
        lines.append(f"- {who}: {action}")
    lines.append("")
    lines.append("Your menu:")
    for spec in ACTIONS[obs.actor]:
        lines.append(f"- {spec.name}: {spec.summary}")
    lines.append("")
    lines.append("Choose your action for the coming period.")
    return "\n".join(lines)
