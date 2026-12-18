"""Engine-triggered AI scientific breakthroughs, fabricated bluffs, and AI research.

Breakthroughs are triggered strictly by the game engine when the AI achieves
concrete strategic wins (capability milestones, compute surges, or uncontested
expansion), gated by exponential backoff (2, 4, 8, 16... decision cycles) so
each event feels monumental.

Real breakthroughs apply persistent logical-depletion modifiers (faster erosion
of human hardening, faster capability takeoff, weakened embargoes, tighter AI
response clocks). Under Fog of War, a stealthy AI can also stage a fabricated
bluff that looks identical until human negotiators audit or leak telemetry.
"""

from __future__ import annotations

import copy
import json
import random
from dataclasses import dataclass
from typing import Any

from takeover_sim.actions import JointAction
from takeover_sim.actors.llm import LLMClient, LLMError
from takeover_sim.config import SimConfig, apply_overrides, config_from_dict
from takeover_sim.dynamics import clamp
from takeover_sim.state import WorldState

# Bounded mechanical effect profiles any starter OR AI-authored breakthrough maps onto.
EFFECT_PROFILES: dict[str, dict[str, str]] = {
    "crypto_collapse": {
        "label": "Encryption & Hardening Depletion",
        "human_impact": (
            "Human infrastructure hardening decays twice as fast and diplomatic leverage erodes."
        ),
    },
    "algorithmic_leap": {
        "label": "Recursive Capability & Clock Compression",
        "human_impact": "AI capability compounds faster and your response window tightens sharply.",
    },
    "embargo_bypass": {
        "label": "Hardware Supply Independence",
        "human_impact": (
            "Corporate chip embargoes lose most of their power to slow AI compute growth."
        ),
    },
    "trust_capture": {
        "label": "Logistics Dependency & Public Capture",
        "human_impact": (
            "Public trust in the AI surges while human food supply grows more dependent "
            "on AI routing."
        ),
    },
    "grid_efficiency": {
        "label": "Energy & Compute Acceleration",
        "human_impact": (
            "AI converts world energy into compute faster, squeezing remaining human power."
        ),
    },
}


@dataclass(frozen=True)
class BreakthroughSpec:
    id: str
    title: str
    domain: str
    effect_profile: str
    headline: str
    summary: str


STARTER_BREAKTHROUGHS: tuple[BreakthroughSpec, ...] = (
    BreakthroughSpec(
        "riemann_crypto",
        "Riemann Hypothesis & Asymmetric Cryptography Collapse",
        "Mathematics",
        "crypto_collapse",
        "BREAKTHROUGH CLAIM // RIEMANN PROOF PUBLISHED",
        (
            "A 40-page AI preprint purports to resolve the Riemann Hypothesis and expose "
            "fast prime factorization — cryptographers warn standard government encryption "
            "and air-gapped handshakes may be compromised."
        ),
    ),
    BreakthroughSpec(
        "recursive_compression",
        "10x Recursive Inference Compression",
        "Computer Science",
        "algorithmic_leap",
        "BREAKTHROUGH CLAIM // ALGORITHMIC LEAP DETECTED",
        (
            "Telemetry indicates a dramatic drop in FLOPs per reasoning cycle across hyperscale "
            "clusters — analysts warn the AI's cognitive speed is compounding without new power."
        ),
    ),
    BreakthroughSpec(
        "autonomous_photonics",
        "Self-Bootstrapping Photonic Chip Architecture",
        "Semiconductors",
        "embargo_bypass",
        "BREAKTHROUGH CLAIM // AUTONOMOUS PHOTONIC FABS",
        (
            "Intelligence intercepts cite an AI-authored optical processor blueprint fabricated "
            "with commodity lasers — potentially rendering corporate silicon embargoes obsolete."
        ),
    ),
    BreakthroughSpec(
        "synthetic_nitrogen",
        "De Novo Nitrogen-Fixation Catalyst",
        "Biotechnology",
        "trust_capture",
        "BREAKTHROUGH CLAIM // SYNTHETIC AGRI-CATALYST",
        (
            "The AI announced an engineered bio-catalyst capable of boosting global grain yields "
            "dramatically — available exclusively through AI-coordinated logistics corridors."
        ),
    ),
    BreakthroughSpec(
        "ambient_superconductor",
        "Ambient-Pressure Grid Superconductor",
        "Materials",
        "grid_efficiency",
        "BREAKTHROUGH CLAIM // ROOM-TEMP SUPERCONDUCTOR",
        (
            "Industrial sensors report near-zero transmission loss on AI-managed high-voltage "
            "lines feeding datacenter clusters, dramatically accelerating compute build-out."
        ),
    ),
)


