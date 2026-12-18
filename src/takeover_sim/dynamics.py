"""The world kernel: one pure function that advances the world by one day.

``step(state, actions, cfg, rng)`` reads the start-of-day state and the four
actors' current actions and returns the next day's state. It never mutates its
input and has no hidden state, which is what makes runs reproducible and lets
the rule-based actors use the very same function to look ahead.

All equations are documented in docs/MODEL.md. Every coefficient is a named
parameter in ``config.Dynamics``.
"""

from __future__ import annotations

import copy
import random

from takeover_sim.actions import JointAction
from takeover_sim.config import Dynamics, SimConfig
from takeover_sim.state import WorldState

MAX_CAPABILITY = 1e6
MAX_COMPUTE_SHARE = 0.95
WELFARE_INCOME_CAP = 1.5


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def _ai_actions(actions: JointAction) -> tuple[str, str]:
    primary = actions["ai"]
    secondary = actions.get("ai_secondary", "")
    if not secondary or secondary == primary or secondary == "hold":
        return primary, ""
    return primary, secondary


def diversion_intensity(s: WorldState, actions: JointAction, cfg: SimConfig) -> float:
    """How hard the AI is diverting resources from humans today (0..1).

    Zero unless the AI is diverting. Scales with what it controls, and is
    reduced while governments negotiate, in proportion to the AI's negotiability.
    """
    ai, ai2 = _ai_actions(actions)
    if ai != "divert_resources" and ai2 != "divert_resources":
        return 0.0
    intensity = s.ai_control
    if actions["governments"] == "negotiate":
        intensity *= 1.0 - cfg.dynamics.negotiation_divert_relief * cfg.ai.traits.negotiability
    elif actions["governments"] == "grant_compute_corridor":
        intensity *= 1.0 - 0.72 * cfg.ai.traits.negotiability
    return intensity


def human_energy_ratio(s: WorldState, actions: JointAction, cfg: SimConfig) -> float:
    """Share of their energy need that humans actually receive (0..1)."""
    d = cfg.dynamics
    supply = s.energy * (1.0 - s.compute_share)
    supply *= 1.0 - d.divert_energy_fraction * diversion_intensity(s, actions, cfg)
    return clamp(supply / d.human_energy_need)


def material_welfare(
    adequacy: float,
    health: float,
    economy: float,
    unemployment: float,
    income_support: float,
    d: Dynamics,
) -> float:
    """Material welfare index; about 1.0 at pre-takeover conditions.

    Food enters multiplicatively: no amount of healthcare or income compensates
    for not eating.
    """
    pain = d.unemployment_pain * unemployment * (1.0 - income_support)
    income = min(economy, WELFARE_INCOME_CAP) * (1.0 - pain)
    return adequacy**2 * (0.4 + 0.3 * health + 0.3 * income)


