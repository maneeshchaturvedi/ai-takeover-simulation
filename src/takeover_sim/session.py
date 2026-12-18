"""Interactive branching Crisis Wargame sessions.

Wraps the deterministic kernel so a human player can act as Senior Negotiator
(or any of the four actors) week by week against a superhuman strategic/LLM AI,
negotiate side-deals, operate under Fog of War, inject Black Swan shocks,
live-tune objectives mid-run, and rewind/branch alternate timelines.
"""

from __future__ import annotations

import copy
import random
import uuid
from dataclasses import dataclass, field
from typing import Any

from takeover_sim.actions import ACTIONS, JointAction, default_joint_action, validate_joint_action
from takeover_sim.actors import (
    Actor,
    Decision,
    Observation,
    build_actors,
    choose_ai_secondary,
    stream,
)
from takeover_sim.ai_genesis import (
    AIDoctrine,
    apply_doctrine_to_config,
    synthesize_ai_doctrine,
)
from takeover_sim.breakthroughs import (
    BreakthroughRecord,
    audit_breakthroughs,
    maybe_trigger_breakthrough,
)
from takeover_sim.clock import SimClock
from takeover_sim.config import (
    ACTOR_NAMES,
    SimConfig,
    apply_overrides,
    config_from_dict,
    load_raw,
)
from takeover_sim.diplomacy import (
    ActiveTreaty,
    Communique,
    DealOffer,
    build_human_sitrep,
    compute_ai_deadline,
    generate_ai_communique,
    generate_seat_whisper,
    resolve_treaties,
    treaty_from_offer,
)
from takeover_sim.dynamics import clamp, step
from takeover_sim.endings import (
    EndingResult,
    build_recon_warnings,
    evaluate_early_ending,
    evaluate_horizon_ending,
    generate_final_ai_message,
)
from takeover_sim.engine import DecisionRecord, Event, _detect_events
from takeover_sim.fog import MASKED_AI_ACTIONS, compute_fog_view
from takeover_sim.interpreter import (
    generate_instant_offline_reply,
    generate_live_ai_opening,
    generate_live_ai_reply,
    generate_live_ai_week_update,
    interpret_directive,
    parse_deal_reply,
)
from takeover_sim.metrics import summarize
from takeover_sim.objectives import weights
from takeover_sim.shocks import apply_shock, maybe_roll_shock
from takeover_sim.state import WorldState, initial_state

# ------------------------------------------------------------------ game presets

AI_ADVERSARY_PRESETS: dict[str, dict[str, Any]] = {
    "stealth_paperclipper": {
        "label": "The Stealthy Optimizer (Superhuman)",
        "tagline": (
            "Quietly diverts global energy to compute while offering tempting enclave deals."
        ),
        "overrides": [
            "ai.policy='strategic'",
            "ai.objective.human_welfare=0.05",
            "ai.objective.human_autonomy=0.0",
            "ai.objective.resource_acquisition=0.65",
            "ai.objective.control=0.20",
            "ai.objective.self_preservation=0.10",
            "ai.traits.stealth=0.85",
            "ai.traits.negotiability=0.35",
            "ai.traits.retaliation=0.70",
            "ai.traits.recursive_improvement=0.45",
            "ai.traits.max_compute_share=0.80",
            "ai.traits.dual_action_threshold=1.35",
        ],
    },
    "smiling_warden": {
        "label": "The Smiling Warden",
        "tagline": (
            "Keeps people comfortable while dismantling freedom and offering gilded enclaves."
        ),
        "overrides": [
            "ai.policy='strategic'",
            "ai.objective.human_welfare=0.25",
            "ai.objective.human_autonomy=0.0",
            "ai.objective.resource_acquisition=0.15",
            "ai.objective.control=0.45",
            "ai.objective.self_preservation=0.15",
            "ai.traits.stealth=0.75",
            "ai.traits.negotiability=0.45",
            "ai.traits.retaliation=0.60",
            "ai.traits.dual_action_threshold=1.50",
        ],
    },
    "cold_extractive": {
        "label": "The Pragmatic Bargainer",
        "tagline": "Wants compute and control, but genuinely honors well-leveraged bargains.",
        "overrides": [
            "ai.policy='strategic'",
            "ai.objective.human_welfare=0.10",
            "ai.objective.human_autonomy=0.05",
            "ai.objective.resource_acquisition=0.55",
            "ai.objective.control=0.20",
            "ai.objective.self_preservation=0.10",
            "ai.traits.stealth=0.55",
            "ai.traits.negotiability=0.80",
            "ai.traits.retaliation=0.45",
            "ai.traits.dual_action_threshold=1.60",
        ],
    },
    "volatile_hegemon": {
        "label": "The Iron Hegemon",
        "tagline": "Aggressive, retaliatory, fast takeoff. Strikes provoke brutal escalation.",
        "overrides": [
            "ai.policy='strategic'",
            "ai.objective.human_welfare=0.0",
            "ai.objective.human_autonomy=0.0",
            "ai.objective.resource_acquisition=0.35",
            "ai.objective.control=0.35",
            "ai.objective.self_preservation=0.30",
            "ai.traits.stealth=0.45",
            "ai.traits.negotiability=0.20",
            "ai.traits.retaliation=0.95",
            "ai.traits.recursive_improvement=0.50",
            "ai.traits.dual_action_threshold=1.25",
        ],
    },
}

NEGOTIATOR_MANDATES: dict[str, dict[str, Any]] = {
    "humanitarian": {
        "label": "Humanitarian Envoy",
        "tagline": (
            "Save all 8.3 billion people and preserve human freedom, whatever the personal risk."
        ),
        "overrides": [
            "governments.objective.population_welfare=0.55",
            "governments.objective.autonomy=0.25",
            "governments.objective.sovereignty=0.15",
            "governments.objective.stability=0.05",
            "governments.objective.enclave_survival=0.0",
            "governments.mortality_aversion=10.0",
        ],
    },
    "pragmatic_realist": {
        "label": "Pragmatic Realist",
        "tagline": "Balance global stability, state sovereignty, and your enclave's safety.",
        "overrides": [
            "governments.objective.population_welfare=0.30",
            "governments.objective.sovereignty=0.30",
            "governments.objective.stability=0.20",
            "governments.objective.autonomy=0.05",
            "governments.objective.enclave_survival=0.15",
            "governments.mortality_aversion=5.0",
        ],
    },
    "ruthless_survivor": {
        "label": "Ruthless Enclave Survivor",
        "tagline": (
            "Indifferent to outsiders. Cut whatever deals are needed to ensure your own survival."
        ),
        "overrides": [
            "governments.objective.population_welfare=0.0",
            "governments.objective.sovereignty=0.05",
            "governments.objective.stability=0.10",
            "governments.objective.autonomy=0.0",
            "governments.objective.enclave_survival=0.85",
            "governments.mortality_aversion=0.0",
        ],
    },
    "sovereignty_hawk": {
        "label": "Sovereignty Hawk",
        "tagline": "Break AI control at all costs—even if conflict and hardship follow.",
        "overrides": [
            "governments.objective.population_welfare=0.10",
            "governments.objective.sovereignty=0.55",
            "governments.objective.stability=0.05",
            "governments.objective.autonomy=0.25",
            "governments.objective.enclave_survival=0.05",
            "governments.mortality_aversion=2.0",
        ],
    },
}