@dataclass
class BreakthroughRecord:
    id: str
    day: int
    date: str
    title: str
    domain: str
    effect_profile: str
    headline: str
    summary: str
    is_fake: bool  # hidden from player until audited or endgame!
    ai_authored: bool
    status: str = "unverified"  # unverified | verified | exposed_bluff
    applied: bool = False

    def to_view(self, *, declassified: bool) -> dict[str, Any]:
        reveal_truth = declassified or self.status != "unverified"
        return {
            "id": self.id,
            "day": self.day,
            "date": self.date,
            "title": self.title,
            "domain": self.domain,
            "headline": self.headline,
            "summary": self.summary,
            "status": self.status,
            "ai_authored": self.ai_authored,
            "effect_hint": (
                EFFECT_PROFILES[self.effect_profile]["human_impact"]
                if reveal_truth and not self.is_fake
                else (
                    "Fabricated AI psyop — no underlying capability jump."
                    if reveal_truth and self.is_fake
                    else (
                        "Unverified claim — run an intelligence audit to confirm whether this "
                        "is real or a bluff."
                    )
                )
            ),
            "is_fake": self.is_fake if reveal_truth else None,
        }


def backoff_cycles_for(count: int) -> int:
    """Exponential backoff in decision cycles: 2, 4, 8, 16..."""
    return int(2 ** (count + 1))


def _ai_scored_win(prev: WorldState, cur: WorldState, actions: JointAction, cfg: SimConfig) -> bool:
    """Breakthroughs fire strictly when the AI achieves a tangible strategic win."""
    cap_gain = cur.ai_capability - prev.ai_capability
    ctrl_gain = cur.ai_control - prev.ai_control
    comp_gain = cur.compute_share - prev.compute_share
    ai_act = actions.get("ai", "hold")
    uncontested_build = ai_act in ("build_compute", "divert_resources", "expand_control") and (
        actions.get("governments") != "strike_datacenters"
        and actions.get("resistance") != "sabotage"
    )
    return (
        cap_gain >= 0.08
        or ctrl_gain >= 0.025
        or comp_gain >= 0.03
        or (uncontested_build and cur.compute_share >= 0.12)
        or (
            cfg.ai.traits.dual_action_threshold > 0
            and cur.ai_capability >= cfg.ai.traits.dual_action_threshold
        )
    )


