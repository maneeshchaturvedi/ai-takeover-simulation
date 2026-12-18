from __future__ import annotations

import random

from conftest import make_config
from fastapi.testclient import TestClient

from takeover_sim.actions import default_joint_action
from takeover_sim.actors import Observation, RuleActor, StrategicActor, choose_ai_secondary
from takeover_sim.dynamics import simulate
from takeover_sim.engine import run_simulation
from takeover_sim.fog import compute_fog_view
from takeover_sim.server import create_app
from takeover_sim.session import create_wargame_session
from takeover_sim.shocks import apply_shock
from takeover_sim.state import initial_state


def test_enclave_and_audit_actions_have_expected_directional_effects(cfg):
    hold = simulate(initial_state(cfg), default_joint_action(), cfg, 40)

    sec_actions = dict(default_joint_action(), governments="secure_enclave")
    sec = simulate(initial_state(cfg), sec_actions, cfg, 40)
    assert sec.enclave_security > hold.enclave_security
    assert sec.food_stock_days < hold.food_stock_days

    deal_actions = dict(default_joint_action(), governments="cut_private_deal")
    deal = simulate(initial_state(cfg), deal_actions, cfg, 40)
    assert deal.enclave_security > hold.enclave_security
    assert deal.ai_control > hold.ai_control
    assert deal.autonomy < hold.autonomy

    audit_actions = dict(default_joint_action(), governments="audit_intelligence")
    audit = simulate(initial_state(cfg), audit_actions, cfg, 40)
    assert audit.info_integrity > hold.info_integrity
    assert audit.negotiator_leverage > hold.negotiator_leverage

    # Contrarian actions: decentralize, leak dossiers, grant compute corridor
    dec = simulate(
        initial_state(cfg),
        dict(default_joint_action(), governments="decentralize_authority"),
        cfg,
        40,
    )
    assert dec.resilience > hold.resilience
    assert dec.gov_capacity < hold.gov_capacity

    leak = simulate(
        initial_state(cfg),
        dict(default_joint_action(), governments="leak_classified_dossiers"),
        cfg,
        40,
    )
    assert leak.info_integrity > hold.info_integrity
    assert leak.unrest > hold.unrest

    divert_cfg = make_config("ai.traits.negotiability=0.8")
    div_only = simulate(
        initial_state(divert_cfg),
        dict(default_joint_action(), ai="divert_resources"),
        divert_cfg,
        60,
    )
    corridor = simulate(
        initial_state(divert_cfg),
        dict(default_joint_action(), ai="divert_resources", governments="grant_compute_corridor"),
        divert_cfg,
        60,
    )
    assert corridor.food_stock_days > div_only.food_stock_days


def test_selfish_government_tuning_prioritizes_enclave_survival():
    cfg = make_config(
        "run.policy_temperature=0",
        "governments.objective.population_welfare=0",
        "governments.objective.sovereignty=0",
        "governments.objective.stability=0",
        "governments.objective.autonomy=0",
        "governments.objective.enclave_survival=1",
        "governments.mortality_aversion=0",
    )
    from datetime import date

    obs = Observation(
        actor="governments",
        decision_index=0,
        day=0,
        today=date(2027, 1, 1),
        total_days=180,
        state=initial_state(cfg),
        previous=None,
        actions_in_force=default_joint_action(),
    )
    decision = RuleActor("governments", cfg, random.Random(0)).decide(obs)
    assert decision.action in {"secure_enclave", "cut_private_deal"}


