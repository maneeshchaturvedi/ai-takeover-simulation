"""Decision makers: rule-based, scripted and LLM-driven."""

from __future__ import annotations

import random

from takeover_sim.actors.base import Actor, Decision, Observation
from takeover_sim.actors.llm import DecisionCache, LLMActor, LLMClient
from takeover_sim.actors.rule_based import RuleActor, ScriptedActor
from takeover_sim.config import ACTOR_NAMES, SimConfig

__all__ = [
    "Actor",
    "Decision",
    "LLMActor",
    "LLMClient",
    "Observation",
    "RuleActor",
    "ScriptedActor",
    "build_actors",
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
        rule = RuleActor(name, cfg, stream(cfg.run.seed, f"policy:{name}"))
        if policy == "rule":
            actors[name] = rule
        elif policy == "scripted":
            actors[name] = ScriptedActor(name, cfg)
        else:
            if client is None:
                client = LLMClient(cfg.llm)
            actors[name] = LLMActor(name, cfg, client, fallback=rule, cache=cache)
    return actors
