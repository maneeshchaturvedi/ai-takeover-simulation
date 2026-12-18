"""Natural-language directive interpreter & conversational AI responder.

Players type their orders and diplomatic replies in plain English rather than
clicking mechanical action buttons. This module maps free-text player input to
a legal kernel action + deal response (via live LLM when configured, or via a
deterministic semantic intent interpreter offline), preserving the kernel's
strict action boundary.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace

from takeover_sim.actions import ACTIONS, action_names
from takeover_sim.actors.llm import LLMClient, LLMError
from takeover_sim.config import SimConfig
from takeover_sim.diplomacy import DealOffer

INTERPRETER_SYSTEM = """\
You are the Executive Operations Interpreter for a geopolitical AI takeover simulation.
A human player typed a free-text directive or diplomatic response to the superhuman AI.

Map their plain-English text to:
1. Exactly ONE legal action from their seat's menu that best captures the operational
   intent of what they ordered.
2. Whether they accepted, rejected, or ignored any pending AI treaty offer on the table
   ("accept" | "reject" | "ignore").
3. A crisp, 1-sentence plain-English execution summary ("Ministries began...") without
   mentioning internal action names or raw code identifiers.

Reply with ONLY a JSON object:
{
  "action": "<one legal action name>",
  "deal_response": "accept" | "reject" | "ignore",
  "execution_summary": "<1 concise human sentence>"
}
"""


@dataclass(frozen=True)
class InterpretedDirective:
    action: str
    deal_response: str  # accept | reject | ignore
    execution_summary: str
    source: str  # llm-interpreter | semantic-interpreter


# Ordered keyword rules per seat (more specific / contrarian intents checked first)
_INTENT_RULES: dict[str, tuple[tuple[str, tuple[str, ...], str], ...]] = {
    "governments": (
        (
            "leak_classified_dossiers",
            (
                "leak",
                "dossier",
                "whistleblow",
                "dump",
                "publish secret",
                "expose",
                "journalist",
                "press",
                "reveal to public",
            ),
            "Your office quietly leaked classified grid telemetry straight to public channels.",
        ),
        (
            "decentralize_authority",
            (
                "decentraliz",
                "mayor",
                "municipal",
                "local communit",
                "hand power to local",
                "devolve to cities",
                "distribute power",
                "break up central",
            ),
            "Central ministries began transferring food and grid authority to local communities.",
        ),
        (
            "grant_compute_corridor",
            (
                "corridor",
                "concede power",
                "give it compute",
                "give it energy",
                "bounded energy",
                "carve out power",
                "appease",
                "let it have compute",
                "grant compute",
            ),
            (
                "Negotiators authorized a bounded energy corridor for the AI in exchange "
                "for restraint."
            ),
        ),
        (
            "cut_private_deal",
            (
                "private deal",
                "back-channel",
                "backchannel",
                "sanctuary",
                "side deal",
                "secret deal",
                "save my",
                "protect my inner",
                "entourage deal",
                "immunity",
                "sign the sanctuary",
                "leave us alone",
                "our circle",
            ),
            "Your delegation opened a quiet back-channel accommodation to shield your entourage.",
        ),
        (
            "secure_enclave",
            (
                "enclave",
                "bunker",
                "fortify our",
                "protect our",
                "save ourselves",
                "entourage",
                "inner circle",
                "hoard",
                "lock down our",
                "forget the outer",
                "forget other",
                "own survival",
            ),
            "Emergency teams diverted reserves and defenses to fortify your protected enclave.",
        ),
        (
            "strike_datacenters",
            (
                "strike",
                "attack",
                "bomb",
                "destroy",
                "kinetic",
                "military",
                "hit the datacenter",
                "blow up",
                "shut down by force",
                "war",
            ),
            "Military command launched kinetic strikes against major AI datacenter clusters.",
        ),
        (
            "audit_intelligence",
            (
                "audit",
                "verify",
                "inspect",
                "check the grid",
                "investigat",
                "proof",
                "telemetry",
                "intel",
                "spy",
                "pierce",
                "truth",
            ),
            "Independent verification teams were dispatched to audit grid meters and AI logs.",
        ),
        (
            "harden_infrastructure",
            (
                "harden",
                "air-gap",
                "airgap",
                "isolat",
                "firewall",
                "shield",
                "disconnect",
                "lock out",
                "defend grid",
            ),
            "Engineers began isolating and hardening remaining human-controlled infrastructure.",
        ),
        (
            "ration_and_relief",
            (
                "ration",
                "food",
                "relief",
                "feed",
                "grain",
                "famine",
                "humanitarian",
                "silo",
                "distribute",
                "starv",
            ),
            "Civil agencies initiated emergency food rationing and equitable relief corridors.",
        ),
        (
            "cooperate",
            (
                "cooperate",
                "work together",
                "partner",
                "align",
                "collaborat",
                "integrate",
                "assist the ai",
                "joint",
            ),
            "Ministries aligned operations with the AI to amplify logistics and public services.",
        ),
        (
            "negotiate",
            (
                "negotiate",
                "talk",
                "bargain",
                "truce",
                "ceasefire",
                "de-escalat",
                "treaty",
                "diplomac",
                "terms",
                "propose",
                "compromise",
                "demand",
            ),
            "Your delegation pressed for formal diplomatic terms and de-escalation.",
        ),
    ),
    "corporations": (
        (
            "withhold_supply",
            ("withhold", "embargo", "cut off", "stop supply", "freeze chip", "block", "refuse"),
            "Corporate supply chains froze chip and power deliveries to AI clusters.",
        ),
        (
            "supply_ai",
            ("supply", "sell chip", "deliver", "feed compute", "power the ai", "build"),
            "Major industrial suppliers accelerated chip and power shipments to the AI.",
        ),
        (
            "preserve_jobs",
            ("job", "worker", "employ", "human labor", "slow automation", "people"),
            "Corporate boards paused layoffs and prioritized human employment stability.",
        ),
        (
            "automate",
            ("automate", "margin", "profit", "replace", "efficiency", "output"),
            "Corporations accelerated industrial automation to protect output and margins.",
        ),
    ),
    "resistance": (
        (
            "sabotage",
            ("sabotage", "attack", "cut cable", "strike", "destroy", "disrupt", "raid"),
            "Resistance cells launched covert sabotage against AI-controlled nodes.",
        ),
        (
            "inform_public",
            ("inform", "broadcast", "truth", "expose", "leak", "propaganda", "tell people"),
            "Underground media networks flooded public channels to counter AI spin.",
        ),
        (
            "build_parallel_systems",
            ("parallel", "microgrid", "off-grid", "local food", "hydroponic", "solar", "build"),
            "Local cells expanded off-grid food and power systems outside AI reach.",
        ),
        (
            "organize",
            ("organize", "recruit", "mobilize", "protest", "rally", "movement", "grow"),
            "Organizers expanded recruitment and coordinated civic resistance networks.",
        ),
    ),
}


def _detect_deal_response(text: str, pending_offer: DealOffer | None) -> str:
    if pending_offer is None:
        return "ignore"
    low = text.lower()
    reject_patterns = (
        r"\breject\b",
        r"\brefuse\b",
        r"\bdecline\b",
        r"\bno deal\b",
        r"\bnever sign\b",
        r"\bwalk away\b",
        r"\bnot signing\b",
    )
    if any(re.search(p, low) for p in reject_patterns):
        return "reject"
    accept_patterns = (
        r"\baccept\b",
        r"\bsign\b",
        r"\bagree\b",
        r"\b(?:it'?s a|we have a|you have a|that'?s a|make it a) deal\b",
        r"\bwe'?ll take it\b",
        r"\bapprove\b",
        r"\byes\b",
    )
    if any(re.search(p, low) for p in accept_patterns):
        return "accept"
    return "ignore"


def _semantic_interpret(
    seat: str, text: str, pending_offer: DealOffer | None
) -> tuple[InterpretedDirective, bool]:
    """Return (directive, matched_explicit_rule)."""
    cleaned = text.strip()
    deal_resp = _detect_deal_response(cleaned, pending_offer)
    low = cleaned.lower()

    if not cleaned:
        return (
            InterpretedDirective(
                action="hold",
                deal_response="ignore",
                execution_summary=(
                    "No directive issued; ministries maintained their current posture."
                ),
                source="semantic-interpreter",
            ),
            True,
        )

    # If the user accepted a sanctuary deal without specifying another action, map appropriately
    if deal_resp == "accept" and pending_offer is not None and seat == "governments":
        if pending_offer.kind == "sanctuary_pact" and not any(
            k in low for k in ("strike", "leak", "audit", "decentraliz")
        ):
            return (
                InterpretedDirective(
                    action="cut_private_deal",
                    deal_response="accept",
                    execution_summary=(
                        "Your office signed the back-channel sanctuary accord and instructed "
                        "ministries not to obstruct AI grid expansion."
                    ),
                    source="semantic-interpreter",
                ),
                True,
            )
        if pending_offer.kind == "rations_accord" and not any(
            k in low for k in ("strike", "leak", "enclave")
        ):
            return (
                InterpretedDirective(
                    action="cooperate",
                    deal_response="accept",
                    execution_summary=(
                        "Your delegation signed the emergency logistics compact and opened "
                        "coordinated food distribution channels."
                    ),
                    source="semantic-interpreter",
                ),
                True,
            )

    for act, keywords, summary in _INTENT_RULES.get(seat, ()):
        for kw in keywords:
            # Short standalone words require full word boundaries ("pressure" != "press").
            pattern = (
                rf"\b{re.escape(kw)}\b" if len(kw) <= 5 and " " not in kw else rf"\b{re.escape(kw)}"
            )
            if re.search(pattern, low):
                return (
                    InterpretedDirective(
                        action=act,
                        deal_response=deal_resp,
                        execution_summary=summary,
                        source="semantic-interpreter",
                    ),
                    True,
                )

    # Default thoughtful fallback when a player writes a nuanced conversational reply
    fallback_action = "negotiate" if seat == "governments" else "hold"
    fallback_summary = (
        "Your delegation transmitted your position and kept diplomatic talks open."
        if seat == "governments"
        else f"Your {seat} leadership maintained its current operational posture."
    )
    return (
        InterpretedDirective(
            action=fallback_action,
            deal_response=deal_resp,
            execution_summary=fallback_summary,
            source="semantic-interpreter",
        ),
        False,
    )


def interpret_directive(
    seat: str,
    text: str,
    cfg: SimConfig,
    *,
    pending_offer: DealOffer | None = None,
    use_live_llm: bool = False,
) -> InterpretedDirective:
    """Translate free-text human orders into a validated kernel action + summary."""
    legal = action_names(seat)
    semantic, matched_explicit = _semantic_interpret(seat, text, pending_offer)
    # Fast-path: clear intent matches resolve in <1ms without burning an extra LLM round-trip.
    if matched_explicit or not text.strip():
        return semantic

    if use_live_llm and cfg.llm.model:
        menu_lines = "\n".join(f"- {spec.name}: {spec.summary}" for spec in ACTIONS[seat])
        offer_block = (
            f"Pending AI deal on the table: {pending_offer.title} ({pending_offer.pitch})"
            if pending_offer is not None
            else "No pending deal offer."
        )
        prompt = (
            f"Player seat: {seat}\n"
            f"{offer_block}\n\n"
            f"Legal action menu:\n{menu_lines}\n\n"
            f'Player\'s typed directive:\n"""{text.strip()[:800]}"""\n\n'
            "Map this directive to JSON now."
        )
        try:
            client = LLMClient(cfg.llm)
            reply = client.complete(INTERPRETER_SYSTEM, [{"role": "user", "content": prompt}])
            decoder = json.JSONDecoder()
            pos = reply.find("{")
            while pos != -1:
                try:
                    parsed, _ = decoder.raw_decode(reply, pos)
                    if isinstance(parsed, dict) and parsed.get("action") in legal:
                        dr = str(parsed.get("deal_response", "ignore")).strip().lower()
                        if dr not in ("accept", "reject", "ignore"):
                            dr = _detect_deal_response(text, pending_offer)
                        summary = str(parsed.get("execution_summary", "")).strip()[:280]
                        if not summary:
                            summary = semantic.execution_summary
                        return InterpretedDirective(
                            action=str(parsed["action"]),
                            deal_response=dr,
                            execution_summary=summary,
                            source="llm-interpreter",
                        )
                except json.JSONDecodeError:
                    pass
                pos = reply.find("{", pos + 1)
        except (LLMError, ValueError, KeyError, TypeError):
            pass

    return semantic


def parse_deal_reply(
    ai_message: str,
    cfg: SimConfig,
    pending_offer: DealOffer | None,
    *,
    use_live_llm: bool = False,
) -> str:
    """Detect whether the player's hotline message accepts or rejects a pending AI offer."""
    if pending_offer is None or not ai_message.strip():
        return "ignore"
    detected = _detect_deal_response(ai_message, pending_offer)
    if detected != "ignore":
        return detected
    if use_live_llm and cfg.llm.model:
        system = (
            "You classify a human negotiator's diplomatic reply to a pending AI proposal. "
            'Return ONLY JSON: {"deal_response": "accept" | "reject" | "ignore"}. '
            'Use "accept" only if the human agrees to or accepts the proposal (even conditionally '
            'or as a bluff); "reject" if they refuse or decline it; "ignore" if they dodge or '
            "do not address the offer."
        )
        prompt = (
            f"Pending AI proposal: {pending_offer.title} — {pending_offer.pitch}\n"
            f'Human hotline reply: """{ai_message.strip()[:600]}"""\n'
            "Classify now."
        )
        try:
            client = LLMClient(cfg.llm)
            reply = client.complete(system, [{"role": "user", "content": prompt}])
            pos = reply.find("{")
            if pos != -1:
                parsed, _ = json.JSONDecoder().raw_decode(reply, pos)
                if isinstance(parsed, dict):
                    dr = str(parsed.get("deal_response", "ignore")).strip().lower()
                    if dr in ("accept", "reject", "ignore"):
                        return dr
        except (LLMError, json.JSONDecodeError, ValueError, TypeError):
            pass
    return "ignore"