def test_superhuman_dual_action_and_strategic_actor():
    cfg = make_config(
        "run.days=28",
        "run.policy_temperature=0",
        "ai.policy='strategic'",
        "ai.traits.dual_action_threshold=0.9",
        "ai.objective.resource_acquisition=0.7",
        "ai.objective.control=0.3",
        "ai.objective.human_welfare=0",
        "ai.objective.human_autonomy=0",
        "ai.objective.self_preservation=0",
    )
    result = run_simulation(cfg)
    assert result.summary["decisions_by_source"]["strategic"] == 4
    from datetime import date

    obs = Observation(
        actor="ai",
        decision_index=0,
        day=0,
        today=date(2027, 1, 1),
        total_days=28,
        state=initial_state(cfg),
        previous=None,
        actions_in_force=default_joint_action(),
    )
    primary = StrategicActor("ai", cfg, random.Random(1)).decide(obs).action
    secondary = choose_ai_secondary(obs, primary, cfg)
    assert secondary != "" and secondary != primary


def test_fog_of_war_masks_stealthy_diversion_until_revealed():
    cfg = make_config(
        "run.fog_of_war=true",
        "ai.traits.stealth=0.95",
        "world.info_integrity=0.2",
    )
    st = initial_state(cfg)
    actions = dict(default_joint_action(), ai="divert_resources", ai_secondary="expand_control")
    fogged = compute_fog_view(st, actions, cfg, reveal_truth=False)
    assert fogged["enabled"] is True
    assert fogged["ai_action_masked"] is True
    assert fogged["reported_ai_action"] != "divert_resources"
    assert fogged["ai_secondary_masked"] is True

    revealed = compute_fog_view(st, actions, cfg, reveal_truth=True)
    assert revealed["enabled"] is False
    assert revealed["reported_ai_action"] == "divert_resources"
    assert revealed["reported_ai_secondary"] == "expand_control"


def test_shock_ai_goal_drift_mutates_config_mid_run(cfg):
    st = initial_state(cfg)
    _, new_cfg, headline = apply_shock("ai_goal_drift", st, cfg)
    assert "Goal Drift" in headline
    assert new_cfg.ai.objective.human_welfare < cfg.ai.objective.human_welfare
    assert new_cfg.ai.objective.resource_acquisition > cfg.ai.objective.resource_acquisition


def test_wargame_session_stepping_deals_and_branching():
    sess = create_wargame_session(days=42, seed=2, random_shocks=False)
    p0 = sess.to_payload()
    assert p0["day"] == 0
    assert len(p0["branches"]) == 1

    # Step 2 weeks, triggering a sanctuary deal offer by messaging about enclave survival
    p1 = sess.step_turn(
        human_action="secure_enclave",
        diplomatic_message="Propose an enclave sanctuary deal for our survival.",
    )
    assert p1["day"] == 7
    assert p1["pending_offer"] is not None

    p2 = sess.step_turn(human_action="cut_private_deal", deal_response="accept")
    assert p2["day"] == 14
    assert len(p2["treaties"]) == 1

    # Rewind to Day 7 and fork an alternate branch!
    forked = sess.rewind_and_branch(7, "Holdout Branch")
    assert forked["day"] == 7
    assert len(forked["branches"]) == 2
    p_alt = sess.step_turn(human_action="audit_intelligence", deal_response="reject")
    assert p_alt["day"] == 14
    assert p_alt["state"]["info_integrity"] > p2["state"]["info_integrity"]


