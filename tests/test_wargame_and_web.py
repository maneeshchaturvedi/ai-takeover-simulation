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

    shocked = client.post(f"/api/sessions/{sid}/shock", json={"shock_id": "whistleblower_leak"})
    assert shocked.status_code == 200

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