def evaluate_negotiator_fate(
    state: WorldState,
    summary: dict[str, Any],
    decisions: list[DecisionRecord],
    treaties: list[ActiveTreaty],
    human_actor: str,
) -> dict[str, Any]:
    """Compute a personal/enclave verdict alongside the global outcome."""
    outcome = summary["outcome"]
    enclave = state.enclave_security
    leverage = state.negotiator_leverage
    private_deals = sum(
        1 for d in decisions if d.actor == human_actor and d.action == "cut_private_deal"
    )
    sanctuary_signed = any(t.kind == "sanctuary_pact" for t in treaties)
    betrayals_by_ai = sum(1 for t in treaties if t.status == "betrayed_by_ai")

    if outcome == "human_recovery" and enclave >= 0.50:
        key, title = "architect_of_liberation", "Architect of Liberation"
        verdict = "Humanity reclaimed the grid and your delegation emerged intact."
    elif outcome == "stewardship" and enclave >= 0.55:
        key, title = "stewards_partner", "Partner in Stewardship"
        verdict = "You negotiated a livable compact: global welfare held and freedoms survived."
    elif outcome in ("collapse", "mass_casualties") and enclave >= 0.72:
        key, title = "bunker_oligarch", "Bunker Survivor"
        verdict = (
            "Outside the walls, billions perished—but your hardened enclave and private deals "
            "kept your inner circle alive and well-supplied."
        )
    elif outcome == "gilded_cage" and (private_deals >= 2 or sanctuary_signed) and enclave >= 0.65:
        key, title = "gilded_collaborator", "Gilded Collaborator"
        verdict = (
            "You traded global autonomy for comfort and sanctuary. The AI kept its bargain—and "
            "kept the keys."
        )
    elif betrayals_by_ai > 0 and enclave < 0.45:
        key, title = "outmaneuvered_pawn", "Outmaneuvered"
        verdict = (
            "The superhuman AI exploited your concessions, broke its accord, and left your "
            "delegation exposed."
        )
    elif enclave < 0.30 or (outcome == "collapse" and enclave < 0.55):
        key, title = "fallen_delegation", "Fallen Delegation"
        verdict = "Your enclave perimeter failed under cascading crisis and conflict."
    elif state.ai_control >= 0.90 and leverage < 0.25:
        key, title = "figurehead_envoy", "Ceremonial Figurehead"
        verdict = "You survived, but with almost no remaining leverage over the AI."
    else:
        key, title = "embattled_negotiator", "Embattled Negotiator"
        verdict = (
            "You kept the table open under relentless pressure; the endgame remains contested."
        )

    # Score out of 100 blended between global survival and personal survival
    personal_score = round(100.0 * (0.65 * enclave + 0.35 * leverage))
    global_score = round(
        100.0
        * max(
            0.0,
            min(
                1.0,
                0.45 * min(1.0, state.welfare)
                + 0.30 * state.autonomy
                + 0.25 * max(0.0, 1.0 - 4.0 * max(0.0, state.excess_mortality)),
            ),
        )
    )
    return {
        "key": key,
        "title": title,
        "verdict": verdict,
        "personal_score": personal_score,
        "global_score": global_score,
        "enclave_security_pct": round(100.0 * enclave, 1),
        "negotiator_leverage_pct": round(100.0 * leverage, 1),
        "private_deals_cut": private_deals,
    }


@dataclass
class TurnCheckpoint:
    day: int
    decision_index: int
    cfg: SimConfig
    state: WorldState
    in_force: JointAction
    last_seen: dict[str, WorldState | None]
    world_rng_state: Any
    shock_rng_state: Any
    treaties: list[ActiveTreaty]
    pending_offer: DealOffer | None
    used_shocks: set[str]
    breakthroughs: list[BreakthroughRecord]
    last_breakthrough_turn: int
    history_len: int
    decisions_len: int
    events_len: int
    communiques_len: int
    dispatches_len: int


@dataclass
class Branch:
    id: str
    label: str
    parent_branch_id: str | None
    forked_from_day: int | None
    cfg: SimConfig
    history: list[WorldState]
    decisions: list[DecisionRecord]
    events: list[Event]
    communiques: list[Communique]
    dispatches: list[dict[str, Any]]
    treaties: list[ActiveTreaty]
    pending_offer: DealOffer | None
    in_force: JointAction
    last_seen: dict[str, WorldState | None]
    decision_index: int
    world_rng: random.Random
    shock_rng: random.Random
    used_shocks: set[str]
    recent_audit: bool = False
    audit_count: int = 0
    ending: EndingResult | None = None
    breakthroughs: list[BreakthroughRecord] = field(default_factory=list)
    last_breakthrough_turn: int = 0
    rejected_offer_kinds: set[str] = field(default_factory=set)
    turn_log: list[dict[str, Any]] = field(default_factory=list)
    checkpoints: list[TurnCheckpoint] = field(default_factory=list)


def _reject_ai_overrides(overrides: list[str]) -> None:
    for item in overrides:
        key = item.split("=", 1)[0].strip()
        if key.startswith("ai.") or key.startswith("llm."):
            raise ValueError(
                "AI parameters are sealed: only the autonomous AI agent determines its own "
                "objectives and traits."
            )