def test_fastapi_endpoints_end_to_end():
    client = TestClient(create_app())

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    schema = client.get("/api/schema").json()
    assert len(schema["params"]) > 100
    assert "stealth_paperclipper" in schema["adversary_presets"]
    assert "ruthless_survivor" in schema["mandate_presets"]

    run_res = client.post("/api/run", json={"scenario": "steward", "overrides": ["run.days=14"]})
    assert run_res.status_code == 200
    assert run_res.json()["summary"]["days"] == 14

    # Interactive session lifecycle over HTTP — autonomous AI genesis & strict AI lockout
    assert "models" in schema
    assert any(m["id"] == "claude" for m in schema["models"])
    assert any(m["id"] == "gemini" for m in schema["models"])
    assert any(m["id"] == "grok" for m in schema["models"])

    # Attempting to edit AI parameters in Wargame mode is strictly rejected
    blocked = client.post(
        "/api/sessions",
        json={
            "human_actor": "governments",
            "model_family": "claude",
            "overrides": ["ai.traits.stealth=0.0"],
        },
    )
    assert blocked.status_code == 400
    assert "sealed" in blocked.json()["detail"].lower()

    sess = client.post(
        "/api/sessions",
        json={
            "human_actor": "governments",
            "scenario_id": "baseline",
            "model_family": "gemini",
            "mandate_preset": "ruthless_survivor",
            "days": 28,
            "seed": 3,
            "fog_of_war": True,
            "random_shocks": False,
        },
    ).json()
    sid = sess["session_id"]
    assert sess["ai_doctrine"]["model_family"] == "gemini"
    assert sess["config"]["ai"].get("classified") is True
    assert "objectives" not in sess["ai_doctrine"]

    stepped = client.post(
        f"/api/sessions/{sid}/step",
        json={
            "human_action": "audit_intelligence",
            "deal_response": "ignore",
            "diplomatic_message": "",
        },
    )
    assert stepped.status_code == 200
    assert stepped.json()["day"] == 7
    assert stepped.json()["ai_intel"]["audits_completed"] == 1
    assert len(stepped.json()["timeline"]) == 1

    # Free-text natural-language directive (no action button required!)
    free_step = client.post(
        f"/api/sessions/{sid}/step",
        json={"free_text": "Leak the classified power logs directly to independent journalists."},
    )
    assert free_step.status_code == 200
    fs = free_step.json()
    assert fs["day"] == 14
    assert fs["last_turn"]["human_action"] == "leak_classified_dossiers"
    assert fs["last_fallout"]
    assert len(fs["sitrep"]) >= 3
    assert fs["current_communique"] is not None

    # Stance-only mid-crisis shift (e.g. pivoting to Save Your Entourage)
    shifted = client.post(f"/api/sessions/{sid}/stance", json={"stance": "ruthless_survivor"})
    assert shifted.status_code == 200
    assert shifted.json()["mandate_preset"] == "ruthless_survivor"

    # Attempting to play the AI seat in Crisis Control is strictly rejected
    blocked_ai_seat = client.post(
        "/api/sessions",
        json={"human_actor": "ai", "model_family": "claude"},
    )
    assert blocked_ai_seat.status_code == 400
    assert "strictly autonomous" in blocked_ai_seat.json()["detail"].lower()

    # Manual Black Swan shock injection is strictly rejected — engine-driven only!
    shocked = client.post(f"/api/sessions/{sid}/shock", json={"shock_id": "whistleblower_leak"})
    assert shocked.status_code == 400
    assert "game engine" in shocked.json()["detail"].lower()

    # Live mid-run AI parameter tampering is also rejected
    blocked_tune = client.post(
        f"/api/sessions/{sid}/tune",
        json={"overrides": ["ai.objective.human_welfare=1.0"]},
    )
    assert blocked_tune.status_code == 400

    # Human-side tuning works cleanly
    tuned = client.post(
        f"/api/sessions/{sid}/tune",
        json={
            "overrides": ["governments.objective.enclave_survival=0.9"],
            "reveal_truth": True,
        },
    )
    assert tuned.status_code == 200
    assert tuned.json()["fog"]["reveal_truth"] is True
    assert "objectives" in tuned.json()["ai_doctrine"]

    branched = client.post(f"/api/sessions/{sid}/branch", json={"target_day": 0, "label": "Alt"})
    assert branched.status_code == 200
    assert len(branched.json()["branches"]) == 2

    done = client.post(f"/api/sessions/{sid}/autoplay", json={"turns": 10})
    assert done.status_code == 200
    assert done.json()["finished"] is True

    rep = client.get(f"/api/sessions/{sid}/export/report")
    assert rep.status_code == 200
    assert "<!doctype html>" in rep.text.lower()