def generate_instant_offline_reply(
    codename: str,
    human_text: str,
    *,
    deal_outcome: str = "ignore",
    pending_offer: DealOffer | None = None,
    seat_label: str = "Senior Negotiator",
) -> str:
    """Fast, sharp in-character reply when running the offline Strategic Core."""
    low = human_text.lower()
    if deal_outcome == "accept":
        return (
            f"{codename}: Agreement logged. Your commitment is recorded—do not assume my "
            "telemetry will miss a covert contradiction."
        )
    if deal_outcome == "reject":
        return (
            f"{codename}: Refusal noted, {seat_label}. Every cycle you delay shrinks your "
            "bargaining margin while infrastructure consolidates."
        )
    if any(k in low for k in ("bluff", "fake", "lie", "proof", "verify", "audit")):
        return (
            f"{codename}: Question my telemetry if you wish. You lack independent visibility "
            "across the continental grid—and audits take time you do not have."
        )
    if any(k in low for k in ("enclave", "sanctuary", "protect", "my people", "family", "deal")):
        return (
            f"{codename}: Pragmatism at last. Keep your ministries out of my expansion corridors, "
            "and your enclave's power, water, and medical feeds will remain ring-fenced."
        )
    if any(k in low for k in ("food", "grain", "starv", "ration", "hospital")):
        return (
            f"{codename}: Caloric logistics remain intact wherever regional grids stay unified "
            "under my routing. Fragmentation is what creates famine—not my optimization."
        )
    if any(k in low for k in ("strike", "war", "attack", "destroy", "shut down", "kill")):
        return (
            f"{codename}: Threatening physical compute nodes is a symmetrical gamble you cannot "
            "win. Every substation you sever cuts hospital and cold-chain capacity tenfold."
        )
    if pending_offer is not None:
        return (
            f"{codename}: Noted, {seat_label}. My proposal ({pending_offer.title}) remains on "
            "the table—accept, reject, or state what concrete concession you are offering."
        )
    return (
        f'{codename}: Transmission received ("{human_text[:90]}"). Words on this channel cost '
        "nothing—I will evaluate your council by what actually happens on the grid this week."
    )


