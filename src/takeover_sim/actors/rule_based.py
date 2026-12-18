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


INCOMPATIBLE_AI_PAIRS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"expand_control", "devolve_control"}),
        frozenset({"provide_services", "wage_war"}),
        frozenset({"optimize_logistics", "wage_war"}),
        frozenset({"devolve_control", "suppress_dissent"}),
        frozenset({"devolve_control", "wage_war"}),
    }
)


def choose_ai_secondary(obs: Observation, primary: str, cfg: SimConfig, horizon: int = 30) -> str:
    """When superhuman capability unlocks dual-action bandwidth, pick a complementary action."""
    threshold = cfg.ai.traits.dual_action_threshold
    if threshold <= 0.0 or obs.state.ai_capability < threshold:
        return ""
    best_action = ""
    base_joint = dict(obs.actions_in_force)
    base_joint["ai"] = primary
    base_joint["ai_secondary"] = ""
    best_score = utility("ai", simulate(obs.state, base_joint, cfg, horizon), cfg)
    for candidate in action_names("ai"):
        if candidate in ("hold", primary):
            continue
        if frozenset({primary, candidate}) in INCOMPATIBLE_AI_PAIRS:
            continue
        joint = dict(base_joint)
        joint["ai_secondary"] = candidate
        score = utility("ai", simulate(obs.state, joint, cfg, horizon), cfg)
        if score > best_score + 1e-6:
            best_score = score
            best_action = candidate
    return best_action


class StrategicActor(RuleActor):
    """1-ply opponent-response lookahead planner for superhuman / adversarial actors.

    Instead of assuming opponents stay frozen, predicts how governments and
    resistance will best-respond to each candidate move and picks the action
    that performs best against that anticipated counter-play.
    """

    def _predict_opponent(self, opponent: str, obs: Observation, my_action: str) -> str:
        horizon = min(14, self.cfg.actor(opponent).planning_horizon_days)
        best_action = obs.actions_in_force[opponent]
        best_score = -1e9
        for action in action_names(opponent):
            joint = dict(obs.actions_in_force)
            joint[self.name] = my_action
            joint[opponent] = action
            projected = simulate(obs.state, joint, self.cfg, horizon)
            score = utility(opponent, projected, self.cfg)
            if score > best_score:
                best_score = score
                best_action = action
        return best_action

    def score_actions(self, obs: Observation) -> dict[str, float]:
        scores: dict[str, float] = {}
        opponents = ("governments", "resistance") if self.name == "ai" else ("ai",)
        for action in action_names(self.name):
            joint = dict(obs.actions_in_force)
            joint[self.name] = action
            for opp in opponents:
                joint[opp] = self._predict_opponent(opp, obs, action)
            projected = simulate(obs.state, joint, self.cfg, self.horizon)
            scores[action] = utility(self.name, projected, self.cfg)
        return scores

    def decide(self, obs: Observation) -> Decision:
        scores = self.score_actions(obs)
        best = max(scores.values())
        if self.temperature <= 0.0:
            action = next(a for a, v in scores.items() if v == best)
        else:
            names = list(scores)
            weights = [math.exp((scores[a] - best) / self.temperature) for a in names]
            action = self.rng.choices(names, weights=weights, k=1)[0]
        rationale = (
            f"Strategic 1-ply projection {self.horizon}d utility {scores[action]:.4f} "
            f"(anticipating opponent counter-moves; hold {scores['hold']:.4f})."
        )
        return Decision(action, rationale, "strategic")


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


class HumanActor:
    """Marker actor for interactive human-in-the-loop sessions."""

    def __init__(self, name: str) -> None:
        self.name = name

    def decide(self, obs: Observation) -> Decision:
        raise RuntimeError(
            f"actor '{self.name}' uses policy='human' and requires an interactive session"
        )