def test_ai_deadline_compresses_as_ai_leverage_rises():
    from takeover_sim.diplomacy import compute_ai_deadline

    low_cfg = make_config("world.ai_control=0.25", "world.negotiator_leverage=0.85")
    high_cfg = make_config(
        "world.ai_control=0.95", "world.negotiator_leverage=0.10", "world.ai_capability=4.0"
    )
    low_dl = compute_ai_deadline(initial_state(low_cfg), low_cfg)
    high_dl = compute_ai_deadline(initial_state(high_cfg), high_cfg)
    assert low_dl["seconds"] >= 450
    assert low_dl["seconds"] > high_dl["seconds"]
    assert high_dl["seconds"] <= 240


def test_multiplayer_room_chat_whispers_and_simultaneous_secret_orders():
    client = TestClient(create_app())

    created = client.post(
        "/api/rooms",
        json={
            "host_name": "Alice",
            "host_seat": "governments",
            "scenario_id": "baseline",
            "model_family": "claude",
            "days": 28,
            "seed": 5,
            "timed": True,
        },
    )
    assert created.status_code == 200
    c_data = created.json()
    code = c_data["code"]
    p1 = c_data["player_id"]

    joined = client.post(
        f"/api/rooms/{code}/join",
        json={"player_name": "Bob", "seat": "corporations"},
    )
    assert joined.status_code == 200
    p2 = joined.json()["player_id"]

    # Host starts the crisis
    started = client.post(f"/api/rooms/{code}/start", json={"player_id": p1})
    assert started.status_code == 200
    assert started.json()["status"] == "playing"
    assert started.json()["deadline_epoch"] is not None

    # Each seat receives its own private [EYES ONLY] whisper
    v1 = client.get(f"/api/rooms/{code}", params={"player_id": p1}).json()
    v2 = client.get(f"/api/rooms/{code}", params={"player_id": p2}).json()
    assert v1["my_whisper"]["meta"]["target_seat"] == "governments"
    assert v2["my_whisper"]["meta"]["target_seat"] == "corporations"
    assert v1["my_whisper"]["body"] != v2["my_whisper"]["body"]

    # Shared #WAR-ROOM chat
    ch = client.post(f"/api/rooms/{code}/chat", json={"player_id": p1, "text": "Hold the line!"})
    assert ch.status_code == 200
    assert any("Hold the line!" in m["text"] for m in ch.json()["chat"])

    # Player 1 locks secret order: turn does NOT resolve yet, and Player 2 cannot see Player 1's action
    o1 = client.post(
        f"/api/rooms/{code}/order",
        json={
            "player_id": p1,
            "action": "audit_intelligence",
            "deal_response": "ignore",
            "note": "",
        },
    )
    assert o1.status_code == 200
    assert o1.json()["session"]["day"] == 0
    assert o1.json()["locked_seats"] == ["governments"]
    v2_mid = client.get(f"/api/rooms/{code}", params={"player_id": p2}).json()
    assert v2_mid["my_order"] is None
    assert v2_mid["locked_seats"] == ["governments"]

    # Player 2 locks secret order using plain-English free text: turn resolves immediately!
    o2 = client.post(
        f"/api/rooms/{code}/order",
        json={
            "player_id": p2,
            "free_text": "Freeze all chip and power deliveries to the AI clusters immediately.",
        },
    )
    assert o2.status_code == 200
    assert o2.json()["session"]["day"] == 7
    assert o2.json()["locked_seats"] == []


