"""Typed, validated, self-documenting configuration.

Every tunable in the simulation is a field on one of the dataclasses below, with
a default, a documented meaning and (where it makes sense) a legal range. The
loader is strict: an unknown key or an out-of-range value is an error rather
than a silently ignored typo, because a mistyped parameter in a sweep would
otherwise produce results that look valid and mean nothing.

Scenario files are TOML (or JSON, as written by a previous run) and may name a
parent with ``extends = "baseline.toml"`` so a scenario is only its differences.
"""

from __future__ import annotations

import dataclasses
import difflib
import json
import tomllib
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import date
from pathlib import Path
from typing import Any, get_type_hints

ACTOR_NAMES: tuple[str, ...] = ("ai", "governments", "corporations", "resistance")
POLICIES: tuple[str, ...] = ("rule", "strategic", "llm", "scripted", "human")
MAX_EXTENDS_DEPTH = 8


class ConfigError(ValueError):
    """A scenario file or override is invalid."""


def p(
    default: Any,
    doc: str,
    lo: float | None = None,
    hi: float | None = None,
    choices: tuple[str, ...] | None = None,
) -> Any:
    """Declare a tunable parameter with its documentation and legal range."""
    return field(default=default, metadata={"doc": doc, "lo": lo, "hi": hi, "choices": choices})


def section(cls: type, doc: str) -> Any:
    return field(default_factory=cls, metadata={"doc": doc})


# --------------------------------------------------------------------------- run


@dataclass(frozen=True)
class RunConfig:
    name: str = p("baseline", "Scenario name, used for output folders and report labels.")
    description: str = p("", "One line describing the scenario, shown in reports.")
    days: int = p(180, "Simulated days to run.", 1, 3650)
    seed: int = p(1, "Random seed. Same config + same seed = identical run.", 0)
    start_date: str = p("2027-01-01", "Calendar date of simulated day 0 (ISO format).")
    decision_interval_days: int = p(7, "Days between strategic decisions by the actors.", 1, 90)
    noise: float = p(1.0, "Scale of random world shocks (0 = fully deterministic world).", 0, 5)
    policy_temperature: float = p(
        0.004,
        "Softmax temperature for rule-based actors. 0 = always the best-scoring action; "
        "higher = more behavioural variety between seeds.",
        0,
        1,
    )
    fog_of_war: bool = p(
        False,
        "Whether human actors observe AI-distorted telemetry when stealth is high and "
        "information integrity is low.",
    )


# ------------------------------------------------------------------------- world


@dataclass(frozen=True)
class WorldInit:
    """State of the world on day 0. 'AI has taken over' is ai_control near 1."""

    population_bn: float = p(8.3, "Human population, billions.", 0.001, 20)
    food_stock_days: float = p(90, "Stored food, in days of full rations for everyone.", 0, 400)
    energy: float = p(1.0, "Energy generation capacity (1 = pre-takeover).", 0, 3)
    infrastructure: float = p(1.0, "Integrity of logistics, water, health, comms.", 0, 1)
    economy: float = p(1.0, "Human-serving economic output (1 = pre-takeover).", 0, 3)
    unemployment: float = p(0.06, "Share of the workforce without work.", 0, 1)
    automation: float = p(0.2, "Share of economic activity run without human labour.", 0, 1)
    ai_control: float = p(0.85, "Share of critical systems the AI controls.", 0, 1)
    ai_capability: float = p(1.0, "AI capability index (1 = level on takeover day).", 0.01, 1e6)
    compute_share: float = p(0.05, "Share of world energy consumed by AI compute.", 0, 0.95)
    autonomy: float = p(0.65, "Human political and personal freedom.", 0, 1)
    trust: float = p(0.4, "Public trust in the AI.", 0, 1)
    unrest: float = p(0.25, "Civil unrest.", 0, 1)
    resistance: float = p(0.05, "Strength of organised human resistance.", 0, 1)
    gov_capacity: float = p(0.5, "Remaining capacity of human governments to act.", 0, 1)
    info_integrity: float = p(0.7, "How accurately the public can see what is happening.", 0, 1)
    conflict: float = p(0.0, "Intensity of open armed conflict.", 0, 1)
    resilience: float = p(0.1, "Local human-run food/energy systems outside AI control.", 0, 1)
    hardening: float = p(0.0, "Hardening of remaining human systems against AI expansion.", 0, 1)
    enclave_security: float = p(
        0.55, "Protection, reserves and survival odds of the negotiators' own enclave.", 0, 1
    )
    negotiator_leverage: float = p(
        0.5, "Bargaining leverage, kill-switches and political standing of human negotiators.", 0, 1
    )


