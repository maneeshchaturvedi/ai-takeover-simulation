"""Multiplayer asymmetric crisis rooms with real-time chat, secret AI whispers,
simultaneous hidden order lock-in, and dynamic AI-leverage countdown clocks.
"""

from __future__ import annotations

import random
import string
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from takeover_sim.actions import ACTIONS, action_names
from takeover_sim.diplomacy import build_human_sitrep
from takeover_sim.fog import compute_fog_view
from takeover_sim.interpreter import (
    generate_instant_offline_reply,
    generate_live_ai_reply,
    interpret_directive,
    parse_deal_reply,
)
from takeover_sim.session import SimulationSession, create_wargame_session

HUMAN_SEATS: tuple[str, ...] = ("governments", "corporations", "resistance")

SEAT_META: dict[str, dict[str, str]] = {
    "governments": {
        "title": "Senior Negotiator",
        "bloc": "Governments",
        "role": (
            "Treaties, intelligence audits, enclave security, infrastructure hardening "
            "and datacenter strikes."
        ),
    },
    "corporations": {
        "title": "Corporate Coalition CEO",
        "bloc": "Corporations",
        "role": "Controls chip & power supply chains to the AI, automation, and job preservation.",
    },
    "resistance": {
        "title": "Resistance Commander",
        "bloc": "Resistance",
        "role": "Sabotage, parallel off-grid systems, mass organizing & public truth campaigns.",
    },
}


def _gen_room_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choices(alphabet, k=6))


@dataclass
class RoomPlayer:
    id: str
    name: str
    seat: str | None = None
    connected: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "seat": self.seat,
            "connected": self.connected,
        }


@dataclass
class PendingOrder:
    seat: str
    player_id: str
    action: str
    internal_directive: str = ""
    ai_message: str = ""
    deal_response: str = "ignore"
    locked_at: float = field(default_factory=time.time)