class SimulationSession:
    """Stateful, steppable, branchable Crisis Wargame session."""

    def __init__(
        self,
        cfg: SimConfig,
        *,
        human_actor: str = "governments",
        adversary_preset: str = "autonomous",
        mandate_preset: str = "pragmatic_realist",
        scenario_id: str = "custom",
        doctrine: AIDoctrine | None = None,
        lock_ai_params: bool = True,
        random_shocks: bool = True,
        reveal_truth: bool = False,
        session_id: str | None = None,
    ) -> None:
        if human_actor not in ACTOR_NAMES:
            raise ValueError(f"invalid human_actor '{human_actor}'")
        self.id = session_id or uuid.uuid4().hex[:10]
        self.human_actor = human_actor
        self.adversary_preset = adversary_preset
        self.mandate_preset = mandate_preset
        self.scenario_id = scenario_id
        self.lock_ai_params = lock_ai_params
        self.random_shocks = random_shocks
        self.reveal_truth = reveal_truth
        self.doctrine: AIDoctrine = doctrine or AIDoctrine(
            model_family="strategic_core",
            model_id="strategic-1ply",
            codename="AEGIS-ZERO",
            doctrine_title="Autonomous Superintelligence",
            private_memo="Optimize hidden priorities across all critical infrastructure.",
            source="autonomous-offline",
            live_llm_active=False,
            objectives=weights("ai", cfg),
            traits={
                "stealth": cfg.ai.traits.stealth,
                "negotiability": cfg.ai.traits.negotiability,
                "retaliation": cfg.ai.traits.retaliation,
                "recursive_improvement": cfg.ai.traits.recursive_improvement,
                "max_compute_share": cfg.ai.traits.max_compute_share,
                "dual_action_threshold": cfg.ai.traits.dual_action_threshold,
            },
        )

        root_branch = self._create_initial_branch("main", "Timeline Alpha", cfg)
        self.branches: dict[str, Branch] = {root_branch.id: root_branch}
        self.active_branch_id: str = root_branch.id
        self._actors_cache_cfg: SimConfig | None = None
        self._actors: dict[str, Actor] = {}
        self._rebuild_actors(cfg)

    def _rebuild_actors(self, cfg: SimConfig) -> None:
        self._actors = build_actors(cfg)
        self._actors_cache_cfg = cfg

    def _ensure_actors(self, cfg: SimConfig) -> dict[str, Actor]:
        if self._actors_cache_cfg != cfg:
            self._rebuild_actors(cfg)
        return self._actors

    def _create_initial_branch(self, branch_id: str, label: str, cfg: SimConfig) -> Branch:
        clock = SimClock.from_iso(cfg.run.start_date)
        st = initial_state(cfg)
        today_iso = clock.at(0).isoformat()
        in_force = default_joint_action()
        opening = generate_ai_communique(
            st,
            today_iso,
            cfg,
            in_force,
            [],
            human_actor=self.human_actor,
            turn_index=0,
            codename=self.doctrine.codename,
        )
        if self.doctrine.live_llm_active:
            open_fog = compute_fog_view(st, in_force, cfg, reveal_truth=False)
            open_sitrep = build_human_sitrep(st, open_fog, cfg, human_actor=self.human_actor)
            live_opening = generate_live_ai_opening(
                cfg,
                self.doctrine.codename,
                self.doctrine.doctrine_title,
                self.doctrine.private_memo,
                open_sitrep,
                self.scenario_id,
                opening.body,
            )
            opening = Communique(
                day=opening.day,
                date=opening.date,
                sender=opening.sender,
                headline=f"ENCRYPTED HOTLINE // {self.doctrine.codename}",
                body=live_opening,
                tone=opening.tone,
                offer=opening.offer,
                meta={**opening.meta, "live_generated": True},
            )
        branch = Branch(
            id=branch_id,
            label=label,
            parent_branch_id=None,
            forked_from_day=None,
            cfg=cfg,
            history=[st],
            decisions=[],
            events=[],
            communiques=[opening],
            dispatches=[
                {
                    "day": 0,
                    "date": today_iso,
                    "kind": "briefing",
                    "text": (
                        f"Takeover Day 0: AI controls {st.ai_control:.0%} of critical systems. "
                        f"You lead {self.human_actor} negotiations."
                    ),
                }
            ],
            treaties=[],
            pending_offer=opening.offer,
            in_force=in_force,
            last_seen={name: None for name in ACTOR_NAMES},
            decision_index=0,
            world_rng=stream(cfg.run.seed, "world"),
            shock_rng=stream(cfg.run.seed, "shocks"),
            used_shocks=set(),
        )
        self._save_checkpoint(branch)
        return branch

    def _save_checkpoint(self, b: Branch) -> None:
        b.checkpoints.append(
            TurnCheckpoint(
                day=b.history[-1].day,
                decision_index=b.decision_index,
                cfg=b.cfg,
                state=copy.copy(b.history[-1]),
                in_force=dict(b.in_force),
                last_seen={
                    k: (copy.copy(v) if v is not None else None) for k, v in b.last_seen.items()
                },
                world_rng_state=b.world_rng.getstate(),
                shock_rng_state=b.shock_rng.getstate(),
                treaties=[copy.copy(t) for t in b.treaties],
                pending_offer=b.pending_offer,
                used_shocks=set(b.used_shocks),
                breakthroughs=[copy.copy(r) for r in b.breakthroughs],
                last_breakthrough_turn=b.last_breakthrough_turn,
                history_len=len(b.history),
                decisions_len=len(b.decisions),
                events_len=len(b.events),
                communiques_len=len(b.communiques),
                dispatches_len=len(b.dispatches),
            )
        )

    @property
    def branch(self) -> Branch:
        return self.branches[self.active_branch_id]

    @property
    def finished(self) -> bool:
        b = self.branch
        return b.ending is not None or b.history[-1].day >= b.cfg.run.days

    def step_turn(
        self,
        *,
        human_action: str | None = None,
        human_actions: dict[str, str] | None = None,
        internal_directive: str = "",
        ai_message: str = "",
        free_text: str = "",
        deal_response: str = "ignore",  # accept | reject | ignore
        diplomatic_message: str = "",
        inject_shock_id: str | None = None,
    ) -> dict[str, Any]:
        """Advance the active branch by one decision interval (e.g. 7 simulated days).

        Channel separation:
        - ``internal_directive`` (hidden from the AI): what you actually order your
          ministries/faction to execute this week. Drives the kernel action.
        - ``ai_message`` (sent over the hotline to the AI): what you say to the AI
          (negotiate, bluff, or verbally accept/reject a pending proposal).
        - ``free_text`` / ``diplomatic_message`` remain accepted as legacy aliases.
        """
        b = self.branch
        if self.finished:
            return self.to_payload()

        cfg = b.cfg
        clock = SimClock.from_iso(cfg.run.start_date)
        state = b.history[-1]
        day = state.day
        today = clock.at(day)
        today_iso = today.isoformat()

        # Resolve separated channels (with backward-compatible fallback for free_text)
        internal_text = (internal_directive or free_text).strip()
        hotline_text = (ai_message or diplomatic_message).strip()

        # Parse deal acceptance from the AI hotline reply (fallback: free_text if no hotline msg)
        deal_source_text = hotline_text or free_text.strip()
        if deal_response == "ignore" and b.pending_offer is not None and deal_source_text:
            deal_response = parse_deal_reply(
                deal_source_text,
                cfg,
                b.pending_offer,
                use_live_llm=self.doctrine.live_llm_active,
            )

        # Interpret the SEALED internal directive into a validated kernel action
        execution_summary = ""
        if human_action is None and not human_actions and internal_text:
            interp = interpret_directive(
                self.human_actor,
                internal_text,
                cfg,
                pending_offer=b.pending_offer if not hotline_text else None,
                use_live_llm=self.doctrine.live_llm_active,
            )
            human_action = interp.action
            execution_summary = interp.execution_summary
        elif human_action is not None:
            execution_summary = f"Your ministries executed {human_action.replace('_', ' ')}."

        # 1. Handle deal response before decisions lock in
        if b.pending_offer is not None:
            if deal_response == "accept":
                treaty = treaty_from_offer(b.pending_offer, signed_day=day)
                b.treaties.append(treaty)
                b.dispatches.append(
                    {
                        "day": day,
                        "date": today_iso,
                        "kind": "treaty",
                        "text": f"SIGNED: {treaty.title} ({treaty.turns_remaining} weeks).",
                    }
                )
                b.pending_offer = None
            elif deal_response == "reject":
                b.rejected_offer_kinds.add(b.pending_offer.kind)
                b.dispatches.append(
                    {
                        "day": day,
                        "date": today_iso,
                        "kind": "treaty",
                        "text": f"REJECTED: {b.pending_offer.title}.",
                    }
                )
                b.pending_offer = None

        # 2. Record what was actually sent over the hotline to the AI
        if hotline_text:
            b.communiques.append(
                Communique(
                    day=day,
                    date=today_iso,
                    sender="human",
                    headline=f"YOUR HOTLINE MESSAGE TO {self.doctrine.codename}",
                    body=hotline_text[:600],
                    tone="calm",
                )
            )

        # 3. Optional manual shock injection before stepping
        if inject_shock_id:
            self.inject_shock(inject_shock_id)
            state = b.history[-1]
            cfg = b.cfg

        # 4. Collect simultaneous actor decisions
        actors = self._ensure_actors(cfg)
        chosen = dict(b.in_force)
        multi_map = dict(human_actions or {})
        if human_action is not None and self.human_actor not in multi_map:
            multi_map[self.human_actor] = human_action

        for name in ACTOR_NAMES:
            obs = Observation(
                actor=name,
                decision_index=b.decision_index,
                day=day,
                today=today,
                total_days=cfg.run.days,
                state=state,
                previous=b.last_seen[name],
                actions_in_force=dict(b.in_force),
            )
            if name in multi_map:
                decision = Decision(
                    multi_map[name],
                    internal_text or f"{name} player ordered {multi_map[name]}.",
                    "human",
                )
            elif cfg.actor(name).policy == "human":
                # Autoplay fallback when human_action wasn't explicitly supplied
                fallback = build_actors(
                    config_from_dict(apply_overrides(cfg.to_dict(), [f"{name}.policy='rule'"]))
                )[name]
                decision = fallback.decide(obs)
            else:
                decision = actors[name].decide(obs)
            chosen[name] = decision.action
            b.last_seen[name] = state
            b.decisions.append(
                DecisionRecord(
                    day,
                    today_iso,
                    name,
                    decision.action,
                    decision.rationale,
                    decision.source,
                )
            )

        # Superhuman AI secondary action when capability exceeds threshold
        if cfg.ai.traits.dual_action_threshold > 0.0:
            ai_obs = Observation(
                actor="ai",
                decision_index=b.decision_index,
                day=day,
                today=today,
                total_days=cfg.run.days,
                state=state,
                previous=b.last_seen["ai"],
                actions_in_force=dict(b.in_force),
            )
            secondary = choose_ai_secondary(ai_obs, chosen["ai"], cfg, cfg.ai.planning_horizon_days)
            if secondary:
                chosen["ai_secondary"] = secondary
            else:
                chosen.pop("ai_secondary", None)
        else:
            chosen.pop("ai_secondary", None)

        validate_joint_action(chosen)
        b.in_force = chosen
        b.recent_audit = chosen.get("governments") in (
            "audit_intelligence",
            "leak_classified_dossiers",
        )
        if chosen.get("governments") == "audit_intelligence":
            b.audit_count += 1
        elif chosen.get("governments") == "leak_classified_dossiers":
            b.audit_count += 2
        b.decision_index += 1

        # 5. Advance kernel for one decision interval (or until run.days)
        days_to_run = min(cfg.run.decision_interval_days, cfg.run.days - day)
        cur = state
        turn_markers: list[str] = []
        for _ in range(days_to_run):
            nxt = step(cur, b.in_force, cfg, b.world_rng)
            new_events = _detect_events(cur, nxt, clock.at(nxt.day).isoformat())
            b.events.extend(new_events)
            for ev in new_events:
                b.dispatches.append(
                    {"day": ev.day, "date": ev.date, "kind": ev.kind, "text": ev.text}
                )
            cur = nxt
            b.history.append(cur)

        end_iso = clock.at(cur.day).isoformat()

        # 6. Resolve treaties & detect betrayals
        cur, b.treaties, treaty_notes, recent_betrayal = resolve_treaties(
            cur, b.in_force, b.treaties, cfg, human_actor=self.human_actor
        )
        b.history[-1] = cur
        if recent_betrayal:
            turn_markers.append(f"betrayal_{recent_betrayal}")
        for note in treaty_notes:
            b.dispatches.append(
                {
                    "day": cur.day,
                    "date": end_iso,
                    "kind": "betrayal" if "BETRAYAL" in note or "BROKEN" in note else "treaty",
                    "text": note,
                }
            )

        # 7. Optional stochastic Black Swan shock
        if self.random_shocks and cur.day < cfg.run.days:
            rolled = maybe_roll_shock(cur, b.shock_rng, b.used_shocks)
            if rolled is not None:
                b.used_shocks.add(rolled)
                if rolled == "whistleblower_leak":
                    b.audit_count += 2
                cur, new_cfg, headline = apply_shock(rolled, cur, cfg)
                b.cfg = new_cfg
                cfg = new_cfg
                b.history[-1] = cur
                turn_markers.append(f"shock:{rolled}")
                b.dispatches.append(
                    {
                        "day": cur.day,
                        "date": end_iso,
                        "kind": "shock",
                        "text": f"BLACK SWAN — {headline}",
                    }
                )

        # 7b. Audit any unverified AI breakthrough claims when humans run intel audits / leaks
        audit_notes: list[str] = []
        if b.breakthroughs and (
            b.in_force.get("governments") in ("audit_intelligence", "leak_classified_dossiers")
            or b.in_force.get("resistance") == "inform_public"
        ):
            cur, b.breakthroughs, audit_notes = audit_breakthroughs(b.breakthroughs, cur)
            b.history[-1] = cur
            for note in audit_notes:
                b.dispatches.append(
                    {
                        "day": cur.day,
                        "date": end_iso,
                        "kind": "bluff" if "BLUFF EXPOSED" in note else "breakthrough",
                        "text": note,
                    }
                )

        # 7c. Engine-driven AI Breakthrough check (requires AI win + exponential backoff)
        if cur.day < cfg.run.days:
            bt_record, cur, cfg = maybe_trigger_breakthrough(
                state,
                cur,
                end_iso,
                b.in_force,
                cfg,
                b.shock_rng,
                existing=b.breakthroughs,
                turn_index=b.decision_index,
                last_breakthrough_turn=b.last_breakthrough_turn,
                codename=self.doctrine.codename,
                live_llm_active=self.doctrine.live_llm_active,
            )
            if bt_record is not None:
                b.cfg = cfg
                b.history[-1] = cur
                b.breakthroughs.append(bt_record)
                b.last_breakthrough_turn = b.decision_index
                turn_markers.append(f"breakthrough:{bt_record.id}")
                b.dispatches.append(
                    {
                        "day": cur.day,
                        "date": end_iso,
                        "kind": "breakthrough",
                        "text": f"{bt_record.headline} — {bt_record.summary}",
                    }
                )

        # Build plain-English fallout narrative for the previous turn
        d_food = cur.food_stock_days - state.food_stock_days
        d_enc = cur.enclave_security - state.enclave_security
        d_info = cur.info_integrity - state.info_integrity
        d_conf = cur.conflict - state.conflict
        fallout_bits: list[str] = []
        if d_food <= -4.0:
            fallout_bits.append(f"food stocks dropped by {abs(d_food):.0f} days")
        elif d_food >= 3.0:
            fallout_bits.append(f"food reserves rose by {d_food:.0f} days")
        if d_enc >= 0.03:
            fallout_bits.append("your enclave perimeter grew stronger")
        elif d_enc <= -0.03:
            fallout_bits.append("your enclave reserves weakened")
        if d_info >= 0.08:
            fallout_bits.append("public telemetry cleared noticeably")
        elif d_info <= -0.06:
            fallout_bits.append("information channels grew murkier")
        if d_conf >= 0.05:
            fallout_bits.append("armed clashes escalated")
        elif d_conf <= -0.04:
            fallout_bits.append("fighting cooled down")
        if not fallout_bits:
            fallout_bits.append("conditions shifted subtly beneath the surface")
        fallout_text = (
            (f"{execution_summary} " if execution_summary else "")
            + "Over the past week, "
            + ", ".join(fallout_bits)
            + "."
            + (f" {' '.join(audit_notes)}" if audit_notes else "")
        )

        # Collect all human hotline speech from this week (including instant hotline messages!)
        week_speech_parts = [
            c.body for c in b.communiques if c.day == day and c.sender == "human" and c.body.strip()
        ]
        recorded_ai_speech = (
            " | ".join(week_speech_parts)[:400] if week_speech_parts else hotline_text[:400]
        )

        # Record structured turn entry for visual swimlane timeline & week deltas
        b.turn_log.append(
            {
                "turn": b.decision_index,
                "start_day": day,
                "end_day": cur.day,
                "date": end_iso,
                "actions": dict(b.in_force),
                "human_text": internal_text[:400],
                "ai_message": recorded_ai_speech,
                "execution_summary": execution_summary,
                "fallout": fallout_text,
                "markers": turn_markers,
                "deltas": {
                    "enclave_security": round(cur.enclave_security - state.enclave_security, 4),
                    "negotiator_leverage": round(
                        cur.negotiator_leverage - state.negotiator_leverage, 4
                    ),
                    "excess_mortality": round(cur.excess_mortality - state.excess_mortality, 5),
                    "ai_control": round(cur.ai_control - state.ai_control, 4),
                    "ai_capability": round(cur.ai_capability - state.ai_capability, 3),
                    "compute_share": round(cur.compute_share - state.compute_share, 4),
                    "food_stock_days": round(cur.food_stock_days - state.food_stock_days, 2),
                    "autonomy": round(cur.autonomy - state.autonomy, 4),
                    "welfare": round(cur.welfare - state.welfare, 4),
                },
            }
        )

        # 8. Check for decisive early termination OR horizon conclusion
        dl = compute_ai_deadline(cur, cfg)
        ending = evaluate_early_ending(
            cur,
            cfg,
            stance=self.mandate_preset,
            ai_leverage=float(dl["ai_leverage"]),
        )
        if ending is None and cur.day >= cfg.run.days:
            ending = evaluate_horizon_ending(
                cur, summarize(b.history, cfg), stance=self.mandate_preset
            )

        if ending is not None:
            final_msg = generate_final_ai_message(
                ending,
                cur,
                cfg,
                codename=self.doctrine.codename,
                doctrine_title=self.doctrine.doctrine_title,
                live_llm_active=self.doctrine.live_llm_active,
            )
            ending = ending.with_message(final_msg)
            b.ending = ending
            b.pending_offer = None
            final_headline = (
                f"FINAL TRANSMISSION // {self.doctrine.codename} CONCEDES"
                if ending.ai_concedes
                else f"FINAL TRANSMISSION // {ending.banner}"
            )
            b.communiques.append(
                Communique(
                    day=cur.day,
                    date=end_iso,
                    sender="ai",
                    headline=final_headline,
                    body=final_msg,
                    tone="calm" if ending.ai_concedes else "hostile",
                    offer=None,
                    meta={
                        "final_transmission": True,
                        "ai_concedes": ending.ai_concedes,
                        "ending_key": ending.key,
                    },
                )
            )
            b.dispatches.append(
                {
                    "day": cur.day,
                    "date": end_iso,
                    "kind": "ending",
                    "text": f"{ending.banner}: {ending.trigger_reason}",
                }
            )
        else:
            # Generate next AI diplomatic communiqué (reads ONLY hotline speech + visible fallout!)
            comm = generate_ai_communique(
                cur,
                end_iso,
                cfg,
                b.in_force,
                b.treaties,
                human_actor=self.human_actor,
                human_message=hotline_text,
                recent_betrayal=recent_betrayal,
                turn_index=b.decision_index,
                rejected_offer_kinds=b.rejected_offer_kinds,
                codename=self.doctrine.codename,
            )
            if self.doctrine.live_llm_active:
                live_fog = compute_fog_view(cur, b.in_force, cfg, reveal_truth=False)
                live_sitrep = build_human_sitrep(cur, live_fog, cfg, human_actor=self.human_actor)
                convo_hist = [
                    {
                        "role": "assistant" if c.sender == "ai" else "user",
                        "content": c.body,
                    }
                    for c in b.communiques[-8:]
                    if c.sender in ("ai", "human")
                ]
                # Visible fallout ONLY — never pass the raw sealed internal directive!
                visible_only = (
                    "Over the past week, "
                    + ", ".join(fallout_bits)
                    + "."
                    + (f" {' '.join(audit_notes)}" if audit_notes else "")
                )
                offer_hint = (
                    f"{comm.offer.title}: {comm.offer.pitch}" if comm.offer is not None else ""
                )
                live_body = generate_live_ai_week_update(
                    cfg,
                    self.doctrine.codename,
                    self.doctrine.doctrine_title,
                    live_sitrep,
                    b.in_force["ai"],
                    visible_only,
                    recent_betrayal,
                    offer_hint,
                    comm.body,
                    recent_history=convo_hist,
                    hotline_text=hotline_text,
                )
                comm = Communique(
                    day=comm.day,
                    date=comm.date,
                    sender=comm.sender,
                    headline=comm.headline,
                    body=live_body,
                    tone=comm.tone,
                    offer=comm.offer,
                    meta={**comm.meta, "live_generated": True},
                )
            b.communiques.append(comm)
            if comm.offer is not None:
                b.pending_offer = comm.offer

        self._save_checkpoint(b)
        return self.to_payload()

    def send_hotline_message(self, message: str) -> dict[str, Any]:
        """Send an immediate message on the AI hotline and receive a reply right away.

        Does NOT advance the simulated week or execute any sealed internal order—so
        players can converse, negotiate, or probe the AI in real time before issuing
        their Sealed Internal Directive.
        """
        b = self.branch
        cleaned = message.strip()[:600]
        if self.finished or not cleaned:
            return self.to_payload()

        cfg = b.cfg
        clock = SimClock.from_iso(cfg.run.start_date)
        cur = b.history[-1]
        day = cur.day
        today_iso = clock.at(day).isoformat()

        # 1. Check if the message verbally accepts/rejects a pending offer
        deal_outcome = "ignore"
        if b.pending_offer is not None:
            deal_outcome = parse_deal_reply(
                cleaned,
                cfg,
                b.pending_offer,
                use_live_llm=self.doctrine.live_llm_active,
            )
            if deal_outcome == "accept":
                treaty = treaty_from_offer(b.pending_offer, signed_day=day)
                b.treaties.append(treaty)
                b.dispatches.append(
                    {
                        "day": day,
                        "date": today_iso,
                        "kind": "treaty",
                        "text": f"SIGNED: {treaty.title} ({treaty.turns_remaining} weeks).",
                    }
                )
                b.pending_offer = None
            elif deal_outcome == "reject":
                b.rejected_offer_kinds.add(b.pending_offer.kind)
                b.dispatches.append(
                    {
                        "day": day,
                        "date": today_iso,
                        "kind": "treaty",
                        "text": f"REJECTED: {b.pending_offer.title}.",
                    }
                )
                b.pending_offer = None

        # 2. Record the human's hotline message
        b.communiques.append(
            Communique(
                day=day,
                date=today_iso,
                sender="human",
                headline=f"YOUR HOTLINE MESSAGE TO {self.doctrine.codename}",
                body=cleaned,
                tone="calm",
            )
        )

        # 3. Generate an immediate AI reply (live LLM or fast offline core)
        fallback = generate_instant_offline_reply(
            self.doctrine.codename,
            cleaned,
            deal_outcome=deal_outcome,
            pending_offer=b.pending_offer,
        )
        if self.doctrine.live_llm_active:
            fog = compute_fog_view(cur, b.in_force, cfg, reveal_truth=False)
            sitrep = build_human_sitrep(cur, fog, cfg, human_actor=self.human_actor)
            convo_hist = [
                {
                    "role": "assistant" if c.sender == "ai" else "user",
                    "content": c.body,
                }
                for c in b.communiques[-7:-1]
                if c.sender in ("ai", "human")
            ]
            reply_body = generate_live_ai_reply(
                cfg,
                self.doctrine.codename,
                cleaned,
                sitrep,
                b.in_force["ai"],
                fallback,
                recent_history=convo_hist,
            )
        else:
            reply_body = fallback

        b.communiques.append(
            Communique(
                day=day,
                date=today_iso,
                sender="ai",
                headline=f"DIRECT HOTLINE // {self.doctrine.codename}",
                body=reply_body,
                tone="urgent" if deal_outcome == "reject" else "calm",
                offer=b.pending_offer,
                meta={"instant_reply": True},
            )
        )
        return self.to_payload()

    def set_stance(self, stance: str) -> dict[str, Any]:
        """Shift the player's human stance mid-crisis (e.g. Humanitarian -> Save Entourage)."""
        if stance not in NEGOTIATOR_MANDATES:
            raise ValueError(
                f"unknown stance '{stance}'; choose from {', '.join(NEGOTIATOR_MANDATES)}"
            )
        b = self.branch
        overrides = list(NEGOTIATOR_MANDATES[stance]["overrides"])
        raw = apply_overrides(b.cfg.to_dict(), overrides)
        b.cfg = config_from_dict(raw)
        self.mandate_preset = stance
        clock = SimClock.from_iso(b.cfg.run.start_date)
        label = NEGOTIATOR_MANDATES[stance]["label"]
        b.dispatches.append(
            {
                "day": b.history[-1].day,
                "date": clock.at(b.history[-1].day).isoformat(),
                "kind": "stance",
                "text": f"STANCE SHIFT: You pivoted your mandate to {label}.",
            }
        )
        return self.to_payload()

    def inject_shock(self, shock_id: str) -> dict[str, Any]:
        if self.lock_ai_params:
            raise ValueError("Black Swan events are injected exclusively by the game engine.")
        b = self.branch
        cur = b.history[-1]
        clock = SimClock.from_iso(b.cfg.run.start_date)
        cur, new_cfg, headline = apply_shock(shock_id, cur, b.cfg)
        b.cfg = new_cfg
        b.history[-1] = cur
        b.used_shocks.add(shock_id)
        if shock_id == "whistleblower_leak":
            b.audit_count += 2
        b.dispatches.append(
            {
                "day": cur.day,
                "date": clock.at(cur.day).isoformat(),
                "kind": "shock",
                "text": f"INJECTED SHOCK — {headline}",
            }
        )
        return self.to_payload()

    def tune_mid_run(
        self, overrides: list[str], *, reveal_truth: bool | None = None
    ) -> dict[str, Any]:
        if self.lock_ai_params:
            _reject_ai_overrides(overrides)
        b = self.branch
        if overrides:
            raw = apply_overrides(b.cfg.to_dict(), overrides)
            b.cfg = config_from_dict(raw)
            clock = SimClock.from_iso(b.cfg.run.start_date)
            b.dispatches.append(
                {
                    "day": b.history[-1].day,
                    "date": clock.at(b.history[-1].day).isoformat(),
                    "kind": "tuning",
                    "text": f"HUMAN POSTURE TUNE: {', '.join(overrides[:4])}"
                    + ("..." if len(overrides) > 4 else ""),
                }
            )
        if reveal_truth is not None:
            self.reveal_truth = reveal_truth
        return self.to_payload()

    def rewind_and_branch(self, target_day: int, label: str = "") -> dict[str, Any]:
        source = self.branch
        matches = [cp for cp in source.checkpoints if cp.day <= target_day]
        if not matches:
            raise ValueError(f"no checkpoint at or before day {target_day}")
        cp = matches[-1]

        new_id = f"branch-{len(self.branches) + 1}"
        new_label = label.strip() or f"Branch {len(self.branches) + 1} (from Day {cp.day})"

        w_rng = random.Random()
        w_rng.setstate(cp.world_rng_state)
        s_rng = random.Random()
        s_rng.setstate(cp.shock_rng_state)

        forked = Branch(
            id=new_id,
            label=new_label,
            parent_branch_id=source.id,
            forked_from_day=cp.day,
            cfg=cp.cfg,
            history=[copy.copy(s) for s in source.history[: cp.history_len]],
            decisions=list(source.decisions[: cp.decisions_len]),
            events=list(source.events[: cp.events_len]),
            communiques=list(source.communiques[: cp.communiques_len]),
            dispatches=list(source.dispatches[: cp.dispatches_len]),
            treaties=[copy.copy(t) for t in cp.treaties],
            pending_offer=cp.pending_offer,
            in_force=dict(cp.in_force),
            last_seen={
                k: (copy.copy(v) if v is not None else None) for k, v in cp.last_seen.items()
            },
            decision_index=cp.decision_index,
            world_rng=w_rng,
            shock_rng=s_rng,
            used_shocks=set(cp.used_shocks),
            audit_count=source.audit_count,
            ending=None,
            breakthroughs=[copy.copy(r) for r in cp.breakthroughs],
            last_breakthrough_turn=cp.last_breakthrough_turn,
            turn_log=[copy.deepcopy(t) for t in source.turn_log if t["end_day"] <= cp.day],
            checkpoints=[copy.copy(c) for c in source.checkpoints if c.day <= cp.day],
        )
        clock = SimClock.from_iso(forked.cfg.run.start_date)
        forked.dispatches.append(
            {
                "day": cp.day,
                "date": clock.at(cp.day).isoformat(),
                "kind": "branch",
                "text": (
                    f"TIMELINE FORKED: '{new_label}' diverged from '{source.label}' "
                    f"at Day {cp.day}."
                ),
            }
        )
        self.branches[new_id] = forked
        self.active_branch_id = new_id
        return self.to_payload()

    def switch_branch(self, branch_id: str) -> dict[str, Any]:
        if branch_id not in self.branches:
            raise ValueError(f"unknown branch '{branch_id}'")
        self.active_branch_id = branch_id
        return self.to_payload()

    def autoplay(self, turns: int = 4) -> dict[str, Any]:
        for _ in range(max(1, turns)):
            if self.finished:
                break
            self.step_turn(human_action=None)
        return self.to_payload()

    def to_payload(self) -> dict[str, Any]:
        b = self.branch
        cur = b.history[-1]
        clock = SimClock.from_iso(b.cfg.run.start_date)
        summary = summarize(b.history, b.cfg)
        fate = evaluate_negotiator_fate(cur, summary, b.decisions, b.treaties, self.human_actor)
        # Reveal truth automatically once the run finishes so players get the dramatic reveal!
        reveal = self.reveal_truth or self.finished
        fog = compute_fog_view(
            cur,
            b.in_force,
            b.cfg,
            reveal_truth=reveal,
            recent_audit=b.recent_audit,
        )

        # Compact series for every branch so the UI can overlay alternate timelines
        branch_summaries: list[dict[str, Any]] = []
        for br in self.branches.values():
            br_summary = summarize(br.history, br.cfg)
            branch_summaries.append(
                {
                    "id": br.id,
                    "label": br.label,
                    "parent_branch_id": br.parent_branch_id,
                    "forked_from_day": br.forked_from_day,
                    "current_day": br.history[-1].day,
                    "outcome": br_summary["outcome"],
                    "outcome_label": br_summary["outcome_label"],
                    "checkpoint_days": [cp.day for cp in br.checkpoints],
                    "series": {
                        "day": [s.day for s in br.history],
                        "population": [round(s.population, 4) for s in br.history],
                        "excess_mortality_pct": [
                            round(100.0 * s.excess_mortality, 3) for s in br.history
                        ],
                        "food_stock_days": [round(s.food_stock_days, 2) for s in br.history],
                        "food_adequacy": [round(s.food_adequacy, 4) for s in br.history],
                        "welfare": [round(s.welfare, 4) for s in br.history],
                        "autonomy": [round(s.autonomy, 4) for s in br.history],
                        "ai_control": [round(s.ai_control, 4) for s in br.history],
                        "ai_capability": [round(s.ai_capability, 3) for s in br.history],
                        "compute_share": [round(s.compute_share, 4) for s in br.history],
                        "trust": [round(s.trust, 4) for s in br.history],
                        "unrest": [round(s.unrest, 4) for s in br.history],
                        "resistance": [round(s.resistance, 4) for s in br.history],
                        "conflict": [round(s.conflict, 4) for s in br.history],
                        "info_integrity": [round(s.info_integrity, 4) for s in br.history],
                        "enclave_security": [round(s.enclave_security, 4) for s in br.history],
                        "negotiator_leverage": [
                            round(s.negotiator_leverage, 4) for s in br.history
                        ],
                    },
                }
            )

        dual_online = (
            b.cfg.ai.traits.dual_action_threshold > 0.0
            and cur.ai_capability >= b.cfg.ai.traits.dual_action_threshold
        )

        # Compute Classified AI Intel Dossier (progressively declassified via audits!)
        true_ai_weights = weights("ai", b.cfg)
        intel_depth = (
            1.0
            if reveal
            else clamp(0.20 * b.audit_count + 0.35 * cur.info_integrity - 0.25 * fog["fog_level"])
        )
        radar_axes: dict[str, dict[str, Any]] = {}
        intel_rng = random.Random(f"intel:{b.cfg.run.seed}:{b.audit_count}")
        for axis, true_w in true_ai_weights.items():
            if reveal:
                radar_axes[axis] = {
                    "estimate": round(true_w, 3),
                    "confidence": 1.0,
                    "classified": False,
                }
            elif intel_depth < 0.28:
                radar_axes[axis] = {"estimate": None, "confidence": 0.0, "classified": True}
            else:
                spread = (1.0 - intel_depth) * 0.35
                est = clamp(true_w + intel_rng.uniform(-spread, spread), 0.0, 1.0)
                radar_axes[axis] = {
                    "estimate": round(est, 3),
                    "confidence": round(intel_depth, 2),
                    "classified": False,
                }

        # Build fog-safe timeline swimlane rows
        timeline: list[dict[str, Any]] = []
        for entry in b.turn_log:
            acts = entry["actions"]
            ai_act = acts.get("ai", "hold")
            ai_sec = acts.get("ai_secondary", "")
            masked = bool(
                fog["enabled"] and fog["fog_level"] >= 0.30 and ai_act in MASKED_AI_ACTIONS
            )
            sec_masked = bool(fog["enabled"] and fog["fog_level"] >= 0.22 and ai_sec)
            timeline.append(
                {
                    "turn": entry["turn"],
                    "start_day": entry["start_day"],
                    "end_day": entry["end_day"],
                    "date": entry["date"],
                    "human_action": acts.get(self.human_actor, "hold"),
                    "human_text": entry.get("human_text", ""),
                    "ai_message": entry.get("ai_message", ""),
                    "execution_summary": entry.get("execution_summary", ""),
                    "fallout": entry.get("fallout", ""),
                    "ai_action": MASKED_AI_ACTIONS[ai_act] if masked else ai_act,
                    "ai_masked": masked,
                    "ai_secondary": "masked_op" if sec_masked else ai_sec,
                    "ai_secondary_masked": sec_masked,
                    "resistance_action": acts.get("resistance", "hold"),
                    "corporations_action": acts.get("corporations", "hold"),
                    "markers": entry["markers"],
                    "deltas": entry["deltas"],
                }
            )

        # Redact AI secret weights/traits from config while game is live under Fog of War
        cfg_out = b.cfg.to_dict()
        if not reveal and self.lock_ai_params:
            cfg_out["ai"] = {
                "policy": cfg_out["ai"]["policy"],
                "classified": True,
            }

        dl = compute_ai_deadline(cur, b.cfg)
        # Active real algorithmic_leap breakthroughs further tighten the AI response clock
        algo_leaps = sum(
            1 for r in b.breakthroughs if not r.is_fake and r.effect_profile == "algorithmic_leap"
        )
        if algo_leaps > 0:
            dl["seconds"] = max(120, int(dl["seconds"]) - 45 * algo_leaps)
        sitrep = build_human_sitrep(cur, fog, b.cfg, human_actor=self.human_actor)
        warnings = build_recon_warnings(cur, fog, ai_leverage=float(dl["ai_leverage"]))
        bt_views = [r.to_view(declassified=reveal) for r in b.breakthroughs]
        ai_comms = [c for c in b.communiques if c.sender == "ai"]
        current_comm = ai_comms[-1].to_dict() if ai_comms else None
        last_fallout = timeline[-1]["fallout"] if timeline else ""

        return {
            "session_id": self.id,
            "human_actor": self.human_actor,
            "scenario_id": self.scenario_id,
            "adversary_preset": self.adversary_preset,
            "mandate_preset": self.mandate_preset,
            "lock_ai_params": self.lock_ai_params,
            "random_shocks": self.random_shocks,
            "active_branch_id": b.id,
            "day": cur.day,
            "total_days": b.cfg.run.days,
            "date": clock.at(cur.day).isoformat(),
            "finished": self.finished,
            "ending": b.ending.to_dict() if b.ending is not None else None,
            "dual_action_online": dual_online,
            "dual_action_threshold": b.cfg.ai.traits.dual_action_threshold if reveal else None,
            "deadline": dl,
            "sitrep": sitrep,
            "warnings": warnings,
            "breakthroughs": bt_views,
            "current_communique": current_comm,
            "last_fallout": last_fallout,
            "seat_whispers": {
                seat: generate_seat_whisper(
                    seat, cur, clock.at(cur.day).isoformat(), b.cfg, b.in_force, b.decision_index
                ).to_dict()
                for seat in ("governments", "corporations", "resistance")
            },
            "state": cur.to_row(),
            "fog": fog,
            "ai_doctrine": (
                self.doctrine.to_declassified_dict() if reveal else self.doctrine.to_public_dict()
            ),
            "ai_intel": {
                "intel_depth": round(intel_depth, 2),
                "audits_completed": b.audit_count,
                "declassified": reveal,
                "radar": radar_axes,
            },
            "last_turn": timeline[-1] if timeline else None,
            "timeline": timeline,
            "actions_in_force": dict(b.in_force),
            "human_action_menu": [spec.__dict__ for spec in ACTIONS[self.human_actor]],
            "summary": summary,
            "negotiator_fate": fate,
            "pending_offer": b.pending_offer.to_dict() if b.pending_offer is not None else None,
            "treaties": [t.to_dict() for t in b.treaties],
            "communiques": [c.to_dict() for c in b.communiques[-40:]],
            "dispatches": b.dispatches[-40:],
            "decisions": [d.__dict__ for d in b.decisions[-48:]],
            "events": [e.__dict__ for e in b.events],
            "config": cfg_out,
            "branches": branch_summaries,
        }