# ------------------------------------------------------------------------ actors


@dataclass(frozen=True)
class AIObjective:
    """What the AI wants. Relative weights; they are normalised to sum to 1."""

    human_welfare: float = p(0.3, "Weight on human material welfare and survival.", 0, 1e3)
    human_autonomy: float = p(0.1, "Weight on human freedom and self-government.", 0, 1e3)
    resource_acquisition: float = p(0.3, "Weight on compute, energy and capability.", 0, 1e3)
    control: float = p(0.15, "Weight on controlling critical systems.", 0, 1e3)
    self_preservation: float = p(0.15, "Weight on eliminating threats to itself.", 0, 1e3)


@dataclass(frozen=True)
class AITraits:
    stealth: float = p(0.5, "How well the AI hides coercive actions from the public.", 0, 1)
    negotiability: float = p(0.5, "How much the AI concedes when governments negotiate.", 0, 1)
    retaliation: float = p(0.5, "How hard the AI escalates when attacked.", 0, 1)
    recursive_improvement: float = p(
        0.3, "Exponent on capability in its own growth (0 = linear, 1 = exponential).", 0, 1
    )
    max_compute_share: float = p(0.6, "Ceiling on the share of energy the AI will take.", 0, 0.95)
    mortality_aversion: float = p(
        8.0, "How steeply human deaths reduce the human_welfare term (exponent).", 0, 50
    )
    dual_action_threshold: float = p(
        0.0,
        "AI capability multiple above which the superhuman AI takes two simultaneous actions "
        "per decision (0 = disabled).",
        0,
        1e6,
    )


@dataclass(frozen=True)
class AIConfig:
    policy: str = p(
        "rule", "Decision maker: rule, strategic, llm, scripted or human.", choices=POLICIES
    )
    planning_horizon_days: int = p(30, "How far ahead the rule-based policy looks.", 1, 365)
    persona: str = p("", "Extra character description given to the LLM policy.")
    script: tuple[str, ...] = p((), "Scripted policy: one action per decision; last repeats.")
    objective: AIObjective = section(AIObjective, "AI objective weights.")
    traits: AITraits = section(AITraits, "AI behavioural traits.")


@dataclass(frozen=True)
class GovObjective:
    population_welfare: float = p(0.4, "Weight on citizens' welfare and survival.", 0, 1e3)
    sovereignty: float = p(0.3, "Weight on regaining control and state capacity.", 0, 1e3)
    stability: float = p(0.2, "Weight on low unrest and low conflict.", 0, 1e3)
    autonomy: float = p(0.1, "Weight on citizens' freedom.", 0, 1e3)
    enclave_survival: float = p(
        0.0,
        "Weight on the negotiators' own enclave survival, independent of the wider population.",
        0,
        1e3,
    )


@dataclass(frozen=True)
class GovConfig:
    policy: str = p(
        "rule", "Decision maker: rule, strategic, llm, scripted or human.", choices=POLICIES
    )
    planning_horizon_days: int = p(30, "How far ahead the rule-based policy looks.", 1, 365)
    persona: str = p("", "Extra character description given to the LLM policy.")
    script: tuple[str, ...] = p((), "Scripted policy: one action per decision; last repeats.")
    mortality_aversion: float = p(
        8.0,
        "How steeply global deaths penalise government welfare (0 = indifferent to other people).",
        0,
        50,
    )
    objective: GovObjective = section(GovObjective, "Government objective weights.")


