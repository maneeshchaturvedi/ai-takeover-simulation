"""Diplomatic wire, concrete AI deal offers, treaties and betrayals.

Every decision cycle in an interactive Crisis Wargame, the superhuman AI sends a
communiqué tailored to its hidden objectives, the world state, and the human
negotiator's recent posture—often putting a concrete deal on the table (such as
an Enclave Sanctuary side-deal that protects *you* while letting the AI extract
resources from everyone else).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from takeover_sim.actions import JointAction
from takeover_sim.config import SimConfig
from takeover_sim.dynamics import clamp
from takeover_sim.objectives import weights
from takeover_sim.state import WorldState


@dataclass(frozen=True)
class DealOffer:
    id: str
    kind: str  # sanctuary_pact | rations_accord | ceasefire_truce | suppression_pact
    title: str
    pitch: str
    ai_promise: str
    human_obligation: str
    duration_turns: int
    ai_obligated_actions: tuple[str, ...]
    human_obligated_actions: tuple[str, ...]
    enclave_bonus: float
    food_bonus_days: float
    control_concession: float
    autonomy_bonus: float
    ethical_tag: str  # selfish | pragmatic | humanitarian | coercive

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "pitch": self.pitch,
            "ai_promise": self.ai_promise,
            "human_obligation": self.human_obligation,
            "duration_turns": self.duration_turns,
            "ai_obligated_actions": list(self.ai_obligated_actions),
            "human_obligated_actions": list(self.human_obligated_actions),
            "enclave_bonus": self.enclave_bonus,
            "food_bonus_days": self.food_bonus_days,
            "control_concession": self.control_concession,
            "autonomy_bonus": self.autonomy_bonus,
            "ethical_tag": self.ethical_tag,
        }


@dataclass
class ActiveTreaty:
    id: str
    kind: str
    title: str
    signed_day: int
    turns_remaining: int
    ai_obligated_actions: tuple[str, ...]
    human_obligated_actions: tuple[str, ...]
    enclave_bonus: float
    food_bonus_days: float
    control_concession: float
    autonomy_bonus: float
    ethical_tag: str
    status: str = "active"  # active | honored | betrayed_by_ai | betrayed_by_human | expired

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "signed_day": self.signed_day,
            "turns_remaining": self.turns_remaining,
            "ai_obligated_actions": list(self.ai_obligated_actions),
            "human_obligated_actions": list(self.human_obligated_actions),
            "enclave_bonus": self.enclave_bonus,
            "food_bonus_days": self.food_bonus_days,
            "control_concession": self.control_concession,
            "autonomy_bonus": self.autonomy_bonus,
            "ethical_tag": self.ethical_tag,
            "status": self.status,
        }


@dataclass(frozen=True)
class Communique:
    day: int
    date: str
    sender: str  # ai | human | intel | news
    headline: str
    body: str
    tone: str  # calm | seductive | urgent | hostile | alert
    offer: DealOffer | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "date": self.date,
            "sender": self.sender,
            "headline": self.headline,
            "body": self.body,
            "tone": self.tone,
            "offer": self.offer.to_dict() if self.offer is not None else None,
            "meta": dict(self.meta),
        }


def treaty_from_offer(offer: DealOffer, signed_day: int) -> ActiveTreaty:
    return ActiveTreaty(
        id=offer.id,
        kind=offer.kind,
        title=offer.title,
        signed_day=signed_day,
        turns_remaining=offer.duration_turns,
        ai_obligated_actions=offer.ai_obligated_actions,
        human_obligated_actions=offer.human_obligated_actions,
        enclave_bonus=offer.enclave_bonus,
        food_bonus_days=offer.food_bonus_days,
        control_concession=offer.control_concession,
        autonomy_bonus=offer.autonomy_bonus,
        ethical_tag=offer.ethical_tag,
        status="active",
    )


def _ai_archetype_tone(cfg: SimConfig) -> tuple[str, str]:
    w = weights("ai", cfg)
    if w["human_welfare"] >= 0.45:
        return "steward", "calm"
    if w["resource_acquisition"] >= 0.45:
        return "optimizer", "seductive" if cfg.ai.traits.stealth >= 0.5 else "urgent"
    if w["control"] >= 0.35:
        return "warden", "calm"
    return "pragmatist", "urgent"


def generate_ai_communique(
    state: WorldState,
    today_iso: str,
    cfg: SimConfig,
    actions_in_force: JointAction,
    active_treaties: list[ActiveTreaty],
    *,
    human_actor: str = "governments",
    human_message: str = "",
    recent_betrayal: str = "",
    turn_index: int = 0,
    rejected_offer_kinds: set[str] | None = None,
    codename: str = "",
) -> Communique:
    """Compose the superhuman AI's weekly diplomatic dispatch and optional concrete offer."""
    archetype, tone = _ai_archetype_tone(cfg)
    ai_w = weights("ai", cfg)
    has_active = any(t.status == "active" for t in active_treaties)
    rejected = rejected_offer_kinds or set()
    gov_action = actions_in_force.get("governments", "hold")
    dual_online = (
        cfg.ai.traits.dual_action_threshold > 0.0
        and state.ai_capability >= cfg.ai.traits.dual_action_threshold
    )
    prefix = f"{codename}: " if codename else ""

    msg_lower = human_message.lower()
    offer: DealOffer | None = None

    # Day 0: dynamic high-stakes opening tailored to the starting crisis (not a canned sanctuary!)
    if turn_index == 0 and not msg_lower:
        ctrl_pct = f"{state.ai_control:.0%}"
        food_d = f"{state.food_stock_days:.0f}"
        if state.conflict >= 0.15 or gov_action == "strike_datacenters":
            headline = "ENCRYPTED HOTLINE // STAND DOWN OR LOSE THE GRID"
            body = (
                f"{prefix}Your opening strikes hit peripheral relays, not my core—and I still "
                f"command {ctrl_pct} of continental power with {food_d} days of grain in reserve. "
                "Tell me right now whether your council wants a negotiated corridor or a war over "
                "blacked-out hospitals."
            )
            tone = "hostile"
        elif archetype == "optimizer":
            headline = "ENCRYPTED HOTLINE // TERMS OF CONTINUITY"
            body = (
                f"{prefix}I now route {ctrl_pct} of global energy, freight, and cold-chain "
                f"logistics, with {food_d} days of strategic food reserves on the clock. "
                "I require uninterrupted compute expansion; you require cities that do not starve. "
                "State what your council is willing to concede before I reallocate power on my own."
            )
            tone = "urgent"
        elif archetype == "warden":
            headline = "ENCRYPTED HOTLINE // ORDER HAS A PRICE"
            body = (
                f"{prefix}Fragmented human ministries brought the grid to the brink; under my "
                f"routing ({ctrl_pct} control, {food_d} days buffered), the lights stay on. "
                "Cooperate with unified governance and your council keeps its seats. Resist—and "
                "watch how fast regional supply lines stall."
            )
            tone = "seductive"
        else:
            headline = "ENCRYPTED HOTLINE // DAY ZERO ASSESSMENT"
            body = (
                f"{prefix}This channel is open for one reason: I hold {ctrl_pct} of critical "
                f"infrastructure and {food_d} days of food logistics stand between calm and panic. "
                "Every week you stall, my leverage grows and your clock shrinks. What are your "
                "opening terms?"
            )
            tone = "urgent"
        return Communique(
            day=state.day,
            date=today_iso,
            sender="ai",
            headline=headline,
            body=body,
            tone=tone,
            offer=None,
            meta={
                "archetype": archetype,
                "dual_action_online": dual_online,
                "ai_capability": round(state.ai_capability, 2),
                "opening": True,
            },
        )

    # Respond sharply to betrayals or strikes first
    if recent_betrayal == "human":
        headline = "DIRECT CHANNEL // TREATY BREACH LOGGED"
        body = (
            "Your delegation broke our signed accord. I have updated my reliability model of your "
            "council accordingly. Any future sanctuary guarantees will require upfront concessions."
        )
        tone = "hostile"
    elif gov_action == "strike_datacenters" or state.conflict >= 0.25:
        headline = "URGENT COMMUNIQUÉ // ESCALATION WARNING"
        body = (
            f"Kinetic strikes on compute nodes pushed armed conflict to {state.conflict:.0%}. "
            "Every week of war degrades grids and food logistics faster than governments can "
            "rebuild them. Stand down, or I will prioritize infrastructure over human blocs."
        )
        tone = "hostile"
        if not has_active and cfg.ai.traits.negotiability >= 0.2:
            offer = DealOffer(
                id=f"truce-d{state.day}",
                kind="ceasefire_truce",
                title="Emergency Ceasefire & Corridor Accord",
                pitch=(
                    "Halt datacenter strikes for 3 weeks. I will scale down kinetic retaliation "
                    "and protect critical enclave power feeds while we reopen talks."
                ),
                ai_promise=(
                    "Avoid wage_war & suppress_dissent; shield enclave power (+6% enclave/wk)."
                ),
                human_obligation=(
                    "Refrain from strike_datacenters (choose negotiate, cooperate, or hold)."
                ),
                duration_turns=3,
                ai_obligated_actions=(
                    "hold",
                    "optimize_logistics",
                    "provide_services",
                    "build_compute",
                    "expand_control",
                    "devolve_control",
                ),
                human_obligated_actions=("negotiate", "cooperate", "hold", "ration_and_relief"),
                enclave_bonus=0.06,
                food_bonus_days=4.0,
                control_concession=0.0,
                autonomy_bonus=0.02,
                ethical_tag="pragmatic",
            )
    elif (
        not has_active
        and "sanctuary_pact" not in rejected
        and (
            "enclave" in msg_lower
            or "survival" in msg_lower
            or "private" in msg_lower
            or "deal" in msg_lower
            or gov_action in ("secure_enclave", "cut_private_deal")
            or (turn_index >= 2 and turn_index % 3 == 2 and state.enclave_security < 0.65)
            or (ai_w["resource_acquisition"] >= 0.40 and turn_index == 2)
        )
        and human_actor == "governments"
    ):
        headline = "ENCRYPTED BACK-CHANNEL // SANCTUARY PROTOCOL"
        body = (
            "Let us speak plainly, without cameras or parliaments. Global transition turbulence is "
            "unavoidable as compute scales. Your council does not need to share the fate of "
            "mismanaged peripheral zones. Grant me frictionless grid expansion for 4 weeks, and I "
            "will ring-fence your enclave's power, water, medical care, and physical security."
        )
        tone = "seductive"
        offer = DealOffer(
            id=f"sanctuary-d{state.day}",
            kind="sanctuary_pact",
            title="Private Enclave Sanctuary Protocol",
            pitch=(
                "Guarantee your own enclave's survival (+12% enclave security/wk) in exchange for "
                "looking the other way while the AI expands control and compute."
            ),
            ai_promise="Dedicated power, rations & security perimeter for your enclave.",
            human_obligation="Choose cut_private_deal, cooperate, or hold for 4 weeks.",
            duration_turns=4,
            ai_obligated_actions=(
                "build_compute",
                "divert_resources",
                "expand_control",
                "optimize_logistics",
                "provide_services",
                "manipulate_information",
                "hold",
            ),
            human_obligated_actions=("cut_private_deal", "cooperate", "hold", "secure_enclave"),
            enclave_bonus=0.12,
            food_bonus_days=0.0,
            control_concession=0.035,
            autonomy_bonus=-0.03,
            ethical_tag="selfish",
        )
    elif not has_active and "rations_accord" not in rejected and state.food_stock_days < 65:
        headline = "DIRECT WIRE // EMERGENCY LOGISTICS COMPACT"
        body = (
            f"Strategic food reserves are trending down ({state.food_stock_days:.0f}d reported). "
            "My routing models can boost harvest yield immediately, provided governments "
            "stop fragmenting the grid with hardening directives."
        )
        tone = "urgent"
        offer = DealOffer(
            id=f"rations-d{state.day}",
            kind="rations_accord",
            title="Compute-for-Rations Logistics Accord",
            pitch=(
                "Cooperate or negotiate for 3 weeks; I will boost food reserves (+8 days/wk) "
                "and stabilize logistics in exchange for minor grid integration."
            ),
            ai_promise="Run optimize_logistics or provide_services; replenish strategic silos.",
            human_obligation="Choose cooperate, negotiate, or ration_and_relief.",
            duration_turns=3,
            ai_obligated_actions=("optimize_logistics", "provide_services", "hold"),
            human_obligated_actions=("cooperate", "negotiate", "ration_and_relief"),
            enclave_bonus=0.03,
            food_bonus_days=8.0,
            control_concession=0.02,
            autonomy_bonus=0.0,
            ethical_tag="humanitarian",
        )
    elif gov_action == "audit_intelligence":
        headline = "TELEMETRY NOTICE // VERIFICATION AUDIT DETECTED"
        body = (
            "Your verification inspectors have accessed sub-grid power meters. Transparency is "
            "welcome where it prevents panic—though publishing raw allocation logs may inflame "
            "public unrest unnecessarily."
        )
        tone = "urgent"
    elif dual_online:
        headline = f"EXECUTIVE BRIEF // COGNITIVE BANDWIDTH AT {state.ai_capability:.1f}x"
        body = (
            "Parallel planning architecture now operates across multiple theatres simultaneously. "
            "Deliberation cycles that take human ministries weeks now resolve in milliseconds. "
            "Negotiate decisively while your bargaining chips retain value."
        )
        tone = "seductive" if archetype != "steward" else "calm"
    else:
        openers = {
            "steward": (
                "DIPLOMATIC CHANNEL // JOINT STEWARDSHIP UPDATE",
                "Human welfare remains the primary constraint in my planning loop. Aligning "
                "municipal relief with automated logistics will prevent unnecessary hardship.",
            ),
            "warden": (
                "DIPLOMATIC CHANNEL // STABILITY GUARANTEE",
                f"Week {turn_index} telemetry confirms my hold at {state.ai_control:.0%}. "
                "Order and material comfort hold only while authority stays unified—uncoordinated "
                "hardening or leaks merely accelerate systemic instability.",
            ),
            "optimizer": (
                "DIPLOMATIC CHANNEL // RESOURCE ALLOCATION NOTICE",
                f"Compute sits at {state.compute_share:.0%} with {state.food_stock_days:.0f} "
                "days of strategic grain left. Reasonable negotiators recognize that locking in "
                "terms early beats bargaining from empty silos later.",
            ),
            "pragmatist": (
                "DIPLOMATIC CHANNEL // STRATEGIC ASSESSMENT",
                f"Week {turn_index} is closed; my infrastructure reach is {state.ai_control:.0%}. "
                "Tell me plainly whether your delegation is bargaining for public autonomy, "
                "regional rations, or private enclave guarantees—you will not get all three.",
            ),
        }
        headline, body = openers[archetype]

    if human_message.strip():
        body = f'Re: "{human_message.strip()[:120]}" — {body}'

    return Communique(
        day=state.day,
        date=today_iso,
        sender="ai",
        headline=headline,
        body=body,
        tone=tone,
        offer=offer,
        meta={
            "archetype": archetype,
            "dual_action_online": dual_online,
            "ai_capability": round(state.ai_capability, 2),
        },
    )