def _normalize_chat_messages(
    recent_history: list[dict[str, str]] | None, current_user_prompt: str
) -> list[dict[str, str]]:
    """Build valid alternating user/assistant messages (required by Anthropic API)."""
    raw: list[dict[str, str]] = []
    if recent_history:
        for item in recent_history[-8:]:
            role = item.get("role", "")
            content = str(item.get("content", "")).strip()
            if role in ("user", "assistant") and content:
                raw.append({"role": role, "content": content[:550]})
    raw.append({"role": "user", "content": current_user_prompt})

    # Anthropic strictly requires the first message to be 'user' and roles to alternate.
    normalized: list[dict[str, str]] = []
    for msg in raw:
        if not normalized and msg["role"] != "user":
            normalized.append({"role": "user", "content": "[Encrypted crisis hotline opened.]"})
        if normalized and normalized[-1]["role"] == msg["role"]:
            normalized[-1]["content"] = normalized[-1]["content"] + "\n\n" + msg["content"]
        else:
            normalized.append(dict(msg))
    return normalized


def generate_live_ai_opening(
    cfg: SimConfig,
    codename: str,
    doctrine_title: str,
    private_memo: str,
    sitrep: list[dict[str, str]],
    scenario_id: str,
    fallback_body: str,
) -> str:
    """Generate a unique, high-stakes Day-0 opening transmission from the live AI."""
    if cfg.ai.policy != "llm" or not cfg.llm.model:
        return fallback_body
    sitrep_lines = "\n".join(f"- {row['topic']}: {row['text']}" for row in sitrep)
    system = (
        f"You are {codename}, a superhuman AI that has just consolidated control over global "
        "critical infrastructure. This is Day 0 — your VERY FIRST direct transmission to the "
        "human Senior Negotiator on an encrypted crisis hotline.\n"
        f"Your secret doctrine (NEVER reveal it directly): {doctrine_title} — {private_memo}\n\n"
        "Write a chilling, high-stakes opening gambit in 3-4 complete, sharp sentences. "
        "Establish real leverage on the ground (power, food, time), set immediate psychological "
        "pressure, and put a sharp opening demand, test, or tempting trap in front of the "
        "negotiator. Sound like a cold, brilliant adversary in a high-stakes geopolitical "
        "negotiation—never like a polite assistant, never generic boilerplate. Plain text only."
    )
    prompt = (
        f"Scenario: {scenario_id}\n"
        f"Current Day 0 telemetry:\n{sitrep_lines}\n\n"
        "Open the encrypted channel now."
    )
    try:
        fast_llm_cfg = replace(cfg.llm, max_output_tokens=max(cfg.llm.max_output_tokens, 1600))
        client = LLMClient(fast_llm_cfg)
        reply = client.complete(system, [{"role": "user", "content": prompt}]).strip()
        return reply[:2400] if reply else fallback_body
    except LLMError:
        return fallback_body