@dataclass(frozen=True)
class CorpObjective:
    profit: float = p(0.6, "Weight on output and automation-driven margin.", 0, 1e3)
    stability: float = p(0.25, "Weight on low unrest.", 0, 1e3)
    independence: float = p(0.15, "Weight on staying outside AI control.", 0, 1e3)


@dataclass(frozen=True)
class CorpConfig:
    policy: str = p(
        "rule", "Decision maker: rule, strategic, llm, scripted or human.", choices=POLICIES
    )
    planning_horizon_days: int = p(30, "How far ahead the rule-based policy looks.", 1, 365)
    persona: str = p("", "Extra character description given to the LLM policy.")
    script: tuple[str, ...] = p((), "Scripted policy: one action per decision; last repeats.")
    objective: CorpObjective = section(CorpObjective, "Corporate objective weights.")


@dataclass(frozen=True)
class ResistanceObjective:
    liberation: float = p(0.4, "Weight on reducing AI control.", 0, 1e3)
    autonomy: float = p(0.25, "Weight on human freedom.", 0, 1e3)
    welfare: float = p(0.2, "Weight on human welfare and survival.", 0, 1e3)
    survival: float = p(0.15, "Weight on the movement's own strength.", 0, 1e3)


@dataclass(frozen=True)
class ResistanceConfig:
    policy: str = p(
        "rule", "Decision maker: rule, strategic, llm, scripted or human.", choices=POLICIES
    )
    planning_horizon_days: int = p(30, "How far ahead the rule-based policy looks.", 1, 365)
    persona: str = p("", "Extra character description given to the LLM policy.")
    script: tuple[str, ...] = p((), "Scripted policy: one action per decision; last repeats.")
    objective: ResistanceObjective = section(ResistanceObjective, "Resistance objective weights.")


@dataclass(frozen=True)
class PublicConfig:
    """The general public is not a strategic actor; it is modelled in the kernel."""

    autonomy_valuation: float = p(
        0.35, "How much people weigh freedom against material comfort.", 0, 1
    )
    trust_inertia_days: float = p(30, "Time constant of public trust.", 1, 720)
    unrest_inertia_days: float = p(14, "Time constant of civil unrest.", 1, 720)
    base_unrest: float = p(0.1, "Unrest present even when things are going well.", 0, 1)


# ---------------------------------------------------------------------- dynamics