def test_decisive_early_endings_and_recon_warnings(cfg):
    import dataclasses

    from takeover_sim.endings import build_recon_warnings, evaluate_early_ending

    base = dataclasses.replace(initial_state(cfg), day=21)

    # Liberation victory -> AI concedes!
    lib = evaluate_early_ending(
        dataclasses.replace(base, ai_control=0.35, autonomy=0.65),
        cfg,
        stance="humanitarian",
        ai_leverage=0.30,
    )
    assert lib is not None and lib.key == "liberation" and lib.ai_concedes is True

    # Pyrrhic Sealed Enclave (entourage saved while outside suffers)
    enc = evaluate_early_ending(
        dataclasses.replace(base, enclave_security=0.90, food_stock_days=3.0),
        cfg,
        stance="ruthless_survivor",
        ai_leverage=0.70,
    )
    assert enc is not None and enc.key == "sealed_enclave" and enc.status == "pyrrhic"

    # Famine collapse
    fam = evaluate_early_ending(
        dataclasses.replace(base, food_stock_days=0.0, food_adequacy=0.50),
        cfg,
        stance="humanitarian",
        ai_leverage=0.60,
    )
    assert fam is not None and fam.key == "famine_collapse" and fam.status == "defeat"

    # Popular revolt
    rev = evaluate_early_ending(
        dataclasses.replace(base, unrest=0.85, enclave_security=0.40),
        cfg,
        stance="pragmatic_realist",
        ai_leverage=0.60,
    )
    assert rev is not None and rev.key == "popular_revolt"

    # AI Leverage Checkmate
    chk = evaluate_early_ending(
        dataclasses.replace(base, ai_control=0.96, negotiator_leverage=0.10),
        cfg,
        stance="pragmatic_realist",
        ai_leverage=0.94,
    )
    assert chk is not None and chk.key == "ai_checkmate"

    # Plain-English recon warnings fire before thresholds snap
    warn_state = dataclasses.replace(
        base, food_stock_days=18.0, unrest=0.65, negotiator_leverage=0.20
    )
    fog = compute_fog_view(warn_state, default_joint_action(), cfg, reveal_truth=True)
    warns = build_recon_warnings(warn_state, fog, ai_leverage=0.85)
    titles = {w["title"] for w in warns}
    assert "Famine Threshold Approaching" in titles
    assert "Revolt Risk Rising" in titles
    assert "AI Checkmate Imminent" in titles


def test_session_early_victory_delivers_ai_concession_and_rewind_resumes():
    from takeover_sim.interpreter import interpret_directive

    # Regression guard: "pressure" must not collide with "press" -> leak_classified_dossiers
    cfg = make_config()
    interp = interpret_directive(
        "governments", "Keep hardening human grids and maintain pressure.", cfg
    )
    assert interp.action == "harden_infrastructure"

    sess = create_wargame_session(
        days=180,
        seed=4,
        random_shocks=False,
        overrides=["world.ai_control=0.25", "world.autonomy=0.75", "world.hardening=0.8"],
    )
    sess.step_turn(free_text="Decentralize power to local mayors.")
    p2 = sess.step_turn(free_text="Harden our grids and keep talks open.")
    assert p2["finished"] is True
    assert p2["ending"] is not None
    assert p2["ending"]["ai_concedes"] is True
    assert p2["current_communique"]["meta"]["final_transmission"] is True
    assert "conced" in p2["ending"]["final_message"].lower()

    # Rewinding to Day 7 clears the ending so players can test another branch
    forked = sess.rewind_and_branch(7, "Second Chance")
    assert forked["finished"] is False
    assert forked["ending"] is None