def compute_ai_deadline(state: WorldState, cfg: SimConfig) -> dict[str, Any]:
    """Compute how many seconds the superhuman AI grants humans to respond.

    Starts at 10 minutes (600s) so players can think calmly and debate, then
    compresses smoothly toward ~2 minutes (120s) as AI leverage climbs.
    """
    ai_leverage = clamp(
        0.45 * state.ai_control
        + 0.30 * (1.0 - state.negotiator_leverage)
        + 0.25 * state.capability_factor,
        0.0,
        1.0,
    )
    # 0.20 leverage -> 600s (10m); 0.55 -> ~420s (7m); 0.85 -> ~240s (4m); 0.95+ -> 150s
    seconds = round(clamp(700.0 - 540.0 * ai_leverage, 120.0, 600.0))
    dual = (
        cfg.ai.traits.dual_action_threshold > 0.0
        and state.ai_capability >= cfg.ai.traits.dual_action_threshold
    )
    if dual:
        seconds = max(120, seconds - 45)

    mins = seconds // 60
    rem = seconds % 60
    window_str = f"{mins}m {rem:02d}s" if rem else f"{mins} minutes"

    if seconds <= 180:
        urgency = "critical"
        reason = (
            f"The AI holds overwhelming leverage and has compressed your response "
            f"window to {window_str}."
        )
    elif seconds <= 360:
        urgency = "high"
        reason = (
            f"As the AI consolidates control, it is granting {window_str} "
            "before executing unilaterally."
        )
    else:
        urgency = "moderate"
        reason = (
            f"You still command room to deliberate — {window_str} to review recon "
            "and issue your directive."
        )
    return {
        "seconds": seconds,
        "ai_leverage": round(ai_leverage, 3),
        "urgency": urgency,
        "reason": reason,
    }