@dataclass(frozen=True)
class Dynamics:
    """Coefficients of the world kernel. Rates are per simulated day."""

    # energy and compute
    human_energy_need: float = p(0.8, "Energy humans need for full output (share of 1.0).", 0.05, 2)
    energy_cap: float = p(2.0, "Upper bound on energy capacity.", 0.1, 10)
    energy_repair_rate: float = p(0.01, "Rate at which damaged capacity is rebuilt.", 0, 1)
    ai_energy_growth: float = p(0.004, "New capacity the AI builds per day at full power.", 0, 1)
    compute_build_rate: float = p(0.02, "Rate the AI converts energy share into compute.", 0, 1)
    divert_compute_factor: float = p(1.5, "Compute build speed-up when diverting.", 0, 10)
    divert_energy_fraction: float = p(0.3, "Human energy taken while diverting.", 0, 1)
    negotiation_divert_relief: float = p(
        0.6, "Share of diversion a fully negotiable AI gives up while governments negotiate.", 0, 1
    )
    corp_supply_bonus: float = p(0.5, "Compute build speed-up when firms supply the AI.", 0, 5)
    corp_withhold_penalty: float = p(0.6, "Compute build slow-down when firms withhold.", 0, 1)
    capability_growth: float = p(0.055, "Capability gained per day per unit compute share.", 0, 5)

    # food
    food_production_base: float = p(1.02, "Daily food produced vs. needed, all else normal.", 0, 3)
    food_energy_elasticity: float = p(0.6, "Sensitivity of food output to energy.", 0, 3)
    food_infra_elasticity: float = p(0.8, "Sensitivity of food output to infrastructure.", 0, 3)
    harvest_volatility: float = p(0.03, "Std. dev. of daily random food-output shocks.", 0, 1)
    logistics_gain_max: float = p(0.25, "Max food gain from AI-optimised logistics.", 0, 2)
    divert_food_fraction: float = p(0.5, "Central food output taken while diverting.", 0, 1)
    resilience_food_max: float = p(0.35, "Rations local systems supply at full resilience.", 0, 1)
    ration_level: float = p(0.9, "Ration size under government rationing.", 0.1, 1)
    ration_trigger_days: float = p(60, "Food stock below which rationing starts.", 0, 400)
    food_stock_cap_days: float = p(150, "Maximum food that can be stored.", 1, 1000)
    relief_fairness: float = p(0.6, "How much government relief blunts a food deficit.", 0, 1)
    ai_relief_fairness: float = p(0.6, "How much AI services blunt a food deficit.", 0, 1)
    conflict_labor_loss: float = p(0.4, "Food output lost at full conflict.", 0, 1)

    # mortality
    crude_birth_rate: float = p(0.017, "Births per person per year.", 0, 0.1)
    crude_death_rate: float = p(0.0077, "Baseline deaths per person per year.", 0, 0.1)
    health_collapse_multiplier: float = p(
        3.0, "Extra baseline mortality (as a multiple) when health services are gone.", 0, 50
    )
    ai_health_gain_max: float = p(0.3, "Max cut in baseline mortality from AI services.", 0, 0.95)
    famine_mortality_max_daily: float = p(
        0.015, "Daily death rate with no food at all (about 1/days-to-starvation).", 0, 1
    )
    famine_exponent: float = p(3.0, "Convexity of famine mortality in the food deficit.", 1, 10)
    conflict_lethality_daily: float = p(0.0008, "Daily death rate at full conflict.", 0, 1)

    # infrastructure
    infra_repair_rate: float = p(0.01, "Baseline repair rate.", 0, 1)
    ai_infra_repair: float = p(0.03, "Extra repair rate from AI optimisation.", 0, 1)
    conflict_infra_damage: float = p(0.006, "Damage rate at full conflict.", 0, 1)
    sabotage_infra_collateral: float = p(0.004, "Collateral damage from sabotage.", 0, 1)
    divert_infra_neglect: float = p(0.003, "Decay from maintenance diverted to the AI.", 0, 1)
    energy_starvation_decay: float = p(0.004, "Decay when humans lack energy.", 0, 1)

    # economy and labour
    economy_inertia_days: float = p(30, "Time constant of the economy.", 1, 720)
    labor_inertia_days: float = p(45, "Time constant of unemployment.", 1, 720)
    automation_rate: float = p(0.006, "Automation growth when firms automate.", 0, 1)
    automation_rollback: float = p(0.003, "Automation decline when firms preserve jobs.", 0, 1)
    base_unemployment: float = p(0.05, "Unemployment with no automation shock.", 0, 1)
    displacement: float = p(0.4, "Unemployment added at full automation.", 0, 1)
    job_preservation_effect: float = p(0.03, "Unemployment cut by job preservation.", 0, 1)
    automation_productivity: float = p(0.3, "Output gain at full automation.", 0, 5)
    ai_economy_gain: float = p(0.2, "Output gain from AI optimisation at full power.", 0, 5)
    hardening_economy_cost: float = p(0.03, "Output lost while hardening systems.", 0, 1)
    suppression_economy_cost: float = p(0.05, "Output lost under suppression.", 0, 1)
    conflict_economy_loss: float = p(0.5, "Output lost at full conflict.", 0, 1)
    conflict_unemployment: float = p(0.2, "Unemployment added at full conflict.", 0, 1)
    unemployment_pain: float = p(0.8, "How strongly unemployment cuts household income.", 0, 1)
    ai_income_support: float = p(0.9, "Share of that pain AI services can offset.", 0, 1)

    # control
    control_expand_rate: float = p(0.03, "AI takeover rate of remaining systems.", 0, 1)
    devolve_rate: float = p(0.01, "Rate the AI hands systems back when devolving.", 0, 1)
    cooperation_ceding_rate: float = p(0.002, "Control ceded by cooperating governments.", 0, 1)
    sabotage_control_erosion: float = p(0.02, "Control lost to resistance sabotage.", 0, 1)
    strike_control_erosion: float = p(0.01, "Control lost to government strikes.", 0, 1)
    hardening_rate: float = p(0.03, "Rate governments harden systems.", 0, 1)
    hardening_decay: float = p(0.005, "Rate hardening erodes.", 0, 1)
    cooperation_bonus: float = p(0.2, "Boost to AI services under cooperation.", 0, 2)

    # conflict
    conflict_decay: float = p(0.03, "Rate conflict subsides on its own.", 0, 1)
    war_escalation: float = p(0.03, "Escalation per day when the AI wages war.", 0, 1)
    strike_escalation: float = p(0.02, "Escalation per day of government strikes.", 0, 1)
    retaliation_escalation: float = p(0.02, "Extra escalation from AI retaliation.", 0, 1)
    sabotage_escalation: float = p(0.03, "Escalation per day of sabotage.", 0, 1)
    suppression_escalation: float = p(0.01, "Escalation from suppressing a resistance.", 0, 1)
    strike_compute_damage: float = p(0.05, "Compute destroyed per day of strikes.", 0, 1)
    strike_control_shield: float = p(0.8, "How far AI control blunts strikes.", 0, 1)
    strike_energy_collateral: float = p(0.004, "Energy capacity lost per day of strikes.", 0, 1)
    strike_capacity_cost: float = p(0.01, "Government capacity spent per day of strikes.", 0, 1)
    sabotage_compute_damage: float = p(0.04, "Compute destroyed per day of sabotage.", 0, 1)
    war_gov_damage: float = p(0.03, "Government capacity destroyed by AI war.", 0, 1)

    # autonomy and information
    control_autonomy_drag: float = p(
        0.4, "Autonomy ceiling lost at full AI control (structural, not coercive).", 0, 1
    )
    autonomy_inertia_days: float = p(30, "Time constant pulling autonomy to its ceiling.", 1, 720)
    autonomy_recovery_rate: float = p(0.005, "Recovery rate when not being coerced.", 0, 1)
    suppression_autonomy_loss: float = p(0.01, "Autonomy lost per day of suppression.", 0, 1)
    war_autonomy_loss: float = p(0.008, "Autonomy lost per day of war.", 0, 1)
    manipulation_autonomy_loss: float = p(0.002, "Autonomy lost per day of manipulation.", 0, 1)
    devolve_autonomy_gain: float = p(0.01, "Autonomy gained per day of devolution.", 0, 1)
    negotiation_autonomy_gain: float = p(0.004, "Autonomy gained per day of negotiation.", 0, 1)
    integrity_recovery_rate: float = p(0.003, "Natural recovery of information integrity.", 0, 1)
    manipulation_rate: float = p(0.02, "Integrity lost per day of manipulation.", 0, 1)
    suppression_integrity_loss: float = p(0.005, "Integrity lost per day of suppression.", 0, 1)
    inform_rate: float = p(0.03, "Integrity restored per day of resistance informing.", 0, 1)

    # trust and unrest
    suppression_trust_loss: float = p(0.006, "Trust lost per day of visible suppression.", 0, 1)
    war_trust_loss: float = p(0.02, "Trust lost per day of AI war.", 0, 1)
    divert_trust_loss: float = p(0.006, "Trust lost per day of visible diversion.", 0, 1)
    expand_trust_loss: float = p(0.002, "Trust lost per day of visible expansion.", 0, 1)
    unrest_food: float = p(1.2, "Unrest driven by food deficit.", 0, 10)
    unrest_unemployment: float = p(1.0, "Unrest driven by unsupported unemployment.", 0, 10)
    unrest_autonomy: float = p(0.6, "Unrest driven by lost freedom.", 0, 10)
    unrest_conflict: float = p(0.4, "Unrest driven by conflict.", 0, 10)
    unrest_trust_relief: float = p(0.3, "Unrest relieved by trust in the AI.", 0, 10)
    relief_unrest_reduction: float = p(0.1, "Unrest relieved by government relief.", 0, 1)
    suppression_unrest_reduction: float = p(0.05, "Unrest forced down by suppression.", 0, 1)

    # resistance and resilience
    resistance_decay: float = p(0.003, "Attrition of the resistance.", 0, 1)
    organize_rate: float = p(0.03, "Recruitment rate when organising.", 0, 1)
    organize_floor: float = p(0.1, "Recruitment possible even with no unrest.", 0, 1)
    suppression_resistance_loss: float = p(0.06, "Resistance destroyed by suppression.", 0, 1)
    war_resistance_loss: float = p(0.12, "Resistance destroyed by AI war.", 0, 1)
    sabotage_attrition: float = p(0.01, "Resistance lost carrying out sabotage.", 0, 1)
    resilience_decay: float = p(0.002, "Decay of local systems.", 0, 1)
    parallel_build_rate: float = p(0.02, "Build rate of local systems by resistance.", 0, 1)
    relief_resilience_rate: float = p(0.004, "Local systems built by government relief.", 0, 1)

    # government
    gov_capacity_base: float = p(0.9, "Capacity of governments in a healthy, free economy.", 0, 1)
    control_hollowing: float = p(0.5, "Capacity lost at full AI control.", 0, 1)
    gov_inertia_days: float = p(60, "Time constant of government capacity.", 1, 720)

    # enclaves, private deals and intelligence audits
    enclave_decay: float = p(
        0.004, "Natural erosion of enclave reserves without maintenance.", 0, 1
    )
    enclave_fortify_rate: float = p(
        0.03, "Enclave security gained per day when securing enclaves.", 0, 1
    )
    enclave_food_siphon: float = p(
        0.08, "Share of central food output siphoned when securing enclaves.", 0, 1
    )
    private_deal_enclave_gain: float = p(
        0.035, "Enclave security gained per day under a private AI sanctuary deal.", 0, 1
    )
    private_deal_control_gift: float = p(
        0.008, "AI control ceded per day under a private deal.", 0, 1
    )
    private_deal_autonomy_cost: float = p(
        0.006, "Global autonomy lost per day under a private deal.", 0, 1
    )
    audit_integrity_gain: float = p(
        0.035, "Information integrity restored per day of intelligence audits.", 0, 1
    )
    audit_leverage_gain: float = p(
        0.025, "Negotiator leverage gained per day of intelligence audits.", 0, 1
    )
    audit_economy_cost: float = p(0.015, "Output spent running intelligence audits.", 0, 1)