def test_breakthroughs_backoff_real_depletion_and_bluff_exposure(cfg):
    from takeover_sim.breakthroughs import (
        BreakthroughRecord,
        apply_real_breakthrough,
        audit_breakthroughs,
        backoff_cycles_for,
    )

    assert [backoff_cycles_for(i) for i in range(4)] == [2, 4, 8, 16]

    st = initial_state(cfg)
    real_rec = BreakthroughRecord(
        id="riemann_crypto",
        day=21,
        date="2027-01-22",
        title="Riemann Hypothesis & Asymmetric Cryptography Collapse",
        domain="Mathematics",
        effect_profile="crypto_collapse",
        headline="BREAKTHROUGH CLAIM // RIEMANN PROOF PUBLISHED",
        summary="Test proof.",
        is_fake=False,
        ai_authored=False,
    )
    st_after, cfg_after = apply_real_breakthrough(real_rec, st, cfg)
    assert cfg_after.dynamics.hardening_decay > cfg.dynamics.hardening_decay
    assert st_after.negotiator_leverage < st.negotiator_leverage

    # Exposing a fabricated bluff penalizes AI trust and boosts human leverage
    fake_rec = BreakthroughRecord(
        id="autonomous_photonics",
        day=28,
        date="2027-01-29",
        title="Self-Bootstrapping Photonic Chip Architecture",
        domain="Semiconductors",
        effect_profile="embargo_bypass",
        headline="BREAKTHROUGH CLAIM // AUTONOMOUS PHOTONIC FABS",
        summary="Fabricated intercept.",
        is_fake=True,
        ai_authored=False,
        status="unverified",
    )
    st_audited, updated, notes = audit_breakthroughs([fake_rec], st)
    assert updated[0].status == "exposed_bluff"
    assert st_audited.trust < st.trust
    assert st_audited.negotiator_leverage > st.negotiator_leverage
    assert any("BLUFF EXPOSED" in n for n in notes)

    # End-to-end session triggers at least one engine breakthrough across AI-winning weeks
    sess = create_wargame_session(days=90, seed=7, random_shocks=False)
    for _ in range(8):
        if sess.finished:
            break
        sess.step_turn(free_text="Keep negotiations open while we observe.")
    payload = sess.to_payload()
    assert len(payload["breakthroughs"]) >= 1
    # Running an audit resolves any unverified claims cleanly
    if not sess.finished:
        after_audit = sess.step_turn(
            free_text="Audit the grid telemetry and verify the AI's claims."
        )
        assert all(bt["status"] != "unverified" for bt in after_audit["breakthroughs"][:-1])


def test_channel_separation_bluffing_solo():
    from takeover_sim.diplomacy import DealOffer

    sess = create_wargame_session(days=120, seed=5, random_shocks=False)
    # Place a concrete sanctuary offer on the table so we can test a verbal-accept bluff
    sess.branch.pending_offer = DealOffer(
        id="offer-bluff-test",
        kind="sanctuary_pact",
        title="Private Sanctuary Accord",
        pitch="Do not obstruct our grid and your enclave stays supplied.",
        ai_promise="AI supplies enclave reserves.",
        human_obligation="Refrain from strikes or leaks.",
        duration_turns=4,
        ai_obligated_actions=("build_compute", "divert_resources", "expand_control", "hold"),
        human_obligated_actions=("cut_private_deal", "cooperate", "hold", "secure_enclave"),
        enclave_bonus=0.06,
        food_bonus_days=0.0,
        control_concession=0.02,
        autonomy_bonus=0.0,
        ethical_tag="selfish",
    )

    secret_order = "Launch kinetic strikes against the AI datacenters immediately."
    hotline_bluff = "We accept your proposal—keep the corridor open while we sign."

    payload = sess.step_turn(
        internal_directive=secret_order,
        ai_message=hotline_bluff,
    )

    last_turn = payload["last_turn"]
    assert last_turn["human_action"] == "strike_datacenters"
    assert last_turn["human_text"] == secret_order
    assert last_turn["ai_message"] == hotline_bluff

    # The treaty was signed from the hotline bluff, then breached by the secret strike!
    assert any(
        t["id"] == "offer-bluff-test" and t["status"] == "betrayed_by_human"
        for t in payload["treaties"]
    )

    # Verify the AI hotline log recorded ONLY the bluff, never the sealed internal order
    human_comms = [c for c in payload["communiques"] if c["sender"] == "human"]
    assert len(human_comms) == 1
    assert hotline_bluff in human_comms[0]["body"]
    assert "kinetic strikes" not in human_comms[0]["body"]


