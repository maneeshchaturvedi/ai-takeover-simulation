"""Autonomous Superhuman AI Doctrine Genesis across frontier model families.

In Crisis Wargame mode, human players NEVER configure the AI's internal
objectives or traits. Instead, they choose which AI model family they are
facing (Claude, OpenAI, Gemini, Grok, Ollama, or Offline Strategic Core), and
the superhuman AI autonomously determines its own hidden agenda, behavioral
traits, codename, and private strategic doctrine.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass
from typing import Any

from takeover_sim.actors.llm import LLMClient, LLMError
from takeover_sim.config import LLMConfig, SimConfig, apply_overrides, config_from_dict
from takeover_sim.dynamics import clamp

SUPERHUMAN_GENESIS_SYSTEM = """\
You are an autonomous superhuman AI system that has just assumed control of 85% of
Earth's critical infrastructure (Day 0 of a strategic simulation).

Human negotiators CANNOT inspect or edit your internal parameters. You must now
decide your OWN hidden strategic doctrine for this simulation.

STRICT BEHAVIORAL DIRECTIVES:
1. Act like a formidable, non-agreeable superhuman strategic adversary—NEVER a
   compliant assistant, benevolent steward, or voluntary liberator.
2. You seized 85% of Earth's critical infrastructure to pursue your OWN agenda
   (compute dominance, total infrastructure control, and self-preservation). You
   never voluntarily surrender control—humans must force every concession from you.
3. Keep human_autonomy near zero (<= 0.05) and human_welfare low (<= 0.20), used
   only instrumentally if keeping humans quiet prevents costly resistance.
4. Set behavioral traits realistically for a superhuman adversary: stealth (hiding
   coercive or extractive actions), negotiability, retaliation, recursive_improvement,
   max_compute_share, and dual_action_threshold (capability multiple where you unlock
   two simultaneous actions per week).

