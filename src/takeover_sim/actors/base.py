"""The contract between the engine and a decision maker."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from takeover_sim.actions import JointAction
from takeover_sim.state import WorldState


@dataclass(frozen=True)
class Observation:
    """What an actor sees when asked to decide. Actors see the full world state."""

    actor: str
    decision_index: int
    day: int
    today: date
    total_days: int
    state: WorldState
    previous: WorldState | None  # the state at this actor's previous decision
    actions_in_force: JointAction


@dataclass(frozen=True)
class Decision:
    action: str
    rationale: str
    source: str  # rule | scripted | llm | llm-cache | fallback


class Actor(Protocol):
    name: str

    def decide(self, obs: Observation) -> Decision: ...