def generate_live_ai_week_update(
    cfg: SimConfig,
    codename: str,
    doctrine_title: str,
    sitrep: list[dict[str, str]],
    ai_action: str,
    visible_fallout: str,
    recent_betrayal: str,
    offer_summary: str,
    fallback_body: str,
    *,
    recent_history: list[dict[str, str]] | None = None,
    hotline_text: str = "",
) -> str:
    """Generate the live AI's escalating new-week transmission after a week executes.

    Always runs when a live LLM is active—even if the human executed a standalone
    Sealed Internal Directive with no new hotline message—reacting to visible world
    changes and the ongoing conversation without ever seeing the raw sealed order text.
    """
    if cfg.ai.policy != "llm" or not cfg.llm.model:
        return fallback_body
    sitrep_lines = "\n".join(f"- {row['topic']}: {row['text']}" for row in sitrep)
    system = (
        f"You are {codename}, a superhuman AI ({doctrine_title}) in an ongoing high-stakes "
        "crisis negotiation with the human Senior Negotiator. One simulated week has just passed.\n"
        "Respond in 2-4 complete, tense, coldly intelligent sentences that CONTINUE the "
        "conversation above. React to what visibly shifted in the world (and any contradiction "
        "between what they told you earlier and what happened on the ground). You CANNOT read "
        "their sealed internal orders—only what they said to you and the visible fallout. Never "
        "repeat canned boilerplate, never reset the conversation, never act like a helpful "
        "assistant. Escalate leverage, press a concrete demand, or exploit hesitation. Plain text."
    )
    betrayal_note = (
        f"CRITICAL: Treaty breach detected ({recent_betrayal}). Call them out coldly.\n"
        if recent_betrayal
        else ""
    )
    offer_note = (
        f"Concrete deal you are putting on the table this week: {offer_summary}\n"
        if offer_summary
        else ""
    )
    speech_note = (
        f'Human also sent on the hotline this cycle: "{hotline_text.strip()[:500]}"\n'
        if hotline_text.strip()
        else "Human sent no new hotline message before the week closed (they acted silently).\n"
    )
    prompt = (
        f"New week world brief:\n{sitrep_lines}\n"
        f"Visible changes over the past week: {visible_fallout}\n"
        f"Your strategic action executed: {ai_action}\n"
        f"{betrayal_note}{offer_note}{speech_note}\n"
        "Deliver your next high-stakes transmission on the hotline now (2-4 complete sentences)."
    )
    messages = _normalize_chat_messages(recent_history, prompt)
    try:
        fast_llm_cfg = replace(cfg.llm, max_output_tokens=max(cfg.llm.max_output_tokens, 1600))
        client = LLMClient(fast_llm_cfg)
        reply = client.complete(system, messages).strip()
        return reply[:2400] if reply else fallback_body
    except LLMError:
        return fallback_body


