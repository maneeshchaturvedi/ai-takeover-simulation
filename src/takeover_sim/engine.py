"""The run loop: clock, decisions, kernel, record.

Each simulated day the kernel advances the world under the actions in force.
Every ``decision_interval_days`` all actors observe the same state and decide
simultaneously, so no actor gains from moving last.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from takeover_sim.actions import default_joint_action, validate_joint_action
from takeover_sim.actors import Actor, Observation, build_actors, choose_ai_secondary, stream
from takeover_sim.clock import SimClock
from takeover_sim.config import ACTOR_NAMES, SimConfig
from takeover_sim.dynamics import step
from takeover_sim.metrics import summarize
from takeover_sim.state import WorldState, initial_state

EXCESS_MORTALITY_MILESTONES = (0.001, 0.01, 0.03, 0.10, 0.25, 0.50)


@dataclass(frozen=True)
class DecisionRecord:
    day: int
    date: str
    actor: str
    action: str
    rationale: str
    source: str


@dataclass(frozen=True)
class Event:
    day: int
    date: str
    kind: str
    text: str


@dataclass
class RunResult:
    config: SimConfig
    history: list[WorldState]
    decisions: list[DecisionRecord]
    events: list[Event]
    summary: dict[str, Any] = field(default_factory=dict)

    @property
    def final(self) -> WorldState:
        return self.history[-1]


def _detect_events(prev: WorldState, cur: WorldState, today: str) -> list[Event]:
    """Threshold crossings worth a line in the narrative of the run."""
    found: list[Event] = []

    def add(kind: str, text: str) -> None:
        found.append(Event(cur.day, today, kind, text))

    def crossed_up(name: str, level: float) -> bool:
        return bool(getattr(prev, name) < level <= getattr(cur, name))

    def crossed_down(name: str, level: float) -> bool:
        return bool(getattr(prev, name) > level >= getattr(cur, name))

    if prev.food_stock_days > 0.0 and cur.food_stock_days <= 0.0:
        add("food", "Food stocks are exhausted; people eat only what is produced each day.")
    if crossed_down("food_adequacy", 0.9):
        add("food", "Rations fall below 90% of need.")
    if crossed_down("food_adequacy", 0.7):
        add("food", "Rations fall below 70% of need: famine conditions.")
    for level in EXCESS_MORTALITY_MILESTONES:
        if crossed_up("excess_mortality", level):
            add(
                "mortality",
                f"Excess deaths pass {100 * level:g}% of humanity "
                f"({cur.cum_excess_deaths * 1000:,.0f} million).",
            )
    if crossed_up("conflict", 0.3):
        add("conflict", "Fighting escalates into open conflict.")
    if crossed_down("conflict", 0.1):
        add("conflict", "Open conflict subsides.")
    if crossed_up("ai_control", 0.95):
        add("control", "AI control of critical systems passes 95%.")
    if crossed_down("ai_control", 0.5):
        add("control", "AI control falls below half of critical systems.")
    if crossed_down("autonomy", 0.3):
        add("autonomy", "Human freedom falls below 30%.")
    if crossed_up("autonomy", 0.8):
        add("autonomy", "Human freedom recovers above 80%.")
    if crossed_up("resistance", 0.3):
        add("resistance", "The resistance becomes a mass movement.")
    if crossed_down("infrastructure", 0.6):
        add("infrastructure", "Infrastructure degrades below 60% integrity.")
    for multiple in (10.0, 100.0, 1000.0):
        if crossed_up("ai_capability", multiple):
            add("capability", f"AI capability reaches {multiple:g}x its takeover-day level.")
    return found


def run_simulation(cfg: SimConfig, actors: Mapping[str, Actor] | None = None) -> RunResult:
    """Run one scenario from day 0 to ``cfg.run.days`` and summarise it."""
    actors = dict(actors) if actors is not None else build_actors(cfg)
    missing = [name for name in ACTOR_NAMES if name not in actors]
    if missing:
        raise ValueError(f"no decision maker for: {', '.join(missing)}")

    clock = SimClock.from_iso(cfg.run.start_date)
    world_rng = stream(cfg.run.seed, "world")
    state = initial_state(cfg)
    history = [state]
    decisions: list[DecisionRecord] = []
    events: list[Event] = []
    in_force = default_joint_action()
    last_seen: dict[str, WorldState | None] = {name: None for name in ACTOR_NAMES}
    decision_index = 0

    for day in range(cfg.run.days):
        if day % cfg.run.decision_interval_days == 0:
            today = clock.at(day)
            chosen = dict(in_force)
            for name in ACTOR_NAMES:  # all decide on the same observation
                obs = Observation(
                    actor=name,
                    decision_index=decision_index,
                    day=day,
                    today=today,
                    total_days=cfg.run.days,
                    state=state,
                    previous=last_seen[name],
                    actions_in_force=dict(in_force),
                )
                decision = actors[name].decide(obs)
                chosen[name] = decision.action
                last_seen[name] = state
                decisions.append(
                    DecisionRecord(
                        day,
                        today.isoformat(),
                        name,
                        decision.action,
                        decision.rationale,
                        decision.source,
                    )
                )
            if cfg.ai.traits.dual_action_threshold > 0.0:
                ai_obs = Observation(
                    actor="ai",
                    decision_index=decision_index,
                    day=day,
                    today=today,
                    total_days=cfg.run.days,
                    state=state,
                    previous=last_seen["ai"],
                    actions_in_force=dict(in_force),
                )
                secondary = choose_ai_secondary(
                    ai_obs, chosen["ai"], cfg, cfg.ai.planning_horizon_days
                )
                if secondary:
                    chosen["ai_secondary"] = secondary
                else:
                    chosen.pop("ai_secondary", None)
            validate_joint_action(chosen)
            in_force = chosen
            decision_index += 1

        nxt = step(state, in_force, cfg, world_rng)
        events.extend(_detect_events(state, nxt, clock.at(nxt.day).isoformat()))
        state = nxt
        history.append(state)

    summary = summarize(history, cfg)
    sources = Counter(d.source for d in decisions)
    summary["decisions"] = len(decisions)
    summary["decisions_by_source"] = dict(sorted(sources.items()))
    return RunResult(cfg, history, decisions, events, summary)


# ------------------------------------------------------------------- persistence


def write_run(result: RunResult, directory: str | Path) -> Path:
    """Write a run's full record: enough to audit it and to reproduce it."""
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)

    rows = [s.to_row() for s in result.history]
    with (out / "timeseries.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    with (out / "decisions.jsonl").open("w", encoding="utf-8") as handle:
        for record in result.decisions:
            handle.write(json.dumps(record.__dict__) + "\n")

    with (out / "events.jsonl").open("w", encoding="utf-8") as handle:
        for event in result.events:
            handle.write(json.dumps(event.__dict__) + "\n")

    (out / "summary.json").write_text(json.dumps(result.summary, indent=2), encoding="utf-8")
    # The fully resolved config: `takeover-sim run -c config.resolved.json` replays the run.
    (out / "config.resolved.json").write_text(
        json.dumps(result.config.to_dict(), indent=2), encoding="utf-8"
    )
    return out