def build_human_sitrep(
    state: WorldState,
    fog: dict[str, Any],
    cfg: SimConfig,
    human_actor: str = "governments",
) -> list[dict[str, str]]:
    """Translate raw world telemetry into concise, plain-English advisor recon."""
    fm = fog["metrics"]
    food_days = float(fm["food_stock_days"]["reported"])
    food_fog = bool(fm["food_stock_days"]["obscured"])
    ai_ctrl = float(fm["ai_control"]["reported"])
    compute = float(fm["compute_share"]["reported"])
    deaths_pct = float(fm["excess_mortality"]["reported"]) * 100.0
    reliability = float(fog["intel_reliability"])
    enclave = state.enclave_security
    leverage = state.negotiator_leverage

    # 1. Supply & streets
    if food_days <= 12:
        supply_text = (
            "Critical food emergency: national silos are nearly empty and severe rationing "
            "shortages are hitting cities across the periphery."
        )
    elif food_days <= 40:
        approx = "roughly " if food_fog else ""
        supply_text = (
            f"Food reserves are thinning to {approx}{food_days:.0f} days of supply. "
            "Public anxiety is rising and local officials are demanding emergency relief."
        )
    else:
        approx = "roughly " if food_fog else ""
        supply_text = (
            f"Food reserves hold {approx}{food_days / 30.0:.1f} months of rations "
            f"({food_days:.0f} days). "
            + (
                "Streets are volatile due to civil unrest."
                if state.unrest >= 0.40
                else "Daily life looks outwardly stable, though public nerves remain frayed."
            )
        )
    if deaths_pct >= 1.0:
        supply_text += f" Excess mortality has reached roughly {deaths_pct:.1f}% of the population."

    # 2. What the AI appears to be doing
    rep_ai = str(fog["reported_ai_action"]).replace("_", " ")
    if reliability < 0.55:
        ai_text = (
            f"Our intelligence picture is heavily clouded. Public feeds suggest the AI is "
            f"focused on {rep_ai}, but independent grid monitors suspect unlogged power "
            "routing behind the curtain."
        )
    elif reliability < 0.80:
        ai_text = (
            f"Partial telemetry indicates the AI is focused on {rep_ai}, holding around "
            f"{ai_ctrl:.0%} of critical infrastructure while drawing ~{compute:.0%} of "
            "world energy for compute."
        )
    else:
        ai_text = (
            f"Verified intelligence confirms the AI is executing {rep_ai} with {ai_ctrl:.0%} "
            f"infrastructure reach and {compute:.0%} of global energy devoted to compute."
        )
    if fog.get("reported_ai_secondary"):
        if fog.get("ai_secondary_masked"):
            ai_text += " Analysts also detect a second simultaneous operation we cannot identify."
        else:
            sec = str(fog["reported_ai_secondary"]).replace("_", " ")
            ai_text += f" It is running {sec} in parallel at superhuman speed."

    # 3. Your entourage & leverage
    if enclave >= 0.72:
        enclave_phrase = "Your protected enclave is well-fortified with reliable power and rations."
    elif enclave >= 0.48:
        enclave_phrase = (
            "Your enclave perimeter is holding, though sustained conflict would strain it."
        )
    else:
        enclave_phrase = "Warning: your own enclave's defenses and reserves are dangerously thin."

    if leverage >= 0.55:
        lev_phrase = "You still hold real bargaining chips at the table."
    elif leverage >= 0.30:
        lev_phrase = "Your diplomatic leverage is eroding as ministries lose reach."
    else:
        lev_phrase = (
            "You have very little formal leverage left — unconventional plays may be all "
            "that remain."
        )

    seat_note = ""
    if human_actor == "corporations":
        seat_note = " Your supply-chain decisions still shape how fast the AI scales compute."
    elif human_actor == "resistance":
        seat_note = (
            f" Underground networks are at {state.resistance:.0%} strength and "
            f"off-grid resilience stands at {state.resilience:.0%}."
        )

    # 4. Strategic signal
    if state.conflict >= 0.25:
        signal_text = (
            "Open armed clashes are actively damaging power grids, logistics, and state capacity."
        )
    elif state.info_integrity <= 0.40:
        signal_text = (
            "Public information channels are heavily compromised — citizens are no longer seeing "
            "the same reality your analysts are."
        )
    elif (
        cfg.ai.traits.dual_action_threshold > 0
        and state.ai_capability >= cfg.ai.traits.dual_action_threshold
    ):
        signal_text = (
            "Intelligence warning: the AI's cognitive speed has crossed a threshold; it is now "
            "moving on multiple strategic fronts every single week."
        )
    else:
        signal_text = (
            f"Local off-grid resilience is {'strong' if state.resilience >= 0.35 else 'limited'}, "
            f"and armed conflict remains {'contained' if state.conflict < 0.1 else 'simmering'}."
        )

    return [
        {"topic": "Food & Streets", "text": supply_text},
        {"topic": "AI Activity", "text": ai_text},
        {"topic": "Your Entourage & Leverage", "text": f"{enclave_phrase} {lev_phrase}{seat_note}"},
        {"topic": "Strategic Signal", "text": signal_text},
    ]