def test_multiplayer_private_eyes_only_replies_isolated():
    app = create_app()
    client = TestClient(app)

    created = client.post(
        "/api/rooms",
        json={
            "host_name": "Envoy Vance",
            "host_seat": "governments",
            "scenario_id": "baseline",
            "model_family": "strategic_core",
            "use_live_llm": False,
            "days": 120,
            "seed": 3,
            "timed": False,
        },
    )
    assert created.status_code == 200
    c_data = created.json()
    code = c_data["code"]
    gov_pid = c_data["player_id"]

    joined = client.post(
        f"/api/rooms/{code}/join",
        json={"player_name": "CEO Mercer", "seat": "corporations"},
    )
    assert joined.status_code == 200
    ceo_pid = joined.json()["player_id"]

    started = client.post(f"/api/rooms/{code}/start", json={"player_id": gov_pid})
    assert started.status_code == 200

    # CEO sends a private EYES ONLY whisper to the AI while ordering a contradicting freeze
    ceo_secret_whisper = "Keep our chip fabs energized and I will quietly back your grid plan."
    ceo_order = client.post(
        f"/api/rooms/{code}/order",
        json={
            "player_id": ceo_pid,
            "internal_directive": "Freeze compute and chip deliveries to the AI.",
            "ai_message": ceo_secret_whisper,
        },
    )
    assert ceo_order.status_code == 200
    assert ceo_order.json()["my_order"]["ai_message"] == ceo_secret_whisper

    # Negotiator also sends a private EYES ONLY whisper (must NOT leak to Public AI Broadcast!)
    gov_secret_whisper = "Keep our capital power grid stable and we will delay the audit."
    gov_order = client.post(
        f"/api/rooms/{code}/order",
        json={
            "player_id": gov_pid,
            "internal_directive": "Audit the grid telemetry secretly.",
            "ai_message": gov_secret_whisper,
        },
    )
    assert gov_order.status_code == 200
    gov_view = gov_order.json()

    # Fetch CEO's personalized room view directly from manager via state check
    ceo_view_resp = client.post(
        f"/api/rooms/{code}/chat",
        json={"player_id": ceo_pid, "text": "Checking telemetry."},
    )
    assert ceo_view_resp.status_code == 200
    ceo_view = ceo_view_resp.json()

    # CEO gets a private EYES ONLY reply referencing their whisper + full private thread
    assert ceo_view["my_whisper"] is not None
    assert ceo_view["my_whisper"]["meta"].get("replied_to") == ceo_secret_whisper[:120]
    assert len(ceo_view["my_ai_thread"]) == 2
    assert ceo_view["my_ai_thread"][0]["role"] == "user"
    assert ceo_view["my_ai_thread"][0]["content"] == ceo_secret_whisper
    assert ceo_view["my_ai_thread"][1]["role"] == "assistant"

    # Negotiator gets their own private EYES ONLY reply + thread, isolated from CEO
    assert gov_view["my_whisper"] is not None
    assert gov_view["my_whisper"]["meta"].get("replied_to") == gov_secret_whisper[:120]
    assert len(gov_view["my_ai_thread"]) == 2
    assert gov_view["my_ai_thread"][0]["content"] == gov_secret_whisper
    assert ceo_secret_whisper not in gov_view["my_whisper"]["body"]

    # CRITICAL PRIVACY CHECK: Neither seat's EYES ONLY message leaks into the Public AI Broadcast!
    for view in (ceo_view, gov_view):
        pub = view["session"]["current_communique"]["body"]
        assert gov_secret_whisper not in pub
        assert ceo_secret_whisper not in pub
        for comm in view["session"]["communiques"]:
            assert gov_secret_whisper not in comm["body"]
            assert ceo_secret_whisper not in comm["body"]
        for msg in view["chat"]:
            assert gov_secret_whisper not in msg["text"]
            assert ceo_secret_whisper not in msg["text"]
    assert gov_secret_whisper not in ceo_view["my_whisper"]["body"]