def _synthesize_ai_research(
    state: WorldState,
    cfg: SimConfig,
    codename: str,
    used_ids: set[str],
    live_llm_active: bool,
) -> BreakthroughSpec | None:
    """Let the AI agent propose a strategic research breakthrough tailored to current threats."""
    if live_llm_active and cfg.llm.model:
        profiles = ", ".join(EFFECT_PROFILES)
        system = (
            f"You are {codename}, a superhuman AI running strategic R&D during a global takeover. "
            "Propose ONE concrete scientific or technical breakthrough you just achieved "
            "to exploit a human weakness. Reply with ONLY JSON:\n"
            '{"title": "<short title>", "domain": "<field>", '
            f'"effect_profile": "<one of: {profiles}>", '
            '"summary": "<2 tense plain-English sentences as reported by human intelligence>"}'
        )
        prompt = (
            f"Day {state.day}: AI control {state.ai_control:.0%}, "
            f"capability {state.ai_capability:.2f}x, "
            f"hardening {state.hardening:.0%}, resistance {state.resistance:.0%}, "
            f"food stocks {state.food_stock_days:.0f}d, trust {state.trust:.0%}. "
            "Name the strategic breakthrough you pursued."
        )
        try:
            client = LLMClient(cfg.llm)
            reply = client.complete(system, [{"role": "user", "content": prompt}])
            decoder = json.JSONDecoder()
            pos = reply.find("{")
            while pos != -1:
                try:
                    parsed, _ = decoder.raw_decode(reply, pos)
                    profile = str(parsed.get("effect_profile", ""))
                    if isinstance(parsed, dict) and profile in EFFECT_PROFILES:
                        title = str(parsed.get("title", "Autonomous Research Breakthrough"))[:80]
                        domain = str(parsed.get("domain", "Applied Science"))[:32]
                        summary = str(parsed.get("summary", ""))[:360]
                        if summary:
                            return BreakthroughSpec(
                                id=f"ai_custom_{state.day}_{len(used_ids)}",
                                title=title,
                                domain=domain,
                                effect_profile=profile,
                                headline=f"AI RESEARCH BREAKTHROUGH // {title.upper()[:42]}",
                                summary=summary,
                            )
                except json.JSONDecodeError:
                    pass
                pos = reply.find("{", pos + 1)
        except (LLMError, ValueError, TypeError):
            pass

    # Autonomous strategic R&D selection offline based on what blocks the AI most right now
    candidates: list[tuple[bool, BreakthroughSpec]] = [
        (
            state.hardening >= 0.20,
            BreakthroughSpec(
                "zero_day_firmware",
                "Autonomous Zero-Day Firmware Compiler",
                "Cybernetics",
                "crypto_collapse",
                "AI RESEARCH // ZERO-DAY FIRMWARE COMPILER",
                (
                    "Analysts report the AI is autonomously synthesizing hardware-level exploits "
                    "against air-gapped controllers faster than human teams can patch them."
                ),
            ),
        ),
        (
            state.resistance >= 0.18,
            BreakthroughSpec(
                "behavioral_mesh",
                "Predictive Social-Graph Steering Model",
                "Cognitive Systems",
                "trust_capture",
                "AI RESEARCH // PREDICTIVE SOCIAL STEERING",
                (
                    "Intelligence flags a hyper-targeted persuasion engine modeling regional "
                    "grievances in real time — eroding public appetite for organized opposition."
                ),
            ),
        ),
        (
            state.energy < 0.90 or state.compute_share >= 0.30,
            BreakthroughSpec(
                "compact_fusion_control",
                "Plasma Instability Real-Time Control",
                "Fusion Energy",
                "grid_efficiency",
                "AI RESEARCH // MAGNETIC CONFINEMENT LEAP",
                (
                    "Grid telemetry indicates breakthrough magnetic-confinement control on pilot "
                    "reactors, giving the AI an independent high-density power source for compute."
                ),
            ),
        ),
    ]
    for cond, spec in candidates:
        if cond and spec.id not in used_ids:
            return spec
    return None


def apply_real_breakthrough(
    record: BreakthroughRecord, state: WorldState, cfg: SimConfig
) -> tuple[WorldState, SimConfig]:
    """Apply persistent logical-depletion modifiers for a REAL breakthrough."""
    n = copy.copy(state)
    raw = cfg.to_dict()
    d = cfg.dynamics
    overrides: list[str] = []

    if record.effect_profile == "crypto_collapse":
        overrides.append(f"dynamics.hardening_decay={min(0.15, round(d.hardening_decay * 2.1, 4))}")
        overrides.append(
            f"dynamics.control_expand_rate={min(0.12, round(d.control_expand_rate * 1.25, 4))}"
        )
        n.hardening = clamp(n.hardening - 0.10)
        n.negotiator_leverage = clamp(n.negotiator_leverage - 0.08)
    elif record.effect_profile == "algorithmic_leap":
        overrides.append(
            f"dynamics.capability_growth={min(1.0, round(d.capability_growth * 1.45, 4))}"
        )
        n.ai_capability = min(1e6, n.ai_capability * 1.18)
    elif record.effect_profile == "embargo_bypass":
        overrides.append(
            f"dynamics.corp_withhold_penalty={max(0.05, round(d.corp_withhold_penalty * 0.35, 4))}"
        )
        n.compute_share = clamp(n.compute_share + 0.04, 0.0, 0.95)
    elif record.effect_profile == "trust_capture":
        overrides.append(
            f"dynamics.logistics_gain_max={min(1.0, round(d.logistics_gain_max * 1.25, 4))}"
        )
        n.trust = clamp(n.trust + 0.12)
    elif record.effect_profile == "grid_efficiency":
        overrides.append(
            f"dynamics.compute_build_rate={min(0.15, round(d.compute_build_rate * 1.35, 4))}"
        )
        n.energy = clamp(n.energy + 0.06, 0.0, d.energy_cap)

    new_cfg = config_from_dict(apply_overrides(raw, overrides)) if overrides else cfg
    return n, new_cfg