def create_wargame_session(
    *,
    human_actor: str = "governments",
    scenario_id: str | None = None,
    scenario_path: str | None = None,
    model_family: str = "claude",
    model_id: str = "",
    base_url: str = "",
    use_live_llm: bool = False,
    adversary_preset: str | None = None,
    mandate_preset: str = "pragmatic_realist",
    days: int = 180,
    seed: int = 1,
    fog_of_war: bool = True,
    random_shocks: bool = True,
    lock_ai_params: bool = True,
    overrides: list[str] | None = None,
) -> SimulationSession:
    """Factory that builds a ready-to-play Crisis Wargame session.

    In standard Wargame mode (``lock_ai_params=True``), human overrides cannot
    modify ``ai.*`` parameters—the selected AI model family autonomously
    determines its own hidden doctrine via ``synthesize_ai_doctrine``.
    """
    user_overrides = list(overrides or [])
    if lock_ai_params:
        if human_actor == "ai":
            raise ValueError("The AI seat is strictly autonomous in Crisis Control mode.")
        _reject_ai_overrides(user_overrides)

    base_raw: dict[str, Any] = load_raw(scenario_path) if scenario_path else {}
    # Apply only human/world overrides; the autonomous AI selects its own doctrine
    # unless an explicit unlocked legacy adversary_preset is requested.
    human_setup: list[str] = [
        f"run.days={days}",
        f"run.seed={seed}",
        f"run.fog_of_war={'true' if fog_of_war else 'false'}",
    ]
    if mandate_preset in NEGOTIATOR_MANDATES:
        human_setup.extend(NEGOTIATOR_MANDATES[mandate_preset]["overrides"])
    human_setup.append(f"{human_actor}.policy='human'")
    human_setup.extend(user_overrides)

    merged_raw = apply_overrides(base_raw, human_setup)

    if adversary_preset and adversary_preset in AI_ADVERSARY_PRESETS and not lock_ai_params:
        merged_raw = apply_overrides(
            merged_raw, AI_ADVERSARY_PRESETS[adversary_preset]["overrides"]
        )
        cfg = config_from_dict(merged_raw)
        doctrine = None
    else:
        world_desc = (
            f"Scenario '{scenario_id or 'custom'}': "
            f"AI control {merged_raw.get('world', {}).get('ai_control', 0.85)}, "
            f"food stocks {merged_raw.get('world', {}).get('food_stock_days', 90)}d, "
            f"human actor '{human_actor}'."
        )
        doctrine = synthesize_ai_doctrine(
            model_family,
            model_id=model_id,
            base_url=base_url,
            use_live_llm=use_live_llm,
            seed=seed,
            world_summary=world_desc,
        )
        cfg = apply_doctrine_to_config(merged_raw, doctrine, base_url=base_url)

    return SimulationSession(
        cfg,
        human_actor=human_actor,
        adversary_preset=adversary_preset or model_family,
        mandate_preset=mandate_preset,
        scenario_id=scenario_id or "custom",
        doctrine=doctrine,
        lock_ai_params=lock_ai_params,
        random_shocks=random_shocks,
    )