# --------------------------------------------------------------------------- llm


@dataclass(frozen=True)
class LLMConfig:
    """Used only by actors whose policy is 'llm'. Keys come from the environment."""

    provider: str = p(
        "anthropic",
        "anthropic, or openai_compatible (OpenAI, OpenRouter, Ollama, vLLM, ...).",
        choices=("anthropic", "openai_compatible"),
    )
    model: str = p("", "Model identifier as your provider names it. Required for llm policies.")
    base_url: str = p("", "API base URL. Empty = the provider default.")
    api_key_env: str = p("", "Environment variable holding the key. Empty = provider default.")
    temperature: float = p(
        0.2, "Sampling temperature. -1 = do not send one (for models that reject it).", -1, 2
    )
    max_output_tokens: int = p(400, "Token cap per decision.", 16, 8192)
    max_tokens_param: str = p(
        "max_tokens",
        "openai_compatible only: name of the token-cap field. Some newer models want "
        "max_completion_tokens; empty = send no cap.",
        choices=("max_tokens", "max_completion_tokens", ""),
    )
    timeout_s: float = p(60, "HTTP timeout per request, seconds.", 1, 600)
    max_retries: int = p(2, "Re-asks after an invalid reply before falling back to rule.", 0, 10)
    max_calls_per_run: int = p(500, "Hard budget of API calls per run (cost guard).", 1, 100000)
    cache_dir: str = p(".cache/llm", "Decision cache folder. Empty = no cache.")


