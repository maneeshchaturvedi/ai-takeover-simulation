"""Decision makers that need no LLM.

``RuleActor`` is a receding-horizon planner: for each action on its menu it asks
the world kernel "what if I held this for the next N days while everyone else
kept doing what they are doing?" and picks the action whose projected end state
it likes best. It is deliberately simple - a competent, myopic, self-interested
baseline whose behaviour follows entirely from the objective weights.
"""

from __future__ import annotations

import math
import random

from takeover_sim.actions import action_names
from takeover_sim.actors.base import Decision, Observation
from takeover_sim.config import SimConfig
from takeover_sim.dynamics import simulate
from takeover_sim.objectives import utility


class RuleActor:
    def __init__(self, name: str, cfg: SimConfig, rng: random.Random) -> None:
        self.name = name
        self.cfg = cfg
        self.rng = rng
        self.horizon = cfg.actor(name).planning_horizon_days
        self.temperature = cfg.run.policy_temperature

    def score_actions(self, obs: Observation) -> dict[str, float]:
        scores: dict[str, float] = {}
        for action in action_names(self.name):
            joint = dict(obs.actions_in_force)
            joint[self.name] = action
            projected = simulate(obs.state, joint, self.cfg, self.horizon)
            scores[action] = utility(self.name, projected, self.cfg)
        return scores

    def decide(self, obs: Observation) -> Decision:
        scores = self.score_actions(obs)
        best = max(scores.values())
        if self.temperature <= 0.0:
            action = next(a for a, v in scores.items() if v == best)  # first wins ties
        else:
            names = list(scores)
            weights = [math.exp((scores[a] - best) / self.temperature) for a in names]
            action = self.rng.choices(names, weights=weights, k=1)[0]
        rationale = (
            f"Projected {self.horizon}-day utility {scores[action]:.4f} "
            f"(best {best:.4f}, hold {scores['hold']:.4f})."
        )
        return Decision(action, rationale, "rule")


class ScriptedActor:
    """Plays a fixed list of actions, one per decision; the last one repeats."""

    def __init__(self, name: str, cfg: SimConfig) -> None:
        self.name = name
        self.script = cfg.actor(name).script
        if not self.script:
            raise ValueError(f"{name}: scripted policy needs a non-empty script")

    def decide(self, obs: Observation) -> Decision:
        index = min(obs.decision_index, len(self.script) - 1)
        return Decision(self.script[index], f"Scripted step {index + 1}.", "scripted")