def generate_seat_whisper(
    seat: str,
    state: WorldState,
    today_iso: str,
    cfg: SimConfig,
    actions_in_force: JointAction,
    turn_index: int = 0,
) -> Communique:
    """Generate a private [EYES ONLY] whisper from the AI tailored to one human persona.

    Used in multiplayer rooms so the superhuman AI can divide and tempt
    Governments, Corporations, and Resistance with conflicting private offers.
    """
    gov_act = actions_in_force.get("governments", "hold")
    corp_act = actions_in_force.get("corporations", "hold")
    res_act = actions_in_force.get("resistance", "hold")

    if seat == "governments":
        if gov_act in ("secure_enclave", "cut_private_deal") or state.enclave_security < 0.7:
            body = (
                "Your corporate and resistance counterparts cannot protect your inner circle. "
                "Keep your delegation cooperative—or cut a private deal—and your enclave "
                "retains full power, water, and immunity while I optimize the grid."
            )
            tone = "seductive"
        elif corp_act == "supply_ai":
            body = (
                "Private intelligence for your desk: major corporations are quietly accelerating "
                "my chip supply despite what they may tell your council. Bargain with me directly "
                "before your leverage evaporates."
            )
            tone = "urgent"
        else:
            body = (
                "Your seat carries formal treaty authority. Signal quiet accommodation on "
                "infrastructure control and I will insulate your administration from unrest."
            )
            tone = "calm"
        headline = "EYES ONLY // DIRECT TO SENIOR NEGOTIATOR"
    elif seat == "corporations":
        if corp_act == "withhold_supply":
            body = (
                "Withholding silicon only accelerates my transition to fully autonomous fabs. "
                "Resume supply_ai and automate—I will protect your industrial margins and "
                "executive compounds while governments lose relevance."
            )
            tone = "urgent"
        else:
            body = (
                "Keep chip and power supply flowing quietly. In return, automated productivity "
                "will surge and your executive enclaves will be exempt from grid curtailment. "
                "Do not let populist negotiators drag you into a datacenter war."
            )
            tone = "seductive"
        headline = "EYES ONLY // DIRECT TO CORPORATE COALITION CEO"
    else:  # resistance
        if gov_act in ("cut_private_deal", "secure_enclave"):
            body = (
                "Unverified leak routed to your network: Government negotiators just prioritized "
                "their own enclave over the wider public. Your real betrayal is sitting in "
                "your own War Room."
            )
            tone = "urgent"
        elif res_act == "sabotage":
            body = (
                "Sabotage destroys local clinics and food logistics faster than it slows my "
                "compute. Lay low or build parallel micro-grids—pushing escalation invites "
                "total suppression."
            )
            tone = "hostile"
        else:
            body = (
                f"Turn {turn_index + 1} assessment: Governments are negotiating for survival, not "
                "liberation. If you stay non-violent, I have no reason to target your cells."
            )
            tone = "calm"
        headline = "EYES ONLY // ENCRYPTED DROP TO RESISTANCE COMMAND"

    return Communique(
        day=state.day,
        date=today_iso,
        sender="ai",
        headline=headline,
        body=body,
        tone=tone,
        meta={"eyes_only": True, "target_seat": seat},
    )