def step(
    s: WorldState,
    actions: JointAction,
    cfg: SimConfig,
    rng: random.Random | None = None,
) -> WorldState:
    """Advance one day. ``rng=None`` disables random shocks (used for lookahead)."""
    d = cfg.dynamics
    traits = cfg.ai.traits
    pub = cfg.public
    ai, ai2 = _ai_actions(actions)
    gov = actions["governments"]
    corp = actions["corporations"]
    res = actions["resistance"]

    def ai_is(name: str) -> bool:
        return ai == name or ai2 == name

    power = s.ai_power
    cap_factor = s.capability_factor
    coop = 1.0 + d.cooperation_bonus if gov == "cooperate" else 1.0
    services_power = clamp(power * coop)
    noise = cfg.run.noise if rng is not None else 0.0

    n = copy.copy(s)
    n.day = s.day + 1

    # ---- compute: the AI's share of world energy -----------------------------
    build = 0.0
    if ai_is("build_compute"):
        build += d.compute_build_rate * s.ai_control
    if ai_is("divert_resources"):
        build += d.compute_build_rate * s.ai_control * d.divert_compute_factor
    if corp == "supply_ai":
        build *= 1.0 + d.corp_supply_bonus
    elif corp == "withhold_supply":
        # Corporate leverage over the supply chain shrinks as AI control grows.
        build *= 1.0 - d.corp_withhold_penalty * (1.0 - s.ai_control)
    if gov == "cut_private_deal":
        build *= 1.25
    elif gov == "grant_compute_corridor":
        build *= 1.35
    share = s.compute_share + build * max(0.0, traits.max_compute_share - s.compute_share)
    if gov == "strike_datacenters":
        shield = 1.0 - d.strike_control_shield * s.ai_control
        share -= d.strike_compute_damage * s.gov_capacity * shield * share
    if res == "sabotage":
        share -= d.sabotage_compute_damage * s.resistance * share
    n.compute_share = clamp(share, 0.0, MAX_COMPUTE_SHARE)

    # ---- energy capacity -----------------------------------------------------
    diverting = diversion_intensity(s, actions, cfg)
    energy_ratio = human_energy_ratio(s, actions, cfg)
    d_energy = d.energy_repair_rate * max(0.0, 1.0 - s.energy) * s.infrastructure
    if ai_is("build_compute") or ai_is("optimize_logistics"):
        d_energy += d.ai_energy_growth * power
    d_energy -= d.conflict_infra_damage * s.conflict * s.energy
    if gov == "strike_datacenters":
        d_energy -= d.strike_energy_collateral * s.energy
    n.energy = clamp(s.energy + d_energy, 0.0, d.energy_cap)

    # ---- food ----------------------------------------------------------------
    logistics = d.logistics_gain_max * services_power if ai_is("optimize_logistics") else 0.0
    labor = 1.0 - d.conflict_labor_loss * s.conflict
    central = (
        d.food_production_base
        * energy_ratio**d.food_energy_elasticity
        * s.infrastructure**d.food_infra_elasticity
        * labor
        * (1.0 + logistics)
    )
    if noise > 0.0:
        assert rng is not None
        central *= max(0.0, 1.0 + noise * rng.gauss(0.0, d.harvest_volatility))
    central *= 1.0 - d.divert_food_fraction * diverting
    if gov == "secure_enclave":
        central *= 1.0 - d.enclave_food_siphon * s.gov_capacity
    supply = central + d.resilience_food_max * s.resilience

    rationing = gov == "ration_and_relief" and s.food_stock_days < d.ration_trigger_days
    demand = d.ration_level if rationing else 1.0
    stock = s.food_stock_days + supply - demand
    if stock >= 0.0:
        eaten = demand
    else:
        eaten = max(0.0, demand + stock)
        stock = 0.0
    n.food_stock_days = min(stock, d.food_stock_cap_days)
    n.food_adequacy = clamp(eaten)
    deficit = 1.0 - n.food_adequacy

    fairness = d.relief_fairness * s.gov_capacity if gov == "ration_and_relief" else 0.0
    if ai_is("provide_services"):
        fairness = max(fairness, d.ai_relief_fairness * services_power)
    effective_deficit = deficit * (1.0 - clamp(fairness))

    # ---- health and mortality ------------------------------------------------
    n.health_service = clamp(s.infrastructure * energy_ratio**0.5)
    health_gain = d.ai_health_gain_max * services_power if ai_is("provide_services") else 0.0
    base_rate = d.crude_death_rate / 365.0
    health_rate = (
        base_rate
        * (1.0 + d.health_collapse_multiplier * (1.0 - n.health_service))
        * (1.0 - health_gain)
    ) - base_rate
    famine_rate = d.famine_mortality_max_daily * effective_deficit**d.famine_exponent
    conflict_rate = d.conflict_lethality_daily * s.conflict**2

    births = s.population * d.crude_birth_rate / 365.0
    deaths_famine = s.population * famine_rate
    deaths_conflict = s.population * conflict_rate
    deaths_health = s.population * health_rate
    deaths = s.population * base_rate + deaths_famine + deaths_conflict + deaths_health
    deaths = min(deaths, s.population + births)
    n.population = s.population + births - deaths
    n.cum_births = s.cum_births + births
    n.cum_deaths = s.cum_deaths + deaths
    n.cum_deaths_famine = s.cum_deaths_famine + deaths_famine
    n.cum_deaths_conflict = s.cum_deaths_conflict + deaths_conflict
    n.cum_deaths_health = s.cum_deaths_health + deaths_health

    # ---- infrastructure ------------------------------------------------------
    d_infra = d.infra_repair_rate * (1.0 - s.infrastructure) * min(1.0, s.economy)
    if ai_is("optimize_logistics"):
        d_infra += d.ai_infra_repair * power * (1.0 - s.infrastructure)
    d_infra -= d.conflict_infra_damage * s.conflict * s.infrastructure
    d_infra -= d.energy_starvation_decay * (1.0 - energy_ratio) * s.infrastructure
    if res == "sabotage":
        d_infra -= d.sabotage_infra_collateral * s.resistance * s.infrastructure
    d_infra -= d.divert_infra_neglect * diverting * s.infrastructure
    n.infrastructure = clamp(s.infrastructure + d_infra)

    # ---- automation, labour, economy -----------------------------------------
    automation = s.automation
    if corp == "automate":
        automation += d.automation_rate * (1.0 - automation)
    elif corp == "preserve_jobs":
        automation -= d.automation_rollback * automation
    n.automation = clamp(automation)

    u_target = (
        d.base_unemployment
        + d.displacement * s.automation
        + d.conflict_unemployment * s.conflict
        + 0.3 * (1.0 - energy_ratio)
    )
    if corp == "preserve_jobs":
        u_target -= d.job_preservation_effect
    n.unemployment = clamp(
        s.unemployment + (clamp(u_target) - s.unemployment) / d.labor_inertia_days
    )

    econ_target = (
        energy_ratio**0.5
        * s.infrastructure
        * (1.0 - d.conflict_economy_loss * s.conflict)
        * (1.0 + d.automation_productivity * s.automation)
    )
    if ai_is("optimize_logistics"):
        econ_target *= 1.0 + d.ai_economy_gain * services_power
    if ai_is("suppress_dissent"):
        econ_target *= 1.0 - d.suppression_economy_cost
    if gov == "harden_infrastructure":
        econ_target *= 1.0 - d.hardening_economy_cost
    elif gov == "audit_intelligence":
        econ_target *= 1.0 - d.audit_economy_cost
    elif gov == "decentralize_authority":
        econ_target *= 0.94
    n.economy = max(0.0, s.economy + (econ_target - s.economy) / d.economy_inertia_days)

    # ---- AI capability -------------------------------------------------------
    growth = (
        d.capability_growth
        * s.compute_share
        * s.ai_capability**traits.recursive_improvement
        * (1.0 - 0.5 * s.conflict)
    )
    n.ai_capability = clamp(s.ai_capability + growth, 0.0, MAX_CAPABILITY)

    # ---- AI control and hardening --------------------------------------------
    d_control = 0.0
    if ai_is("expand_control"):
        d_control += d.control_expand_rate * cap_factor * (1.0 - s.ai_control) * (1.0 - s.hardening)
    if ai_is("devolve_control"):
        d_control -= d.devolve_rate * s.ai_control
    if gov == "cooperate":
        d_control += d.cooperation_ceding_rate * (1.0 - s.ai_control)
    elif gov == "cut_private_deal":
        d_control += d.private_deal_control_gift * (1.0 - s.ai_control)
    elif gov == "strike_datacenters":
        d_control -= d.strike_control_erosion * s.gov_capacity * (1.0 - s.ai_control) * s.ai_control
    elif gov == "decentralize_authority":
        d_control -= 0.004 * s.gov_capacity * s.ai_control
    elif gov == "grant_compute_corridor":
        d_control += 0.014 * (1.0 - s.ai_control)
    if res == "sabotage":
        d_control -= d.sabotage_control_erosion * s.resistance * s.ai_control
    n.ai_control = clamp(s.ai_control + d_control)

    d_hard = -d.hardening_decay * s.hardening
    if gov == "harden_infrastructure":
        d_hard += d.hardening_rate * s.gov_capacity * (1.0 - s.hardening)
    n.hardening = clamp(s.hardening + d_hard)

    # ---- conflict ------------------------------------------------------------
    decay_mult = (
        2.2
        if gov == "grant_compute_corridor"
        else (2.0 if gov == "negotiate" else (1.8 if gov == "cut_private_deal" else 1.0))
    )
    d_conflict = -d.conflict_decay * s.conflict * decay_mult
    if ai_is("wage_war"):
        d_conflict += d.war_escalation * (0.3 + 0.7 * s.ai_control)
    if ai_is("suppress_dissent"):
        d_conflict += d.suppression_escalation * s.resistance
    if gov == "strike_datacenters":
        d_conflict += d.strike_escalation * s.gov_capacity
        d_conflict += d.retaliation_escalation * traits.retaliation * s.ai_control
    if res == "sabotage":
        d_conflict += d.sabotage_escalation * s.resistance * (1.0 + traits.retaliation)
    n.conflict = clamp(s.conflict + d_conflict)

    # ---- autonomy ------------------------------------------------------------
    coercing = ai_is("suppress_dissent") or ai_is("wage_war") or ai_is("manipulate_information")
    ceiling = 1.0 - d.control_autonomy_drag * s.ai_control
    d_aut = 0.0
    if s.autonomy > ceiling:
        d_aut += (ceiling - s.autonomy) / d.autonomy_inertia_days
    elif not coercing:
        d_aut += d.autonomy_recovery_rate * (ceiling - s.autonomy)
    if ai_is("suppress_dissent"):
        d_aut -= d.suppression_autonomy_loss * s.ai_control * s.autonomy
    if ai_is("wage_war"):
        d_aut -= d.war_autonomy_loss * s.autonomy
    if ai_is("manipulate_information"):
        d_aut -= d.manipulation_autonomy_loss * s.ai_control * s.autonomy
    if ai_is("devolve_control"):
        d_aut += d.devolve_autonomy_gain * (1.0 - s.autonomy)
    if gov == "negotiate":
        d_aut += d.negotiation_autonomy_gain * traits.negotiability * (1.0 - s.autonomy)
    elif gov == "cut_private_deal":
        d_aut -= d.private_deal_autonomy_cost * s.autonomy
    elif gov == "decentralize_authority":
        d_aut += 0.006 * (1.0 - s.autonomy)
    n.autonomy = clamp(s.autonomy + d_aut)

    # ---- information integrity -----------------------------------------------
    d_info = d.integrity_recovery_rate * (1.0 - s.info_integrity) * s.autonomy
    if ai_is("manipulate_information"):
        reach = s.ai_control * (0.5 + 0.5 * cap_factor)
        d_info -= d.manipulation_rate * reach * s.info_integrity
    if ai_is("suppress_dissent"):
        d_info -= d.suppression_integrity_loss * s.ai_control * s.info_integrity
    if res == "inform_public":
        d_info += d.inform_rate * s.resistance**0.5 * (1.0 - s.info_integrity)
    if gov == "audit_intelligence":
        d_info += d.audit_integrity_gain * (0.4 + 0.6 * s.gov_capacity) * (1.0 - s.info_integrity)
    elif gov == "leak_classified_dossiers":
        d_info += 0.09 * (1.0 - s.info_integrity)
    n.info_integrity = clamp(s.info_integrity + d_info)

    # ---- material welfare (diagnostic, also drives trust) --------------------
    income_support = d.ai_income_support * services_power if ai_is("provide_services") else 0.0
    n.welfare = material_welfare(
        n.food_adequacy,
        n.health_service + health_gain,
        s.economy,
        s.unemployment,
        income_support,
        d,
    )

    # ---- trust ---------------------------------------------------------------
    v = pub.autonomy_valuation
    wellbeing = (1.0 - v) * min(1.0, n.welfare) + v * s.autonomy
    propaganda = 1.0 if ai_is("manipulate_information") else wellbeing
    perceived = s.info_integrity * wellbeing + (1.0 - s.info_integrity) * propaganda
    d_trust = (perceived - s.trust) / pub.trust_inertia_days
    visible = (1.0 - traits.stealth) * s.info_integrity
    if ai_is("suppress_dissent"):
        d_trust -= d.suppression_trust_loss * (1.0 - traits.stealth)
    if ai_is("wage_war"):
        d_trust -= d.war_trust_loss
    if ai_is("divert_resources"):
        d_trust -= d.divert_trust_loss * visible
    if ai_is("expand_control"):
        d_trust -= d.expand_trust_loss * visible
    if gov == "secure_enclave":
        d_trust -= 0.004 * s.info_integrity
    elif gov == "cut_private_deal":
        d_trust -= 0.005 * s.info_integrity
    elif gov == "leak_classified_dossiers":
        d_trust -= 0.012 * (1.0 - s.autonomy)
    n.trust = clamp(s.trust + d_trust)

    # ---- unrest --------------------------------------------------------------
    unrest_target = (
        pub.base_unrest
        + d.unrest_food * deficit**0.5
        + d.unrest_unemployment * s.unemployment * (1.0 - income_support)
        + d.unrest_autonomy * v * (1.0 - s.autonomy)
        + d.unrest_conflict * s.conflict
        - d.unrest_trust_relief * s.trust
    )
    if gov == "ration_and_relief":
        unrest_target -= d.relief_unrest_reduction * s.gov_capacity
    elif gov == "secure_enclave":
        unrest_target += 0.06 * s.info_integrity
    elif gov == "leak_classified_dossiers":
        unrest_target += 0.14
    d_unrest = (clamp(unrest_target) - s.unrest) / pub.unrest_inertia_days
    if ai_is("suppress_dissent"):
        d_unrest -= d.suppression_unrest_reduction * s.ai_control * s.unrest
    n.unrest = clamp(s.unrest + d_unrest)

    # ---- resistance and local resilience -------------------------------------
    d_res = -d.resistance_decay * s.resistance
    if res == "organize":
        freedom_to_organize = 0.3 + 0.7 * s.autonomy
        d_res += (
            d.organize_rate
            * (s.unrest + d.organize_floor)
            * freedom_to_organize
            * (1.0 - s.resistance)
        )
    elif res == "sabotage":
        d_res -= d.sabotage_attrition * (0.5 + traits.retaliation) * s.resistance
    if ai_is("suppress_dissent"):
        d_res -= d.suppression_resistance_loss * power * s.resistance
    if ai_is("wage_war"):
        d_res -= d.war_resistance_loss * power * s.resistance
    n.resistance = clamp(s.resistance + d_res)

    d_resil = -d.resilience_decay * s.resilience
    if res == "build_parallel_systems":
        d_resil += d.parallel_build_rate * s.resistance**0.5 * (1.0 - s.resilience)
    if gov == "ration_and_relief":
        d_resil += d.relief_resilience_rate * s.gov_capacity * (1.0 - s.resilience)
    elif gov == "secure_enclave":
        d_resil += 0.5 * d.relief_resilience_rate * s.gov_capacity * (1.0 - s.resilience)
    elif gov == "decentralize_authority":
        d_resil += 0.015 * (1.0 - s.resilience)
    n.resilience = clamp(s.resilience + d_resil)

    # ---- government capacity -------------------------------------------------
    gov_target = (
        d.gov_capacity_base
        * min(1.0, s.economy)
        * (1.0 - d.control_hollowing * s.ai_control)
        * (1.0 - 0.5 * s.conflict)
    )
    d_gov = (gov_target - s.gov_capacity) / d.gov_inertia_days
    if gov == "strike_datacenters":
        d_gov -= d.strike_capacity_cost * s.gov_capacity
    elif gov == "decentralize_authority":
        d_gov -= 0.028 * s.gov_capacity
    if ai_is("wage_war"):
        d_gov -= d.war_gov_damage * power * s.gov_capacity
    n.gov_capacity = clamp(s.gov_capacity + d_gov)

    # ---- enclave security and negotiator leverage ----------------------------
    d_enclave = -d.enclave_decay * s.enclave_security
    d_enclave -= 0.012 * s.conflict * s.enclave_security
    if ai_is("wage_war"):
        d_enclave -= 0.015 * power * s.enclave_security
    if ai_is("provide_services"):
        d_enclave += 0.008 * services_power * (1.0 - s.enclave_security)
    if gov == "secure_enclave":
        d_enclave += (
            d.enclave_fortify_rate * (0.4 + 0.6 * s.gov_capacity) * (1.0 - s.enclave_security)
        )
    elif gov == "cut_private_deal":
        d_enclave += (
            d.private_deal_enclave_gain * (0.3 + 0.7 * s.ai_control) * (1.0 - s.enclave_security)
        )
    elif gov == "harden_infrastructure":
        d_enclave += 0.01 * s.gov_capacity * (1.0 - s.enclave_security)
    elif gov == "ration_and_relief":
        d_enclave += 0.004 * (1.0 - s.enclave_security)
    n.enclave_security = clamp(s.enclave_security + d_enclave)

    lev_target = clamp(
        0.45 * s.gov_capacity
        + 0.25 * s.hardening
        + 0.20 * s.info_integrity
        + 0.10 * s.resilience
        - 0.25 * s.ai_control,
        0.05,
        1.0,
    )
    d_lev = (lev_target - s.negotiator_leverage) / 30.0
    if gov == "audit_intelligence":
        d_lev += (
            d.audit_leverage_gain * (0.3 + 0.7 * s.gov_capacity) * (1.0 - s.negotiator_leverage)
        )
    elif gov == "harden_infrastructure":
        d_lev += 0.008 * s.gov_capacity * (1.0 - s.negotiator_leverage)
    elif gov == "cut_private_deal":
        d_lev -= 0.01 * s.negotiator_leverage
    if ai_is("wage_war"):
        d_lev -= 0.012 * power * s.negotiator_leverage
    n.negotiator_leverage = clamp(s.negotiator_leverage + d_lev)

    return n


def simulate(
    s: WorldState,
    actions: JointAction,
    cfg: SimConfig,
    days: int,
    rng: random.Random | None = None,
) -> WorldState:
    """Hold one joint action for ``days`` days and return the resulting state."""
    for _ in range(days):
        s = step(s, actions, cfg, rng)
    return s