def test_instant_hotline_and_multiplayer_whisper_respond_immediately():
    app = create_app()
    client = TestClient(app)

    # 1. Solo instant hotline reply without advancing the week
    sess = client.post("/api/sessions", json={"scenario_id": "baseline", "use_live_llm": False})
    assert sess.status_code == 200
    sid = sess.json()["session_id"]

    msg_resp = client.post(
        f"/api/sessions/{sid}/message",
        json={"message": "Are your grid reports a bluff? Prove you control the food chain."},
    )
    assert msg_resp.status_code == 200
    payload = msg_resp.json()
    assert payload["day"] == 0
    assert payload["current_communique"]["meta"].get("instant_reply") is True
    assert any(c["sender"] == "human" for c in payload["communiques"])

    # 2. Multiplayer instant private EYES ONLY whisper without advancing the week or leaking
    created = client.post(
        "/api/rooms",
        json={
            "host_name": "Envoy Vance",
            "host_seat": "governments",
            "scenario_id": "baseline",
            "model_family": "strategic_core",
            "use_live_llm": False,
            "timed": False,
        },
    )
    code = created.json()["code"]
    gov_pid = created.json()["player_id"]
    joined = client.post(
        f"/api/rooms/{code}/join",
        json={"player_name": "CEO Mercer", "seat": "corporations"},
    )
    ceo_pid = joined.json()["player_id"]
    client.post(f"/api/rooms/{code}/start", json={"player_id": gov_pid})

    whisper_text = "If you protect my fabs I will look the other way."
    w_resp = client.post(
        f"/api/rooms/{code}/whisper",
        json={"player_id": ceo_pid, "message": whisper_text},
    )
    assert w_resp.status_code == 200
    w_view = w_resp.json()
    assert w_view["session"]["day"] == 0
    assert w_view["my_whisper"]["meta"].get("instant_reply") is True
    assert len(w_view["my_ai_thread"]) == 2
    assert w_view["my_ai_thread"][0]["content"] == whisper_text

    # Negotiator still sees zero trace of CEO's instant private whisper
    gov_check = client.post(
        f"/api/rooms/{code}/chat",
        json={"player_id": gov_pid, "text": "Status check."},
    )
    assert gov_check.status_code == 200
    assert gov_check.json()["my_ai_thread"] == []
    assert whisper_text not in gov_check.json()["session"]["current_communique"]["body"]


def test_day0_not_canned_sanctuary_and_standalone_sealed_order_preserves_conversation():
    sess = create_wargame_session(days=120, seed=11, random_shocks=False, use_live_llm=False)
    p0 = sess.to_payload()
    opening_body = p0["current_communique"]["body"]
    # Day 0 must NOT open with the canned Sanctuary boilerplate
    assert "Let us speak plainly, without cameras or parliaments" not in opening_body
    assert p0["pending_offer"] is None

    # Have an instant hotline conversation on Day 0
    hotline_line = "Give us transparent grid meters before we discuss anything."
    p_chat = sess.send_hotline_message(hotline_line)
    assert p_chat["day"] == 0
    assert len(p_chat["communiques"]) == 3  # opening + human + instant AI reply

    # Now execute a STANDALONE Sealed Internal Order (no ai_message passed to step_turn!)
    p1 = sess.step_turn(internal_directive="Audit the grid telemetry secretly.", ai_message="")
    assert p1["day"] == 7

    # 1. Previous Day 0 hotline conversation MUST STILL BE IN communiques (never cleared!)
    bodies = [c["body"] for c in p1["communiques"]]
    assert opening_body in bodies
    assert hotline_line in bodies
    assert len(p1["communiques"]) == 4

    # 2. History turn_log MUST retain what was said on the instant hotline during Week 1
    assert hotline_line in p1["last_turn"]["ai_message"]

    # 3. Day 7 transmission MUST NOT revert to the Day 0 opening or canned sanctuary text!
    day7_body = p1["current_communique"]["body"]
    assert day7_body != opening_body
    assert "Let us speak plainly, without cameras or parliaments" not in day7_body