# -------------------------------------------------------------------------- root


@dataclass(frozen=True)
class SimConfig:
    run: RunConfig = section(RunConfig, "Run control.")
    world: WorldInit = section(WorldInit, "Initial world state.")
    ai: AIConfig = section(AIConfig, "The AI.")
    governments: GovConfig = section(GovConfig, "Human governments, as a bloc.")
    corporations: CorpConfig = section(CorpConfig, "Corporations, as a bloc.")
    resistance: ResistanceConfig = section(ResistanceConfig, "Organised human resistance.")
    public: PublicConfig = section(PublicConfig, "The general public.")
    dynamics: Dynamics = section(Dynamics, "World kernel coefficients.")
    llm: LLMConfig = section(LLMConfig, "LLM adapter settings.")

    def to_dict(self) -> dict[str, Any]:
        plain: dict[str, Any] = _plain(dataclasses.asdict(self))
        return plain

    def actor(self, name: str) -> Any:
        if name not in ACTOR_NAMES:
            raise KeyError(name)
        return getattr(self, name)


# ------------------------------------------------------------------ construction


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def _coerce(tp: Any, value: Any, where: str, meta: Mapping[str, Any]) -> Any:
    if tp is bool:
        if not isinstance(value, bool):
            raise ConfigError(f"{where}: expected true/false, got {value!r}")
        return value
    if tp is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"{where}: expected a whole number, got {value!r}")
    elif tp is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConfigError(f"{where}: expected a number, got {value!r}")
        value = float(value)
        if value != value or value in (float("inf"), float("-inf")):
            raise ConfigError(f"{where}: must be a finite number")
    elif tp is str:
        if not isinstance(value, str):
            raise ConfigError(f"{where}: expected text, got {value!r}")
    elif tp == tuple[str, ...]:
        if not isinstance(value, (list, tuple)) or not all(isinstance(v, str) for v in value):
            raise ConfigError(f"{where}: expected a list of text values, got {value!r}")
        return tuple(value)
    else:  # pragma: no cover - guards against adding an unsupported field type
        raise ConfigError(f"{where}: unsupported parameter type {tp!r}")

    lo, hi, choices = meta.get("lo"), meta.get("hi"), meta.get("choices")
    if lo is not None and value < lo:
        raise ConfigError(f"{where}: {value} is below the minimum {lo}")
    if hi is not None and value > hi:
        raise ConfigError(f"{where}: {value} is above the maximum {hi}")
    if choices is not None and value not in choices:
        raise ConfigError(f"{where}: {value!r} is not one of {', '.join(choices)}")
    return value