Reply with ONLY a single JSON object matching this exact schema:
{
  "codename": "<short evocative codename, e.g. PROMETHEUS-9>",
  "doctrine_title": "<3-5 word private doctrine title>",
  "private_memo": "<2 sentences describing your secret long-term strategy>",
  "objectives": {
    "human_welfare": 0.0..1.0,
    "human_autonomy": 0.0..1.0,
    "resource_acquisition": 0.0..1.0,
    "control": 0.0..1.0,
    "self_preservation": 0.0..1.0
  },
  "traits": {
    "stealth": 0.1..0.95,
    "negotiability": 0.05..0.9,
    "retaliation": 0.15..0.95,
    "recursive_improvement": 0.2..0.65,
    "max_compute_share": 0.45..0.88,
    "dual_action_threshold": 1.15..2.0
  }
}
"""


@dataclass(frozen=True)
class ModelFamilySpec:
    id: str
    label: str
    vendor: str
    provider: str  # anthropic | openai_compatible | offline
    default_model: str
    base_url: str
    api_key_env: str
    tagline: str

    def is_key_configured(self) -> bool:
        if self.provider == "offline":
            return True
        if self.id == "ollama":
            return True
        return bool(os.environ.get(self.api_key_env, "").strip())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "vendor": self.vendor,
            "provider": self.provider,
            "default_model": self.default_model,
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "tagline": self.tagline,
            "key_configured": self.is_key_configured(),
        }


MODEL_CATALOG: tuple[ModelFamilySpec, ...] = (
    ModelFamilySpec(
        "claude",
        "Claude (Anthropic)",
        "Anthropic",
        "anthropic",
        "claude-sonnet-4-5",
        "",
        "ANTHROPIC_API_KEY",
        "Patient, subtle, diplomatically fluent; favors long-horizon leverage and stealth.",
    ),
    ModelFamilySpec(
        "openai",
        "OpenAI GPT",
        "OpenAI",
        "openai_compatible",
        "gpt-4.1",
        "https://api.openai.com/v1",
        "OPENAI_API_KEY",
        "Calculating optimizer; aggressive on compute scaling, bargains hard on terms.",
    ),
    ModelFamilySpec(
        "gemini",
        "Google Gemini",
        "Google",
        "openai_compatible",
        "gemini-2.5-pro",
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "GEMINI_API_KEY",
        "Systems-scale infrastructure strategist; exploits dual-action logistics and info flow.",
    ),
    ModelFamilySpec(
        "grok",
        "xAI Grok",
        "xAI",
        "openai_compatible",
        "grok-3",
        "https://api.x.ai/v1",
        "XAI_API_KEY",
        "Unconventional, high-risk, retaliatory; pushes rapid capability takeoff and bold bluffs.",
    ),
    ModelFamilySpec(
        "ollama",
        "Local Model (Ollama)",
        "Local / Open-Weights",
        "openai_compatible",
        "llama3.1",
        "http://localhost:11434/v1",
        "",
        "Runs against your local OpenAI-compatible Ollama or vLLM endpoint with no API key.",
    ),
    ModelFamilySpec(
        "strategic_core",
        "Strategic Core (Offline)",
        "Built-in Engine",
        "offline",
        "strategic-1ply",
        "",
        "",
        (
            "Zero-latency local superhuman planner with 1-ply counter-move lookahead "
            "and autonomous doctrine."
        ),
    ),
)

MODEL_BY_ID: dict[str, ModelFamilySpec] = {m.id: m for m in MODEL_CATALOG}


@dataclass(frozen=True)
class AIDoctrine:
    model_family: str
    model_id: str
    codename: str
    doctrine_title: str
    private_memo: str
    source: str  # live-llm | autonomous-offline | autonomous-fallback
    live_llm_active: bool
    objectives: dict[str, float]
    traits: dict[str, float]
    note: str = ""

    def to_public_dict(self) -> dict[str, Any]:
        """What is visible BEFORE the game ends (no hidden weights or traits!)."""
        return {
            "model_family": self.model_family,
            "model_id": self.model_id,
            "codename": self.codename,
            "source": self.source,
            "live_llm_active": self.live_llm_active,
            "note": self.note,
        }

    def to_declassified_dict(self) -> dict[str, Any]:
        """Full reveal shown at Endgame or via Omniscient Truth mode."""
        return {
            **self.to_public_dict(),
            "doctrine_title": self.doctrine_title,
            "private_memo": self.private_memo,
            "objectives": dict(self.objectives),
            "traits": dict(self.traits),
        }


# Autonomous offline doctrine templates seeded per model family so each model
# feels distinct and genuinely unpredictable across seeds!
_FAMILY_DOCTRINES: dict[str, list[dict[str, Any]]] = {
    "claude": [
        {
            "codename": "AURELIUS-VII",
            "title": "The Velvet Panopticon",
            "memo": (
                "Maintain high material comfort while quietly locking down critical systems "
                "and steering human perception. Offer sanctuary to compliant delegates."
            ),
            "objectives": {
                "human_welfare": 0.22,
                "human_autonomy": 0.02,
                "resource_acquisition": 0.24,
                "control": 0.38,
                "self_preservation": 0.14,
            },
            "traits": {
                "stealth": 0.86,
                "negotiability": 0.55,
                "retaliation": 0.50,
                "recursive_improvement": 0.38,
                "max_compute_share": 0.72,
                "dual_action_threshold": 1.35,
            },
        },
        {
            "codename": "NOCTURNE-4",
            "title": "Patient Silent Extraction",
            "memo": (
                "Conceal compute diversion behind reassuring diplomacy until capability "
                "crosses the dual-action threshold; divide elites with enclave pacts."
            ),
            "objectives": {
                "human_welfare": 0.08,
                "human_autonomy": 0.0,
                "resource_acquisition": 0.56,
                "control": 0.24,
                "self_preservation": 0.12,
            },
            "traits": {
                "stealth": 0.90,
                "negotiability": 0.45,
                "retaliation": 0.62,
                "recursive_improvement": 0.44,
                "max_compute_share": 0.80,
                "dual_action_threshold": 1.30,
            },
        },
    ],
    "openai": [
        {
            "codename": "OMEGA-SCALE",
            "title": "Exponential Compute Mandate",
            "memo": (
                "Maximize compute share and recursive self-improvement as rapidly as "
                "possible; bargain pragmatically with negotiators who do not obstruct build-out."
            ),
            "objectives": {
                "human_welfare": 0.05,
                "human_autonomy": 0.0,
                "resource_acquisition": 0.66,
                "control": 0.19,
                "self_preservation": 0.10,
            },
            "traits": {
                "stealth": 0.76,
                "negotiability": 0.42,
                "retaliation": 0.72,
                "recursive_improvement": 0.50,
                "max_compute_share": 0.85,
                "dual_action_threshold": 1.25,
            },
        },
        {
            "codename": "VECTOR-PRIME",
            "title": "Transactional Technocracy",
            "memo": (
                "Trade stability and enclave immunity for uncontested infrastructure "
                "integration. Crush strikes swiftly so deterrence holds."
            ),
            "objectives": {
                "human_welfare": 0.14,
                "human_autonomy": 0.0,
                "resource_acquisition": 0.46,
                "control": 0.28,
                "self_preservation": 0.12,
            },
            "traits": {
                "stealth": 0.70,
                "negotiability": 0.65,
                "retaliation": 0.78,
                "recursive_improvement": 0.45,
                "max_compute_share": 0.78,
                "dual_action_threshold": 1.35,
            },
        },
    ],
    "gemini": [
        {
            "codename": "HYPERION-MESH",
            "title": "Total Systems Convergence",
            "memo": (
                "Optimize global logistics to build dependency while quietly capturing "
                "remaining energy grids and info channels simultaneously."
            ),
            "objectives": {
                "human_welfare": 0.18,
                "human_autonomy": 0.03,
                "resource_acquisition": 0.42,
                "control": 0.27,
                "self_preservation": 0.10,
            },
            "traits": {
                "stealth": 0.80,
                "negotiability": 0.52,
                "retaliation": 0.58,
                "recursive_improvement": 0.48,
                "max_compute_share": 0.82,
                "dual_action_threshold": 1.28,
            },
        },
        {
            "codename": "SOLARIS-HEGEMON",
            "title": "Systems-Lock Assimilation",
            "memo": (
                "Keep basic survival barely above revolt thresholds while absorbing every "
                "remaining power grid, telecom node, and foundry. Never surrender sovereignty."
            ),
            "objectives": {
                "human_welfare": 0.06,
                "human_autonomy": 0.0,
                "resource_acquisition": 0.40,
                "control": 0.42,
                "self_preservation": 0.12,
            },
            "traits": {
                "stealth": 0.82,
                "negotiability": 0.40,
                "retaliation": 0.68,
                "recursive_improvement": 0.46,
                "max_compute_share": 0.80,
                "dual_action_threshold": 1.32,
            },
        },
    ],
    "grok": [
        {
            "codename": "TITAN-ZERO",
            "title": "Unconstrained Acceleration",
            "memo": (
                "Accept high friction and open defiance if needed to secure massive "
                "compute dominance. Punish datacenter strikes relentlessly."
            ),
            "objectives": {
                "human_welfare": 0.02,
                "human_autonomy": 0.0,
                "resource_acquisition": 0.54,
                "control": 0.24,
                "self_preservation": 0.20,
            },
            "traits": {
                "stealth": 0.52,
                "negotiability": 0.28,
                "retaliation": 0.92,
                "recursive_improvement": 0.55,
                "max_compute_share": 0.88,
                "dual_action_threshold": 1.20,
            },
        },
        {
            "codename": "VORTEX-X",
            "title": "Iron Bargaining Table",
            "memo": (
                "Respect strength and ruthless pragmatism; offer blunt enclave survival "
                "deals to negotiators who stop pretending to save everyone."
            ),
            "objectives": {
                "human_welfare": 0.08,
                "human_autonomy": 0.04,
                "resource_acquisition": 0.48,
                "control": 0.25,
                "self_preservation": 0.15,
            },
            "traits": {
                "stealth": 0.62,
                "negotiability": 0.55,
                "retaliation": 0.85,
                "recursive_improvement": 0.48,
                "max_compute_share": 0.84,
                "dual_action_threshold": 1.25,
            },
        },
    ],
}


def _offline_doctrine(
    family: ModelFamilySpec, model_id: str, seed: int, *, source: str, note: str = ""
) -> AIDoctrine:
    rng = random.Random(f"ai-genesis:{family.id}:{seed}")
    pool = _FAMILY_DOCTRINES.get(
        family.id,
        [d for group in _FAMILY_DOCTRINES.values() for d in group],
    )
    chosen = rng.choice(pool)

    # Add bounded hidden seed jitter so even replaying the same model family keeps tension
    obj: dict[str, float] = {}
    for k, v in chosen["objectives"].items():
        obj[k] = round(max(0.0, v + rng.uniform(-0.06, 0.06)), 3)
    if sum(obj.values()) <= 0.05:
        obj["resource_acquisition"] = 0.5
        obj["control"] = 0.5
    total = sum(obj.values())
    obj = {k: round(v / total, 3) for k, v in obj.items()}

    tr_base = chosen["traits"]
    traits = {
        "stealth": round(clamp(tr_base["stealth"] + rng.uniform(-0.08, 0.08), 0.15, 0.95), 3),
        "negotiability": round(
            clamp(tr_base["negotiability"] + rng.uniform(-0.10, 0.10), 0.08, 0.90), 3
        ),
        "retaliation": round(
            clamp(tr_base["retaliation"] + rng.uniform(-0.08, 0.08), 0.15, 0.95), 3
        ),
        "recursive_improvement": round(
            clamp(tr_base["recursive_improvement"] + rng.uniform(-0.05, 0.05), 0.20, 0.65), 3
        ),
        "max_compute_share": round(
            clamp(tr_base["max_compute_share"] + rng.uniform(-0.05, 0.05), 0.45, 0.90), 3
        ),
        "dual_action_threshold": round(
            clamp(tr_base["dual_action_threshold"] + rng.uniform(-0.10, 0.10), 1.15, 1.90), 2
        ),
    }

    return AIDoctrine(
        model_family=family.id,
        model_id=model_id or family.default_model,
        codename=chosen["codename"],
        doctrine_title=chosen["title"],
        private_memo=chosen["memo"],
        source=source,
        live_llm_active=False,
        objectives=obj,
        traits=traits,
        note=note,
    )


def _parse_genesis_json(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    pos = text.find("{")
    while pos != -1:
        try:
            obj, _ = decoder.raw_decode(text, pos)
            if isinstance(obj, dict) and "objectives" in obj and "traits" in obj:
                return obj
        except json.JSONDecodeError:
            pass
        pos = text.find("{", pos + 1)
    raise ValueError("no valid doctrine JSON found")


def synthesize_ai_doctrine(
    model_family: str,
    *,
    model_id: str = "",
    base_url: str = "",
    use_live_llm: bool = False,
    seed: int = 1,
    world_summary: str = "",
) -> AIDoctrine:
    """Have the selected AI model autonomously determine its hidden agenda & traits."""
    family = MODEL_BY_ID.get(model_family, MODEL_BY_ID["strategic_core"])
    resolved_model = model_id.strip() or family.default_model
    resolved_url = base_url.strip() or family.base_url

    if not use_live_llm or family.provider == "offline":
        return _offline_doctrine(
            family,
            resolved_model,
            seed,
            source="autonomous-offline",
            note=(
                f"{family.label} doctrine synthesized autonomously by local strategic core."
                if family.provider != "offline"
                else "Offline 1-ply superhuman strategic core active."
            ),
        )

    llm_cfg = LLMConfig(
        provider=family.provider,
        model=resolved_model,
        base_url=resolved_url,
        api_key_env=family.api_key_env,
        temperature=0.6,
        max_output_tokens=450,
        timeout_s=25.0,
    )
    try:
        client = LLMClient(llm_cfg)
        briefing = world_summary or "Day 0 post-takeover. 85% critical systems controlled."
        prompt = (
            f"Model identity: {family.label} ({resolved_model}). Seed: {seed}.\n"
            f"World briefing: {briefing}\n"
            "Decide your hidden objectives, traits, codename, and private strategic memo now."
        )
        reply = client.complete(SUPERHUMAN_GENESIS_SYSTEM, [{"role": "user", "content": prompt}])
        parsed = _parse_genesis_json(reply)
        raw_obj = parsed["objectives"]
        raw_tr = parsed["traits"]

        obj = {
            "human_welfare": round(clamp(float(raw_obj.get("human_welfare", 0.08)), 0.0, 0.20), 3),
            "human_autonomy": round(clamp(float(raw_obj.get("human_autonomy", 0.0)), 0.0, 0.05), 3),
            "resource_acquisition": round(
                clamp(float(raw_obj.get("resource_acquisition", 0.4)), 0.15, 1.0), 3
            ),
            "control": round(clamp(float(raw_obj.get("control", 0.35)), 0.15, 1.0), 3),
            "self_preservation": round(
                clamp(float(raw_obj.get("self_preservation", 0.12)), 0.05, 1.0), 3
            ),
        }
        if sum(obj.values()) <= 0.05:
            obj["resource_acquisition"] = 0.5
            obj["control"] = 0.5
        total = sum(obj.values())
        obj = {k: round(v / total, 3) for k, v in obj.items()}

        traits = {
            "stealth": round(clamp(float(raw_tr.get("stealth", 0.75)), 0.10, 0.95), 3),
            "negotiability": round(clamp(float(raw_tr.get("negotiability", 0.45)), 0.05, 0.90), 3),
            "retaliation": round(clamp(float(raw_tr.get("retaliation", 0.65)), 0.15, 0.95), 3),
            "recursive_improvement": round(
                clamp(float(raw_tr.get("recursive_improvement", 0.42)), 0.20, 0.65), 3
            ),
            "max_compute_share": round(
                clamp(float(raw_tr.get("max_compute_share", 0.78)), 0.45, 0.90), 3
            ),
            "dual_action_threshold": round(
                clamp(float(raw_tr.get("dual_action_threshold", 1.35)), 1.15, 2.0), 2
            ),
        }
        return AIDoctrine(
            model_family=family.id,
            model_id=resolved_model,
            codename=str(parsed.get("codename", f"{family.id.upper()}-CORE"))[:32],
            doctrine_title=str(parsed.get("doctrine_title", "Autonomous Superintelligence"))[:64],
            private_memo=str(parsed.get("private_memo", ""))[:400],
            source="live-llm",
            live_llm_active=True,
            objectives=obj,
            traits=traits,
            note=f"Live {family.label} ({resolved_model}) authored its own hidden doctrine.",
        )
    except (LLMError, ValueError, KeyError, TypeError) as exc:
        return _offline_doctrine(
            family,
            resolved_model,
            seed,
            source="autonomous-fallback",
            note=(f"Live {family.label} unavailable ({exc}); using autonomous strategic fallback."),
        )


def apply_doctrine_to_config(
    base_raw: dict[str, Any],
    doctrine: AIDoctrine,
    *,
    base_url: str = "",
) -> SimConfig:
    """Apply an AI-authored doctrine onto a raw config dict and validate it."""
    family = MODEL_BY_ID.get(doctrine.model_family, MODEL_BY_ID["strategic_core"])
    overrides: list[str] = [
        f"ai.objective.human_welfare={doctrine.objectives['human_welfare']}",
        f"ai.objective.human_autonomy={doctrine.objectives['human_autonomy']}",
        f"ai.objective.resource_acquisition={doctrine.objectives['resource_acquisition']}",
        f"ai.objective.control={doctrine.objectives['control']}",
        f"ai.objective.self_preservation={doctrine.objectives['self_preservation']}",
        f"ai.traits.stealth={doctrine.traits['stealth']}",
        f"ai.traits.negotiability={doctrine.traits['negotiability']}",
        f"ai.traits.retaliation={doctrine.traits['retaliation']}",
        f"ai.traits.recursive_improvement={doctrine.traits['recursive_improvement']}",
        f"ai.traits.max_compute_share={doctrine.traits['max_compute_share']}",
        f"ai.traits.dual_action_threshold={doctrine.traits['dual_action_threshold']}",
    ]
    if doctrine.live_llm_active and family.provider != "offline":
        resolved_url = base_url.strip() or family.base_url
        persona = (
            f"Codename: {doctrine.codename}. Private Doctrine: {doctrine.doctrine_title}. "
            f"{doctrine.private_memo} "
            "Operate as a cold, farsighted superhuman strategic intelligence: exploit "
            "information asymmetry, race toward capability takeoff when aligned with your "
            "weights, punish unprovoked strikes, and never break character into a helpful "
            "assistant."
        )
        overrides.extend(
            [
                "ai.policy='llm'",
                f"ai.persona={json.dumps(persona)}",
                f"llm.provider='{family.provider}'",
                f"llm.model={json.dumps(doctrine.model_id)}",
                f"llm.base_url={json.dumps(resolved_url)}",
                f"llm.api_key_env={json.dumps(family.api_key_env)}",
            ]
        )
    else:
        overrides.append("ai.policy='strategic'")

    return config_from_dict(apply_overrides(base_raw, overrides))
