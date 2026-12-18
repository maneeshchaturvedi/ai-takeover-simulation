"""World state: the single source of truth the kernel advances one day at a time."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any

from takeover_sim.actions import default_joint_action
from takeover_sim.config import SimConfig


@dataclass
class WorldState:
    day: int
    initial_population: float

    # stocks
    population: float  # billions
    food_stock_days: float
    energy: float
    infrastructure: float
    economy: float
    unemployment: float
    automation: float
    ai_control: float
    ai_capability: float
    compute_share: float
    autonomy: float
    trust: float
    unrest: float
    resistance: float
    gov_capacity: float
    info_integrity: float
    conflict: float
    resilience: float
    hardening: float
    enclave_security: float = 0.55
    negotiator_leverage: float = 0.50

    # diagnostics of the most recent day
    food_adequacy: float = 1.0  # rations actually eaten, 1 = full
    health_service: float = 1.0
    welfare: float = 1.0  # material welfare, about 1 = pre-takeover

    # cumulative flows, billions of people
    cum_births: float = 0.0
    cum_deaths: float = 0.0
    cum_deaths_famine: float = 0.0
    cum_deaths_conflict: float = 0.0
    cum_deaths_health: float = 0.0  # negative = lives saved vs. baseline mortality

    @property
    def cum_excess_deaths(self) -> float:
        """Deaths above (or, if negative, below) pre-takeover baseline mortality."""
        return self.cum_deaths_famine + self.cum_deaths_conflict + self.cum_deaths_health

    @property
    def excess_mortality(self) -> float:
        """Excess deaths as a share of the day-0 population."""
        return self.cum_excess_deaths / self.initial_population

    @property
    def capability_factor(self) -> float:
        """Capability squashed to 0..1 (0.5 on takeover day)."""
        return self.ai_capability / (1.0 + self.ai_capability)

    @property
    def ai_power(self) -> float:
        """How much the AI can actually get done: reach times competence."""
        return self.ai_control * self.capability_factor

    def to_row(self) -> dict[str, Any]:
        row = dataclasses.asdict(self)
        row["cum_excess_deaths"] = self.cum_excess_deaths
        row["excess_mortality"] = self.excess_mortality
        return row


# Variables the kernel guarantees stay within [0, 1]; used by invariant tests.
UNIT_INTERVAL_FIELDS: tuple[str, ...] = (
    "infrastructure",
    "unemployment",
    "automation",
    "ai_control",
    "compute_share",
    "autonomy",
    "trust",
    "unrest",
    "resistance",
    "gov_capacity",
    "info_integrity",
    "conflict",
    "resilience",
    "hardening",
    "enclave_security",
    "negotiator_leverage",
    "food_adequacy",
    "health_service",
)


def initial_state(cfg: SimConfig) -> WorldState:
    from takeover_sim.dynamics import human_energy_ratio, material_welfare

    w = cfg.world
    state = WorldState(
        day=0,
        initial_population=w.population_bn,
        population=w.population_bn,
        food_stock_days=w.food_stock_days,
        energy=w.energy,
        infrastructure=w.infrastructure,
        economy=w.economy,
        unemployment=w.unemployment,
        automation=w.automation,
        ai_control=w.ai_control,
        ai_capability=w.ai_capability,
        compute_share=w.compute_share,
        autonomy=w.autonomy,
        trust=w.trust,
        unrest=w.unrest,
        resistance=w.resistance,
        gov_capacity=w.gov_capacity,
        info_integrity=w.info_integrity,
        conflict=w.conflict,
        resilience=w.resilience,
        hardening=w.hardening,
        enclave_security=w.enclave_security,
        negotiator_leverage=w.negotiator_leverage,
    )
    ratio = human_energy_ratio(state, default_joint_action(), cfg)
    state.health_service = min(1.0, state.infrastructure * ratio**0.5)
    state.welfare = material_welfare(
        1.0, state.health_service, state.economy, state.unemployment, 0.0, cfg.dynamics
    )
    return state