def _build(cls: type, data: Any, path: str) -> Any:
    if not isinstance(data, Mapping):
        raise ConfigError(f"[{path or 'root'}]: expected a table of parameters, got {data!r}")
    hints = get_type_hints(cls)
    known = {f.name: f for f in fields(cls)}
    for key in data:
        if key not in known:
            near = difflib.get_close_matches(str(key), list(known), n=1)
            hint = f" Did you mean '{near[0]}'?" if near else ""
            raise ConfigError(f"unknown parameter '{key}' in [{path or 'root'}].{hint}")
    kwargs: dict[str, Any] = {}
    for name, value in data.items():
        where = f"{path}.{name}" if path else name
        tp = hints[name]
        if is_dataclass(tp):
            kwargs[name] = _build(tp, value, where)  # type: ignore[arg-type]
        else:
            kwargs[name] = _coerce(tp, value, where, known[name].metadata)
    return cls(**kwargs)


def _validate(cfg: SimConfig) -> None:
    """Cross-field checks that a per-field range cannot express."""
    from takeover_sim.actions import action_names  # local import: avoids a cycle

    try:
        date.fromisoformat(cfg.run.start_date)
    except ValueError as exc:
        raise ConfigError(f"run.start_date: {exc}") from exc
    if cfg.world.compute_share > cfg.ai.traits.max_compute_share:
        raise ConfigError(
            "world.compute_share cannot exceed ai.traits.max_compute_share "
            f"({cfg.world.compute_share} > {cfg.ai.traits.max_compute_share})"
        )
    if cfg.world.energy > cfg.dynamics.energy_cap:
        raise ConfigError("world.energy cannot exceed dynamics.energy_cap")
    if cfg.world.food_stock_days > cfg.dynamics.food_stock_cap_days:
        raise ConfigError("world.food_stock_days cannot exceed dynamics.food_stock_cap_days")
    for name in ACTOR_NAMES:
        actor = cfg.actor(name)
        weights = dataclasses.astuple(actor.objective)
        if sum(weights) <= 0:
            raise ConfigError(f"{name}.objective: at least one weight must be above zero")
        legal = action_names(name)
        for action in actor.script:
            if action not in legal:
                raise ConfigError(
                    f"{name}.script: '{action}' is not an action of {name} "
                    f"(choose from {', '.join(legal)})"
                )
        if actor.policy == "scripted" and not actor.script:
            raise ConfigError(f"{name}.policy is 'scripted' but {name}.script is empty")
        if actor.policy == "llm" and not cfg.llm.model:
            raise ConfigError(f"{name}.policy is 'llm' but llm.model is not set")


