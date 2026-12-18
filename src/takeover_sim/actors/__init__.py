"""Decision makers: rule-based, scripted and LLM-driven."""

from __future__ import annotations

import random

from takeover_sim.actors.base import Actor, Decision, Observation
from takeover_sim.actors.llm import DecisionCache, LLMActor, LLMClient
from takeover_sim.actors.rule_based import (
    HumanActor,
    RuleActor,
    ScriptedActor,
    StrategicActor,
    choose_ai_secondary,
)
from takeover_sim.config import ACTOR_NAMES, SimConfig

__all__ = [
    "Actor",
    "Decision",
    "HumanActor",
    "LLMActor",
    "LLMClient",
    "Observation",
    "RuleActor",
    "ScriptedActor",
    "StrategicActor",
    "build_actors",
    "choose_ai_secondary",
    "stream",
]


def stream(seed: int, purpose: str) -> random.Random:
    """An independent, reproducible random stream for one purpose.

    Separate streams mean that changing one actor's policy does not shift the
    random shocks the world receives, so runs stay comparable.
    """
    return random.Random(f"{seed}:{purpose}")


def build_actors(cfg: SimConfig, client: LLMClient | None = None) -> dict[str, Actor]:
    """Create the decision maker for each actor as configured.

    ``client`` lets tests (or callers with their own transport) inject the LLM
    connection; otherwise one is created on first need.
    """
    actors: dict[str, Actor] = {}
    cache = DecisionCache(cfg.llm.cache_dir) if cfg.llm.cache_dir else None
    for name in ACTOR_NAMES:
        policy = cfg.actor(name).policy
        policy_rng = stream(cfg.run.seed, f"policy:{name}")
        rule = RuleActor(name, cfg, policy_rng)
        if policy == "rule":
            actors[name] = rule
        elif policy == "strategic":
            actors[name] = StrategicActor(name, cfg, policy_rng)
        elif policy == "scripted":
            actors[name] = ScriptedActor(name, cfg)
        elif policy == "human":
            actors[name] = HumanActor(name)
        else:
            if client is None:
                client = LLMClient(cfg.llm)
            actors[name] = LLMActor(name, cfg, client, fallback=rule, cache=cache)
    return actors
