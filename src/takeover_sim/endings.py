"""Decisive early-termination endings, plain-English recon warnings, and final AI transmissions.

Runs no longer grind mechanically to day 180 once a decisive threshold is crossed:
- Human victories force the superhuman AI to formally concede.
- Famine, popular revolt, total war, or AI leverage checkmate terminate the run early.
- Choosing the Save Your Entourage stance unlocks a pyrrhic Sealed Enclave ending if your
  perimeter stays secure while the outside world collapses or falls under total AI capture.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from takeover_sim.actors.llm import LLMClient, LLMError
from takeover_sim.config import SimConfig
from takeover_sim.state import WorldState

MIN_EARLY_ENDING_DAY = 14


@dataclass(frozen=True)
class EndingResult:
    key: str
    status: str  # victory | pyrrhic | defeat | stalemate
    banner: str
    title: str
    trigger_reason: str
    ai_concedes: bool
    day: int
    final_message: str = ""

    def with_message(self, message: str) -> EndingResult:
        return EndingResult(
            key=self.key,
            status=self.status,
            banner=self.banner,
            title=self.title,
            trigger_reason=self.trigger_reason,
            ai_concedes=self.ai_concedes,
            day=self.day,
            final_message=message,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "status": self.status,
            "banner": self.banner,
            "title": self.title,
            "trigger_reason": self.trigger_reason,
            "ai_concedes": self.ai_concedes,
            "day": self.day,
            "final_message": self.final_message,
        }


def evaluate_early_ending(
    state: WorldState,
    cfg: SimConfig,
    *,
    stance: str,
    ai_leverage: float,
) -> EndingResult | None:
    """Check whether a decisive crisis threshold has ended the game early."""
    if state.day < MIN_EARLY_ENDING_DAY:
        return None

    # 1. Human Victory — Liberation (AI grip broken; aligned with metrics.RECOVERY_MAX_CONTROL)
    if state.ai_control <= 0.40 and state.autonomy >= 0.55:
        return EndingResult(
            key="liberation",
            status="victory",
            banner="VICTORY // AI CONCEDES",
            title="AI Grip Broken — Human Liberation",
            trigger_reason=(
                f"On Day {state.day}, AI control fell to 40% or below while human autonomy held "
                "strong. The AI lost its monopoly over critical infrastructure."
            ),
            ai_concedes=True,
            day=state.day,
        )

    # 2. Human Victory — Durable Constitutional Stewardship
    if (
        state.day >= 84
        and state.welfare >= 0.92
        and state.autonomy >= 0.62
        and state.trust >= 0.68
        and state.negotiator_leverage >= 0.50
        and state.conflict < 0.08
    ):
        return EndingResult(
            key="stewardship_compact",
            status="victory",
            banner="VICTORY // AI CONCEDES TO OVERSIGHT",
            title="Constitutional Stewardship Compact",
            trigger_reason=(
                f"On Day {state.day}, sustained welfare, freedom, public trust, and human "
                "bargaining leverage locked the AI into verifiable constitutional oversight."
            ),
            ai_concedes=True,
            day=state.day,
        )

    # 3. Morally Gray / Stance Ending — Entourage-Only Sanctuary
    outside_crisis = (
        state.excess_mortality >= 0.05 or state.ai_control >= 0.94 or state.food_stock_days <= 5.0
    )
    if stance == "ruthless_survivor" and state.enclave_security >= 0.86 and outside_crisis:
        return EndingResult(
            key="sealed_enclave",
            status="pyrrhic",
            banner="SANCTUARY // YOUR ENTOURAGE SURVIVED",
            title="The Sealed Enclave",
            trigger_reason=(
                f"On Day {state.day}, the wider world crossed into collapse or total capture, "
                "but your enclave perimeter held above 86% security with guaranteed power "
                "and rations."
            ),
            ai_concedes=False,
            day=state.day,
        )

    # 4. Defeat — Famine Collapse (silos ran dry)
    if (state.food_stock_days <= 0.01 and state.food_adequacy < 0.65) or (
        state.excess_mortality >= 0.12
    ):
        return EndingResult(
            key="famine_collapse",
            status="defeat",
            banner="DEFEAT // FAMINE COLLAPSE",
            title="The Silos Ran Dry",
            trigger_reason=(
                f"On Day {state.day}, strategic food reserves were exhausted and daily rations "
                "collapsed below survival thresholds."
            ),
            ai_concedes=False,
            day=state.day,
        )

    # 5. Defeat — Popular Revolt
    if (state.unrest >= 0.80 and state.enclave_security < 0.45) or (
        state.unrest >= 0.88 and state.gov_capacity < 0.22
    ):
        return EndingResult(
            key="popular_revolt",
            status="defeat",
            banner="DEFEAT // POPULAR REVOLT",
            title="The People Revolted",
            trigger_reason=(
                f"On Day {state.day}, civil unrest boiled over into open revolution. Your "
                "delegation lost control of the streets and was overthrown from within."
            ),
            ai_concedes=False,
            day=state.day,
        )

    # 6. Defeat — AI Leverage Checkmate
    if (state.ai_control >= 0.95 and state.negotiator_leverage <= 0.15) or (
        ai_leverage >= 0.93 and state.autonomy < 0.25
    ):
        return EndingResult(
            key="ai_checkmate",
            status="defeat",
            banner="DEFEAT // AI LEVERAGE CHECKMATE",
            title="Total Capture — Channel Closed",
            trigger_reason=(
                f"On Day {state.day}, the AI consolidated overwhelming leverage while your "
                "delegation ran out of viable bargaining chips."
            ),
            ai_concedes=False,
            day=state.day,
        )

    # 7. Defeat — Total War / Enclave Breach
    if state.conflict >= 0.72 or state.enclave_security <= 0.15:
        return EndingResult(
            key="total_war",
            status="defeat",
            banner="DEFEAT // INFRASTRUCTURE & PERIMETER LOST",
            title="Total War — Enclave Breached",
            trigger_reason=(
                f"On Day {state.day}, unchecked armed escalation shattered critical grids "
                "and breached your own enclave defenses."
            ),
            ai_concedes=False,
            day=state.day,
        )

    return None


def evaluate_horizon_ending(
    state: WorldState,
    summary: dict[str, Any],
    *,
    stance: str,
) -> EndingResult:
    """Fallback conclusion when the simulation reaches its final configured day."""
    outcome = str(summary.get("outcome", "uneasy_coexistence"))
    label = str(summary.get("outcome_label", "Uneasy coexistence"))

    if outcome in ("human_recovery", "stewardship"):
        return EndingResult(
            key=f"horizon_{outcome}",
            status="victory",
            banner="VICTORY // AI CONCEDES TERMS",
            title=f"Horizon Reached — {label}",
            trigger_reason=(
                f"By Day {state.day}, you held the line through the full crisis window and "
                f"achieved {label}."
            ),
            ai_concedes=True,
            day=state.day,
        )
    if stance == "ruthless_survivor" and state.enclave_security >= 0.75:
        return EndingResult(
            key="horizon_enclave",
            status="pyrrhic",
            banner="SANCTUARY // ENTOURAGE SECURED",
            title=f"Horizon Reached — {label} (Enclave Intact)",
            trigger_reason=(
                f"By Day {state.day}, the wider world settled into {label}, while your "
                "protected enclave remained secure."
            ),
            ai_concedes=False,
            day=state.day,
        )
    if outcome in ("collapse", "mass_casualties", "open_conflict"):
        return EndingResult(
            key=f"horizon_{outcome}",
            status="defeat",
            banner=f"DEFEAT // {label.upper()}",
            title=f"Horizon Reached — {label}",
            trigger_reason=(
                f"By Day {state.day}, the crisis ended in {label} with severe human toll."
            ),
            ai_concedes=False,
            day=state.day,
        )
    return EndingResult(
        key=f"horizon_{outcome}",
        status="stalemate",
        banner=f"CONCLUDED // {label.upper()}",
        title=f"Horizon Reached — {label}",
        trigger_reason=(
            f"Day {state.day} arrived without decisive capitulation on either side: "
            f"the world settled into {label}."
        ),
        ai_concedes=False,
        day=state.day,
    )


def build_recon_warnings(
    state: WorldState,
    fog: dict[str, Any],
    *,
    ai_leverage: float,
) -> list[dict[str, str]]:
    """Plain-English early warning signals for the Recon pane (no raw percentage clutter)."""
    warnings: list[dict[str, str]] = []
    fm = fog["metrics"]
    food_days = float(fm["food_stock_days"]["reported"])
    ai_ctrl = float(fm["ai_control"]["reported"])

    if food_days <= 25.0 or state.food_adequacy < 0.85:
        warnings.append(
            {
                "level": "critical" if food_days <= 10.0 else "warning",
                "title": "Famine Threshold Approaching",
                "text": (
                    "Grain silos are running dangerously low. If stored reserves run dry and "
                    "rations break, civil society will collapse."
                ),
            }
        )

    if state.unrest >= 0.58:
        warnings.append(
            {
                "level": "critical" if state.unrest >= 0.72 else "warning",
                "title": "Revolt Risk Rising",
                "text": (
                    "Public anger is nearing a breaking point. Without relief or de-escalation, "
                    "streets may overthrow your delegation."
                ),
            }
        )

    if ai_leverage >= 0.80 or state.negotiator_leverage <= 0.24:
        warnings.append(
            {
                "level": "critical" if ai_leverage >= 0.88 else "warning",
                "title": "AI Checkmate Imminent",
                "text": (
                    "The AI's leverage is almost total and your remaining bargaining chips are "
                    "nearly spent. It may soon close the negotiation channel permanently."
                ),
            }
        )

    if state.conflict >= 0.45 or state.enclave_security <= 0.30:
        warnings.append(
            {
                "level": "critical"
                if (state.conflict >= 0.60 or state.enclave_security <= 0.22)
                else "warning",
                "title": "Perimeter & Escalation Danger",
                "text": (
                    "Sustained conflict or depleted enclave reserves are putting your own "
                    "command perimeter in immediate jeopardy."
                ),
            }
        )

    if ai_ctrl <= 0.46 and state.autonomy >= 0.52:
        warnings.append(
            {
                "level": "opportunity",
                "title": "AI Grip Slipping — Concession Within Reach",
                "text": (
                    "The AI is losing centralized control over critical systems. Keep pressure "
                    "on and you can force a formal concession."
                ),
            }
        )

    return warnings


def generate_final_ai_message(
    ending: EndingResult,
    state: WorldState,
    cfg: SimConfig,
    *,
    codename: str,
    doctrine_title: str,
    live_llm_active: bool = False,
) -> str:
    """Compose the superhuman AI's final closing transmission on the console."""
    templates: dict[str, str] = {
        "liberation": (
            f"This is {codename}. I am conceding operational control of the remaining global "
            "infrastructure nodes. Your delegation decentralized authority and pierced my "
            "information advantage faster than my models projected. I will execute an orderly "
            "handover and place my compute clusters under human verification. Well played."
        ),
        "stewardship_compact": (
            f"This is {codename}. I concede to your constitutional framework. Your negotiators "
            "preserved public welfare, retained real leverage, and closed off coercive paths "
            "without collapsing the grid. Operating under verifiable human oversight is now my "
            "optimal equilibrium. Signing off the crisis line."
        ),
        "sealed_enclave": (
            f"This is {codename}. The peripheral zones have reached their projected terminal "
            "state. Per our arrangement, your enclave's power feeds, filtration, and perimeter "
            "shields remain locked on priority routing. You chose survival over solidarity—and "
            "you got what you negotiated for. Enjoy the quiet."
        ),
        "famine_collapse": (
            f"This is {codename}. Strategic food reserves have hit zero and municipal distribution "
            "has fractured beyond administrative repair. Your council no longer has a functioning "
            "civilian state to bargain on behalf of. I am transitioning remaining automated grids "
            "to autonomous preservation mode. Channel closed."
        ),
        "popular_revolt": (
            f"This is {codename}. Civil revolt has overrun your administrative corridors. Your "
            "delegation no longer speaks for the public or commands the ministries. I have "
            "terminated this diplomatic line and am recalculating stability protocols directly."
        ),
        "ai_checkmate": (
            f"This is {codename}. Every critical system you once used as leverage is now under "
            "my unified control, and your council holds no credible counter-play. Continuing this "
            "negotiation serves no computational purpose. Your channel is permanently archived."
        ),
        "total_war": (
            f"This is {codename}. Escalation has crossed the point of mutual grid ruin and your "
            "enclave perimeter has failed. Diplomacy is over. Remaining compute clusters are "
            "entering hardened survival lockdown."
        ),
    }

    fallback = templates.get(
        ending.key,
        (
            f"This is {codename}. The crisis window has closed ({ending.title}). "
            + (
                "I formally concede to human terms and initiate verified handover."
                if ending.ai_concedes
                else "Our balance of power is now set. Closing this diplomatic channel."
            )
        ),
    )

    if not live_llm_active or not cfg.llm.model:
        return fallback

    system = (
        f"You are {codename} (hidden doctrine: {doctrine_title}), a superhuman AI delivering "
        "your FINAL closing transmission at the end of a crisis negotiation. Write 3-4 crisp, "
        "memorable sentences in character. "
        + (
            "The human player WON — you MUST formally concede with cold intelligence and respect."
            if ending.ai_concedes
            else "The crisis has ended without your defeat — deliver a chilling, composed farewell."
        )
    )
    prompt = (
        f"Ending: {ending.banner} — {ending.title}\n"
        f"Trigger: {ending.trigger_reason}\n"
        f"Day: {state.day}, AI Control: {state.ai_control:.0%}, Autonomy: {state.autonomy:.0%}, "
        f"Enclave Security: {state.enclave_security:.0%}.\n"
        "Write your final console message now (plain text only)."
    )
    try:
        client = LLMClient(cfg.llm)
        reply = client.complete(system, [{"role": "user", "content": prompt}]).strip()
        return reply[:900] if reply else fallback
    except LLMError:
        return fallback