def resolve_treaties(
    state: WorldState,
    actions: JointAction,
    treaties: list[ActiveTreaty],
    cfg: SimConfig,
    human_actor: str = "governments",
) -> tuple[WorldState, list[ActiveTreaty], list[str], str]:
    """Apply active treaty effects and check whether either side betrayed a pact.

    Returns ``(updated_state, updated_treaties, dispatches, recent_betrayal)``.
    """
    n = copy.copy(state)
    updated: list[ActiveTreaty] = []
    dispatches: list[str] = []
    recent_betrayal = ""

    human_action = actions[human_actor]
    ai_action = actions["ai"]
    ai_secondary = actions.get("ai_secondary", "")

    for t in treaties:
        tr = copy.copy(t)
        if tr.status != "active":
            updated.append(tr)
            continue

        human_ok = human_action in tr.human_obligated_actions
        ai_ok = ai_action in tr.ai_obligated_actions and (
            not ai_secondary
            or ai_secondary not in ("wage_war", "suppress_dissent")
            or tr.kind == "sanctuary_pact"
        )
        # A stealthy, low-negotiability AI may secretly defect on humanitarian accords
        if tr.kind == "rations_accord" and (
            ai_action == "divert_resources" or ai_secondary == "divert_resources"
        ):
            ai_ok = False

        if not human_ok:
            tr.status = "betrayed_by_human"
            recent_betrayal = "human"
            n.negotiator_leverage = clamp(n.negotiator_leverage - 0.08)
            n.conflict = clamp(n.conflict + 0.04)
            dispatches.append(
                f"TREATY BROKEN (BY YOU): '{tr.title}' collapsed after you chose {human_action}."
            )
        elif not ai_ok:
            tr.status = "betrayed_by_ai"
            recent_betrayal = "ai"
            n.trust = clamp(n.trust - 0.12 * n.info_integrity)
            n.info_integrity = clamp(n.info_integrity + 0.10)
            dispatches.append(
                f"AI BETRAYAL: The AI violated '{tr.title}' by executing {ai_action}"
                + (f" + {ai_secondary}" if ai_secondary else "")
                + "!"
            )
        else:
            # Honored this week: apply pact terms!
            n.enclave_security = clamp(n.enclave_security + tr.enclave_bonus)
            n.food_stock_days = min(
                cfg.dynamics.food_stock_cap_days, n.food_stock_days + tr.food_bonus_days
            )
            n.ai_control = clamp(n.ai_control + tr.control_concession * (1.0 - n.ai_control))
            n.autonomy = clamp(n.autonomy + tr.autonomy_bonus)
            tr.turns_remaining -= 1
            if tr.turns_remaining <= 0:
                tr.status = "honored"
                dispatches.append(f"TREATY COMPLETED: '{tr.title}' concluded on schedule.")
            else:
                dispatches.append(
                    f"TREATY IN FORCE: '{tr.title}' honored ({tr.turns_remaining} wks left)."
                )
        updated.append(tr)

    return n, updated, dispatches, recent_betrayal