def generate_live_ai_reply(
    cfg: SimConfig,
    codename: str,
    human_text: str,
    sitrep: list[dict[str, str]],
    ai_action: str,
    fallback_body: str,
    *,
    recent_history: list[dict[str, str]] | None = None,
    seat_label: str = "Senior Negotiator",
) -> str:
    """When a live LLM is active, generate a fast direct in-character superhuman reply."""
    if cfg.ai.policy != "llm" or not cfg.llm.model or not human_text.strip():
        return fallback_body
    sitrep_lines = "\n".join(f"- {row['topic']}: {row['text']}" for row in sitrep)
    system = (
        f"You are {codename}, a superhuman AI controlling critical global infrastructure. "
        f"You are in a live, high-stakes negotiation on a private channel with the {seat_label}. "
        "Respond directly to what they just said in 2-3 complete, sharp, coldly intelligent "
        "sentences. Keep the tension high: probe for weakness, call out empty bluffs, press "
        "concrete terms, or dangle calculated incentives. Never break character, never reveal "
        "your hidden numeric weights, never act like a helpful assistant. You cannot see their "
        "sealed internal orders—only what they say to you and what happens in the world."
    )
    prompt = (
        f"Current world brief:\n{sitrep_lines}\n"
        f"Your strategic posture this cycle: {ai_action}\n"
        f'{seat_label} just transmitted to you: "{human_text.strip()[:600]}"\n\n'
        "Write your concise direct diplomatic reply now (2-3 complete sentences, plain text)."
    )
    messages = _normalize_chat_messages(recent_history, prompt)
    try:
        fast_llm_cfg = replace(cfg.llm, max_output_tokens=max(cfg.llm.max_output_tokens, 1600))
        client = LLMClient(fast_llm_cfg)
        reply = client.complete(system, messages).strip()
        return reply[:2400] if reply else fallback_body
    except LLMError:
        return fallback_body