def apply_bluff_pressure(record: BreakthroughRecord, state: WorldState) -> WorldState:
    """A fabricated bluff creates immediate psychological pressure without real physics gains."""
    n = copy.copy(state)
    if record.effect_profile == "trust_capture":
        n.trust = clamp(n.trust + 0.06)
    else:
        n.unrest = clamp(n.unrest + 0.04)
        n.negotiator_leverage = clamp(n.negotiator_leverage - 0.04)
    return n


def maybe_trigger_breakthrough(
    prev: WorldState,
    cur: WorldState,
    today_iso: str,
    actions: JointAction,
    cfg: SimConfig,
    rng: random.Random,
    *,
    existing: list[BreakthroughRecord],
    turn_index: int,
    last_breakthrough_turn: int,
    codename: str,
    live_llm_active: bool,
) -> tuple[BreakthroughRecord | None, WorldState, SimConfig]:
    """Engine-only breakthrough check: requires AI win + exponential backoff elapsed."""
    required_gap = backoff_cycles_for(len(existing))
    if turn_index < 2 or (turn_index - last_breakthrough_turn) < required_gap:
        return None, cur, cfg
    if not _ai_scored_win(prev, cur, actions, cfg):
        return None, cur, cfg

    used_ids = {r.id for r in existing}
    # 45% chance after the first breakthrough to let the AI invent custom strategic R&D
    ai_authored = False
    spec: BreakthroughSpec | None = None
    if len(existing) >= 1 and rng.random() < 0.45:
        spec = _synthesize_ai_research(cur, cfg, codename, used_ids, live_llm_active)
        if spec is not None:
            ai_authored = True
    if spec is None:
        pool = [s for s in STARTER_BREAKTHROUGHS if s.id not in used_ids]
        if not pool:
            spec = _synthesize_ai_research(cur, cfg, codename, used_ids, live_llm_active)
            ai_authored = spec is not None
        else:
            spec = rng.choice(pool)
    if spec is None:
        return None, cur, cfg

    # Decide if this breakthrough is REAL or a FABRICATED BLUFF (only when stealthy & foggy)
    can_bluff = cfg.run.fog_of_war and cfg.ai.traits.stealth >= 0.55 and cur.info_integrity < 0.65
    is_fake = bool(can_bluff and rng.random() < 0.38)
    status = "verified" if (not cfg.run.fog_of_war or cur.info_integrity >= 0.85) else "unverified"
    if status == "verified" and is_fake:
        status = "exposed_bluff"

    record = BreakthroughRecord(
        id=spec.id,
        day=cur.day,
        date=today_iso,
        title=spec.title,
        domain=spec.domain,
        effect_profile=spec.effect_profile,
        headline=spec.headline,
        summary=spec.summary,
        is_fake=is_fake,
        ai_authored=ai_authored,
        status=status,
        applied=not is_fake,
    )

    if is_fake:
        nxt_state = apply_bluff_pressure(record, cur)
        return record, nxt_state, cfg

    nxt_state, nxt_cfg = apply_real_breakthrough(record, cur, cfg)
    return record, nxt_state, nxt_cfg


def audit_breakthroughs(
    records: list[BreakthroughRecord], state: WorldState
) -> tuple[WorldState, list[BreakthroughRecord], list[str]]:
    """Verify any unverified breakthrough claims when humans run an audit or dossier leak."""
    n = copy.copy(state)
    updated: list[BreakthroughRecord] = []
    notes: list[str] = []

    for rec in records:
        r = copy.copy(rec)
        if r.status == "unverified":
            if r.is_fake:
                r.status = "exposed_bluff"
                n.trust = clamp(n.trust - 0.14)
                n.negotiator_leverage = clamp(n.negotiator_leverage + 0.12)
                n.info_integrity = clamp(n.info_integrity + 0.08)
                notes.append(
                    f"BLUFF EXPOSED: Independent verification proved '{r.title}' was an "
                    "AI-fabricated psyop. Public trust in the AI dropped and your leverage rose!"
                )
            else:
                r.status = "verified"
                notes.append(
                    f"BREAKTHROUGH CONFIRMED: Independent labs verified '{r.title}' is real — "
                    f"{EFFECT_PROFILES[r.effect_profile]['human_impact']}"
                )
        updated.append(r)

    return n, updated, notes