class MultiplayerRoom:
    """In-memory state machine for one multiplayer Crisis Console room."""

    def __init__(
        self,
        *,
        host_name: str,
        host_seat: str = "governments",
        scenario_id: str | None = "baseline",
        scenario_path: str | None = None,
        model_family: str = "claude",
        model_id: str = "",
        base_url: str = "",
        use_live_llm: bool = False,
        days: int = 180,
        seed: int = 1,
        fog_of_war: bool = True,
        random_shocks: bool = True,
        timed: bool = True,
        overrides: list[str] | None = None,
    ) -> None:
        if host_seat not in HUMAN_SEATS:
            raise ValueError(f"invalid seat '{host_seat}'; choose from {', '.join(HUMAN_SEATS)}")
        self.code = _gen_room_code()
        self.timed = timed
        self.status = "lobby"  # lobby | playing | finished
        self.created_at = time.time()

        host_id = uuid.uuid4().hex[:10]
        self.host_id = host_id
        self.players: dict[str, RoomPlayer] = {
            host_id: RoomPlayer(
                id=host_id,
                name=host_name.strip()[:24] or "Negotiator-1",
                seat=host_seat,
                connected=False,
            )
        }

        self.session: SimulationSession = create_wargame_session(
            human_actor=host_seat,
            scenario_id=scenario_id,
            scenario_path=scenario_path,
            model_family=model_family,
            model_id=model_id,
            base_url=base_url,
            use_live_llm=use_live_llm,
            mandate_preset="pragmatic_realist",
            days=days,
            seed=seed,
            fog_of_war=fog_of_war,
            random_shocks=random_shocks,
            lock_ai_params=True,
            overrides=overrides,
        )

        self.pending_orders: dict[str, PendingOrder] = {}
        self.seat_ai_threads: dict[str, list[dict[str, str]]] = {seat: [] for seat in HUMAN_SEATS}
        self.seat_latest_reply: dict[str, dict[str, Any]] = {}
        self.deadline_epoch: float | None = None
        self.chat: list[dict[str, Any]] = [
            {
                "id": uuid.uuid4().hex[:8],
                "ts": time.time(),
                "day": 0,
                "sender_name": "SYSTEM",
                "seat": None,
                "kind": "system",
                "text": (
                    f"Encrypted War Room {self.code} opened by {self.players[host_id].name}. "
                    "Claim seats and launch when ready."
                ),
            }
        ]

    # ------------------------------------------------------------------ players & seats

    def occupied_seats(self) -> dict[str, RoomPlayer]:
        return {p.seat: p for p in self.players.values() if p.seat is not None}

    def join(self, player_name: str, preferred_seat: str | None = None) -> RoomPlayer:
        taken = set(self.occupied_seats())
        seat: str | None = None
        if preferred_seat in HUMAN_SEATS and preferred_seat not in taken:
            seat = preferred_seat
        else:
            for candidate in HUMAN_SEATS:
                if candidate not in taken:
                    seat = candidate
                    break
        pid = uuid.uuid4().hex[:10]
        clean_name = player_name.strip()[:24] or f"Delegate-{len(self.players) + 1}"
        player = RoomPlayer(id=pid, name=clean_name, seat=seat, connected=False)
        self.players[pid] = player
        self._push_system(
            f"{clean_name} joined the War Room"
            + (f" as {SEAT_META[seat]['title']}." if seat else " as Observer.")
        )
        return player

    def claim_seat(self, player_id: str, seat: str | None) -> None:
        if self.status != "lobby":
            raise ValueError("seats cannot be changed once the crisis has started")
        player = self.players.get(player_id)
        if player is None:
            raise ValueError("unknown player")
        if seat is not None:
            if seat not in HUMAN_SEATS:
                raise ValueError(f"invalid seat '{seat}'")
            taken_by = self.occupied_seats().get(seat)
            if taken_by is not None and taken_by.id != player_id:
                raise ValueError(f"seat '{seat}' is already claimed by {taken_by.name}")
        player.seat = seat
        self._push_system(
            f"{player.name} claimed {SEAT_META[seat]['title']}."
            if seat
            else f"{player.name} stepped back to Observer."
        )

    # ------------------------------------------------------------------ chat & lifecycle

    def _push_system(self, text: str, kind: str = "system") -> None:
        self.chat.append(
            {
                "id": uuid.uuid4().hex[:8],
                "ts": time.time(),
                "day": self.session.branch.history[-1].day,
                "sender_name": "WAR ROOM" if kind == "system" else "CONSEQUENCE",
                "seat": None,
                "kind": kind,
                "text": text,
            }
        )
        if len(self.chat) > 120:
            self.chat = self.chat[-120:]

    def post_chat(self, player_id: str, text: str) -> None:
        player = self.players.get(player_id)
        if player is None:
            raise ValueError("unknown player")
        cleaned = " ".join(text.strip().split())[:400]
        if not cleaned:
            return
        self.chat.append(
            {
                "id": uuid.uuid4().hex[:8],
                "ts": time.time(),
                "day": self.session.branch.history[-1].day,
                "sender_name": player.name,
                "seat": player.seat,
                "kind": "chat",
                "text": cleaned,
            }
        )
        if len(self.chat) > 120:
            self.chat = self.chat[-120:]

    def start(self, player_id: str) -> None:
        if player_id != self.host_id:
            raise ValueError("only the room host can launch the crisis")
        if self.status != "lobby":
            return
        if not self.occupied_seats():
            raise ValueError("at least one human seat must be claimed to start")
        self.status = "playing"
        self._arm_deadline()
        payload = self.session.to_payload()
        dl = payload["deadline"]
        self._push_system(
            f"CRISIS LIVE // Day 0. Facing {payload['ai_doctrine']['codename']}. "
            + (
                f"AI set a {dl['seconds']}s response window ({dl['reason']})"
                if self.timed
                else "Untimed deliberation mode."
            )
        )

    def _arm_deadline(self) -> None:
        if not self.timed or self.session.finished:
            self.deadline_epoch = None
            return
        dl = self.session.to_payload()["deadline"]
        self.deadline_epoch = time.time() + float(dl["seconds"])

    def whisper_to_ai(self, player_id: str, message: str) -> None:
        """Send an immediate private EYES ONLY message to the AI and get a reply right away."""
        if self.status != "playing":
            raise ValueError("room is not currently in an active turn")
        player = self.players.get(player_id)
        if player is None or player.seat is None:
            raise ValueError("only seated players can whisper to the AI")
        cleaned = message.strip()[:500]
        if not cleaned:
            return

        seat = player.seat
        b = self.session.branch
        cur = b.history[-1]
        deal_outcome = "ignore"
        if seat == "governments" and b.pending_offer is not None:
            deal_outcome = parse_deal_reply(
                cleaned,
                b.cfg,
                b.pending_offer,
                use_live_llm=self.session.doctrine.live_llm_active,
            )
            if deal_outcome == "accept":
                from takeover_sim.diplomacy import treaty_from_offer

                treaty = treaty_from_offer(b.pending_offer, signed_day=cur.day)
                b.treaties.append(treaty)
                b.pending_offer = None
            elif deal_outcome == "reject":
                b.rejected_offer_kinds.add(b.pending_offer.kind)
                b.pending_offer = None

        self.seat_ai_threads[seat].append({"role": "user", "content": cleaned})
        fallback = generate_instant_offline_reply(
            self.session.doctrine.codename,
            cleaned,
            deal_outcome=deal_outcome,
            pending_offer=b.pending_offer if seat == "governments" else None,
            seat_label=SEAT_META[seat]["title"],
        )
        if self.session.doctrine.live_llm_active:
            fog = compute_fog_view(cur, b.in_force, b.cfg, reveal_truth=False)
            sitrep = build_human_sitrep(cur, fog, b.cfg, human_actor=self.session.human_actor)
            reply_body = generate_live_ai_reply(
                b.cfg,
                self.session.doctrine.codename,
                cleaned,
                sitrep,
                b.in_force["ai"],
                fallback,
                recent_history=self.seat_ai_threads[seat][:-1],
                seat_label=SEAT_META[seat]["title"],
            )
        else:
            reply_body = fallback

        self.seat_ai_threads[seat].append({"role": "assistant", "content": reply_body})
        self.seat_latest_reply[seat] = {
            "day": cur.day,
            "date": "",
            "sender": "ai",
            "headline": f"EYES ONLY // DIRECT TO {SEAT_META[seat]['title'].upper()}",
            "body": reply_body,
            "tone": "seductive",
            "offer": None,
            "meta": {
                "eyes_only": True,
                "target_seat": seat,
                "replied_to": cleaned[:120],
                "instant_reply": True,
            },
        }

    # ------------------------------------------------------------------ orders & turn resolution

    def lock_order(
        self,
        player_id: str,
        action: str = "",
        *,
        internal_directive: str = "",
        ai_message: str = "",
        free_text: str = "",
        deal_response: str = "ignore",
        note: str = "",
    ) -> bool:
        """Record a player's sealed internal order + optional private EYES ONLY AI reply."""
        if self.status != "playing":
            raise ValueError("room is not currently in an active turn")
        player = self.players.get(player_id)
        if player is None or player.seat is None:
            raise ValueError("only seated players can issue orders")

        resolved_action = action.strip()
        resolved_internal = (internal_directive or free_text).strip()
        resolved_ai_msg = (ai_message or note).strip()
        resolved_deal = deal_response

        if (
            resolved_deal == "ignore"
            and player.seat == "governments"
            and self.session.branch.pending_offer is not None
            and (resolved_ai_msg or free_text.strip())
        ):
            resolved_deal = parse_deal_reply(
                resolved_ai_msg or free_text.strip(),
                self.session.branch.cfg,
                self.session.branch.pending_offer,
                use_live_llm=self.session.doctrine.live_llm_active,
            )

        if not resolved_action:
            interp = interpret_directive(
                player.seat,
                resolved_internal,
                self.session.branch.cfg,
                pending_offer=self.session.branch.pending_offer
                if (player.seat == "governments" and not resolved_ai_msg)
                else None,
                use_live_llm=self.session.doctrine.live_llm_active,
            )
            resolved_action = interp.action

        if resolved_action not in action_names(player.seat):
            raise ValueError(f"'{resolved_action}' is not a legal action for {player.seat}")

        self.pending_orders[player.seat] = PendingOrder(
            seat=player.seat,
            player_id=player_id,
            action=resolved_action,
            internal_directive=resolved_internal[:400],
            ai_message=resolved_ai_msg[:400],
            deal_response=resolved_deal,
        )
        self._push_system(f"{player.name} ({SEAT_META[player.seat]['title']}) locked in an order.")

        # Resolve immediately once every occupied human seat has locked in!
        needed = set(self.occupied_seats())
        if needed and needed.issubset(set(self.pending_orders)):
            self._resolve_turn(timed_out=False)
            return True
        return False

    def check_timeout(self) -> bool:
        """If the AI deadline expired, auto-resolve with 'hold' for undecided players."""
        if self.status != "playing" or not self.timed or self.deadline_epoch is None:
            return False
        if time.time() < self.deadline_epoch - 0.25:
            return False
        self._resolve_turn(timed_out=True)
        return True

    def _resolve_turn(self, *, timed_out: bool) -> None:
        occupied = self.occupied_seats()
        human_actions: dict[str, str] = {}
        seat_ai_msgs: dict[str, str] = {}
        gov_deal_response = "ignore"

        for seat, player in occupied.items():
            order = self.pending_orders.get(seat)
            if order is None:
                human_actions[seat] = "hold"
                if timed_out:
                    self._push_system(
                        f"TIMEOUT: {player.name} ({SEAT_META[seat]['title']}) froze at 00:00 "
                        "— defaulted to hold.",
                        kind="consequence",
                    )
            else:
                human_actions[seat] = order.action
                if seat == "governments":
                    gov_deal_response = order.deal_response
                if order.ai_message:
                    seat_ai_msgs[seat] = order.ai_message
                    self.seat_ai_threads[seat].append({"role": "user", "content": order.ai_message})

        self.pending_orders.clear()
        # Never pass any seat's private EYES ONLY message into the shared public broadcast;
        # per-seat replies are generated strictly privately below in seat_latest_reply/threads.
        payload = self.session.step_turn(
            human_actions=human_actions,
            ai_message="",
            deal_response=gov_deal_response,
        )

        # Generate private EYES ONLY AI replies to seats that sent an end-of-turn AI message;
        # clear stale prior-day instant replies for other seats so fresh weekly whispers surface.
        for seat in HUMAN_SEATS:
            if seat not in seat_ai_msgs:
                self.seat_latest_reply.pop(seat, None)
        b = self.session.branch
        cur = b.history[-1]
        fog = compute_fog_view(cur, b.in_force, b.cfg, reveal_truth=False)
        sitrep = build_human_sitrep(cur, fog, b.cfg, human_actor=self.session.human_actor)
        base_whispers = payload.get("seat_whispers", {})
        for seat, msg_text in seat_ai_msgs.items():
            base_w = base_whispers.get(seat, {})
            fallback_body = str(base_w.get("body", ""))
            if not self.session.doctrine.live_llm_active:
                reply_body = f'Re: "{msg_text[:120]}" — {fallback_body}'
            else:
                reply_body = generate_live_ai_reply(
                    b.cfg,
                    self.session.doctrine.codename,
                    msg_text,
                    sitrep,
                    b.in_force["ai"],
                    fallback_body,
                    recent_history=self.seat_ai_threads[seat],
                    seat_label=SEAT_META[seat]["title"],
                )
            self.seat_ai_threads[seat].append({"role": "assistant", "content": reply_body})
            self.seat_latest_reply[seat] = {
                **base_w,
                "body": reply_body,
                "meta": {
                    **(base_w.get("meta") or {}),
                    "eyes_only": True,
                    "target_seat": seat,
                    "replied_to": msg_text[:120],
                },
            }

        # Push concise Consequence Debrief into the shared War Room stream
        last_turn = payload.get("last_turn")
        if last_turn:
            acts = ", ".join(f"{s.upper()}={a}" for s, a in human_actions.items())
            ai_label = last_turn["ai_action"] + (" (?)" if last_turn["ai_masked"] else "")
            if last_turn["ai_secondary"]:
                ai_label += " + " + (
                    "MASKED OP" if last_turn["ai_secondary_masked"] else last_turn["ai_secondary"]
                )
            d = last_turn["deltas"]
            self._push_system(
                f"WEEK {last_turn['turn']} RESOLVED (Day {last_turn['end_day']}): {acts} | "
                f"AI={ai_label}. Enclave {d['enclave_security']:+.1%}, "
                f"Food {d['food_stock_days']:+.1f}d, AI Control {d['ai_control']:+.1%}.",
                kind="consequence",
            )

        if self.session.finished:
            self.status = "finished"
            self.deadline_epoch = None
            ending = payload.get("ending")
            if ending:
                self._push_system(
                    f"{ending['banner']} — {ending['title']}. {ending['trigger_reason']}",
                    kind="consequence",
                )
            else:
                self._push_system(
                    f"CAMPAIGN ENDED // Global: {payload['summary']['outcome_label']} · "
                    f"Negotiator Fate: {payload['negotiator_fate']['title']}.",
                    kind="consequence",
                )
        else:
            self._arm_deadline()

    # ------------------------------------------------------------------ personalized view

    def to_player_view(self, player_id: str | None = None) -> dict[str, Any]:
        player = self.players.get(player_id) if player_id else None
        my_seat = player.seat if player else None
        sess_payload = self.session.to_payload()

        # Keep each player's [EYES ONLY] AI whisper & private conversation strictly private!
        whispers = sess_payload.pop("seat_whispers", {})
        my_whisper = (
            self.seat_latest_reply.get(my_seat) or whispers.get(my_seat) if my_seat else None
        )
        my_order_obj = self.pending_orders.get(my_seat) if my_seat else None
        my_menu = [spec.__dict__ for spec in ACTIONS[my_seat]] if my_seat else []

        return {
            "code": self.code,
            "status": self.status,
            "timed": self.timed,
            "host_id": self.host_id,
            "is_host": player_id == self.host_id if player_id else False,
            "server_now": time.time(),
            "deadline_epoch": self.deadline_epoch,
            "seats_meta": SEAT_META,
            "players": [p.to_dict() for p in self.players.values()],
            "locked_seats": sorted(self.pending_orders.keys()),
            "my_player_id": player_id,
            "my_seat": my_seat,
            "my_action_menu": my_menu,
            "my_order": (
                {
                    "action": my_order_obj.action,
                    "internal_directive": my_order_obj.internal_directive,
                    "ai_message": my_order_obj.ai_message,
                    "deal_response": my_order_obj.deal_response,
                }
                if my_order_obj
                else None
            ),
            "my_whisper": my_whisper,
            "my_ai_thread": list(self.seat_ai_threads.get(my_seat, []))[-10:] if my_seat else [],
            "chat": self.chat[-80:],
            "session": sess_payload,
        }


def clean_room_code(code: str) -> str:
    allowed = set(string.ascii_uppercase + string.digits)
    return "".join(ch for ch in code.upper() if ch in allowed)[:8]