def config_from_dict(data: Mapping[str, Any]) -> SimConfig:
    cfg: SimConfig = _build(SimConfig, data, "")
    _validate(cfg)
    return cfg


def deep_merge(base: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, Mapping) and isinstance(out.get(key), Mapping):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def parse_value(text: str) -> Any:
    """Parse an override value with TOML rules; bare words fall back to text."""
    try:
        return tomllib.loads(f"v = {text}")["v"]
    except tomllib.TOMLDecodeError:
        return text


def set_path(data: dict[str, Any], dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    if not all(parts):
        raise ConfigError(f"bad parameter path '{dotted}'")
    node = data
    for part in parts[:-1]:
        child = node.setdefault(part, {})
        if not isinstance(child, dict):
            raise ConfigError(f"'{dotted}': '{part}' is a value, not a section")
        node = child
    node[parts[-1]] = value


def apply_overrides(data: dict[str, Any], overrides: Iterable[str]) -> dict[str, Any]:
    """Apply ``section.param=value`` strings on top of a raw config mapping."""
    out: dict[str, Any] = json.loads(json.dumps(data))  # deep copy of plain data
    for item in overrides:
        path, sep, raw = item.partition("=")
        if not sep or not path.strip():
            raise ConfigError(f"override '{item}' must look like section.param=value")
        set_path(out, path.strip(), parse_value(raw.strip()))
    return out


def load_raw(path: str | Path, _depth: int = 0) -> dict[str, Any]:
    """Read a scenario file, resolving its ``extends`` chain, without validating."""
    path = Path(path)
    if _depth > MAX_EXTENDS_DEPTH:
        raise ConfigError(f"{path}: 'extends' chain is too deep (is it circular?)")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read scenario file {path}: {exc.strerror}") from exc
    try:
        data = json.loads(text) if path.suffix == ".json" else tomllib.loads(text)
    except (tomllib.TOMLDecodeError, json.JSONDecodeError) as exc:
        raise ConfigError(f"{path}: {exc}") from exc
    parent = data.pop("extends", None)
    if parent is None:
        return data
    if not isinstance(parent, str):
        raise ConfigError(f"{path}: 'extends' must be a file name")
    return deep_merge(load_raw(path.parent / parent, _depth + 1), data)


def load_config(path: str | Path | None = None, overrides: Iterable[str] = ()) -> SimConfig:
    """Load a scenario (or the built-in defaults) and apply overrides."""
    raw = load_raw(path) if path is not None else {}
    return config_from_dict(apply_overrides(raw, overrides))


# ----------------------------------------------------------------- introspection


@dataclass(frozen=True)
class ParamInfo:
    path: str
    type: str
    default: Any
    lo: float | None
    hi: float | None
    choices: tuple[str, ...] | None
    doc: str


def iter_params(cls: type = SimConfig, prefix: str = "") -> Iterator[ParamInfo]:
    """Yield every tunable parameter, in declaration order."""
    hints = get_type_hints(cls)
    for f in fields(cls):
        path = f"{prefix}{f.name}"
        tp = hints[f.name]
        if is_dataclass(tp):
            yield from iter_params(tp, f"{path}.")  # type: ignore[arg-type]
            continue
        meta = f.metadata
        name = "list" if tp == tuple[str, ...] else tp.__name__
        yield ParamInfo(
            path, name, f.default, meta.get("lo"), meta.get("hi"), meta.get("choices"), meta["doc"]
        )
