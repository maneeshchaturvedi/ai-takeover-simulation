"""FastAPI backend for the interactive Situation Room & Sandbox web app.

Optional dependency group: ``pip install -e ".[web]"``.
Run via ``takeover-sim serve`` (or ``uvicorn takeover_sim.server:app --reload``).
"""

from __future__ import annotations

import asyncio
import json
import threading
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from takeover_sim import __version__
from takeover_sim.actions import ACTIONS
from takeover_sim.actors.llm import LLMError
from takeover_sim.ai_genesis import MODEL_CATALOG
from takeover_sim.config import (
    ConfigError,
    apply_overrides,
    config_from_dict,
    iter_params,
    load_raw,
)
from takeover_sim.engine import RunResult, run_simulation, write_run
from takeover_sim.metrics import OUTCOMES, summarize
from takeover_sim.report import (
    compare_report_data,
    render,
    run_report_data,
    sweep_report_data,
    write_report,
)
from takeover_sim.rooms import SEAT_META, MultiplayerRoom, clean_room_code
from takeover_sim.session import (
    AI_ADVERSARY_PRESETS,
    NEGOTIATOR_MANDATES,
    SimulationSession,
    create_wargame_session,
)
from takeover_sim.shocks import shock_catalog_payload
from takeover_sim.sweep import (
    JobResult,
    grid_jobs,
    parse_vary,
    run_jobs,
    scenario_jobs,
    seeds_from,
)

# ------------------------------------------------------------------ paths & state


def _package_dir() -> Path:
    return Path(__file__).resolve().parent


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in (here.parent.parent.parent, Path.cwd()):
        if (parent / "scenarios").is_dir():
            return parent
    return Path.cwd()


def _scenarios_dir(root: Path) -> Path:
    candidate = root / "scenarios"
    if candidate.is_dir():
        return candidate
    bundled = _package_dir() / "_bundled_scenarios"
    if bundled.is_dir():
        return bundled
    return candidate


def _web_dist_dir(root: Path) -> Path | None:
    for candidate in (root / "web" / "dist", _package_dir() / "_web_dist"):
        if candidate.is_dir() and (candidate / "index.html").is_file():
            return candidate
    return None


class ServerState:
    """In-memory store for interactive sessions, multiplayer rooms, and sweep jobs."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or _repo_root()
        self.sessions: dict[str, SimulationSession] = {}
        self.rooms: dict[str, MultiplayerRoom] = {}
        self.room_sockets: dict[str, dict[str, WebSocket]] = {}
        self.jobs: dict[str, dict[str, Any]] = {}
        self.lock = threading.Lock()


# ------------------------------------------------------------------ request models


class RunRequest(BaseModel):
    scenario: str | None = None
    overrides: list[str] = Field(default_factory=list)
    raw_config: dict[str, Any] | None = None
    save: bool = False


class CompareScenarioItem(BaseModel):
    name: str
    scenario: str | None = None
    overrides: list[str] = Field(default_factory=list)
    description: str = ""


class CompareRequest(BaseModel):
    scenarios: list[CompareScenarioItem]
    seeds: int = Field(default=10, ge=1, le=200)
    shared_overrides: list[str] = Field(default_factory=list)


class SweepRequest(BaseModel):
    scenario: str | None = None
    overrides: list[str] = Field(default_factory=list)
    vary: list[str]
    seeds: int = Field(default=6, ge=1, le=100)


class CreateSessionRequest(BaseModel):
    human_actor: str = "governments"
    scenario_id: str | None = None
    model_family: str = "claude"
    model_id: str = ""
    base_url: str = ""
    use_live_llm: bool = False
    mandate_preset: str = "pragmatic_realist"
    days: int = Field(default=180, ge=14, le=1095)
    seed: int = Field(default=1, ge=0)
    fog_of_war: bool = True
    random_shocks: bool = True
    overrides: list[str] = Field(default_factory=list)


class StepSessionRequest(BaseModel):
    human_action: str | None = None
    internal_directive: str = ""
    ai_message: str = ""
    free_text: str = ""
    deal_response: str = "ignore"
    diplomatic_message: str = ""
    inject_shock_id: str | None = None


class StanceRequest(BaseModel):
    stance: str


class HotlineMessageRequest(BaseModel):
    message: str


class RoomWhisperRequest(BaseModel):
    player_id: str
    message: str


class ShockRequest(BaseModel):
    shock_id: str


class TuneRequest(BaseModel):
    overrides: list[str] = Field(default_factory=list)
    reveal_truth: bool | None = None


class BranchRequest(BaseModel):
    target_day: int = Field(ge=0)
    label: str = ""


class SwitchBranchRequest(BaseModel):
    branch_id: str


class AutoplayRequest(BaseModel):
    turns: int = Field(default=4, ge=1, le=200)


class CreateRoomRequest(BaseModel):
    host_name: str = "Senior Negotiator"
    host_seat: str = "governments"
    scenario_id: str | None = "baseline"
    model_family: str = "claude"
    model_id: str = ""
    base_url: str = ""
    use_live_llm: bool = False
    days: int = Field(default=180, ge=14, le=1095)
    seed: int = Field(default=1, ge=0)
    fog_of_war: bool = True
    random_shocks: bool = True
    timed: bool = True
    overrides: list[str] = Field(default_factory=list)


class JoinRoomRequest(BaseModel):
    player_name: str = "Delegate"
    seat: str | None = None


class ClaimSeatRequest(BaseModel):
    player_id: str
    seat: str | None = None


class RoomStartRequest(BaseModel):
    player_id: str


class RoomOrderRequest(BaseModel):
    player_id: str
    action: str = ""
    internal_directive: str = ""
    ai_message: str = ""
    free_text: str = ""
    deal_response: str = "ignore"
    note: str = ""


class RoomChatRequest(BaseModel):
    player_id: str
    text: str


NON_ADVERSARIAL_SCENARIOS = frozenset({"steward", "liberator"})


def _resolve_crisis_scenario(root: Path, scenario_id: str | None) -> str | None:
    if not scenario_id or scenario_id == "custom":
        return None
    stem = Path(scenario_id).stem
    if stem in NON_ADVERSARIAL_SCENARIOS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Scenario '{stem}' is an agreeable-AI Research Recon baseline only. "
                "Crisis Control requires an adversarial superhuman AI."
            ),
        )
    candidate = _scenarios_dir(root) / f"{stem}.toml"
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return str(candidate)


def _load_scenario_raw(root: Path, scenario: str | None) -> dict[str, Any]:
    if not scenario:
        return {}
    clean = Path(scenario).name
    if not clean.endswith(".toml"):
        clean += ".toml"
    path = _scenarios_dir(root) / clean
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario}' not found.")
    return load_raw(path)


def _list_scenarios(root: Path) -> list[dict[str, Any]]:
    folder = _scenarios_dir(root)
    if not folder.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for path in sorted(folder.glob("*.toml")):
        try:
            raw = load_raw(path)
            cfg = config_from_dict(raw)
        except ConfigError:
            continue
        items.append(
            {
                "id": path.stem,
                "name": cfg.run.name,
                "description": cfg.run.description,
                "config": cfg.to_dict(),
            }
        )
    return items


# ------------------------------------------------------------------ app factory


def create_app(root: Path | None = None) -> FastAPI:
    state = ServerState(root)
    api = FastAPI(title="takeover-sim Situation Room API", version=__version__)

    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_session(sid: str) -> SimulationSession:
        with state.lock:
            sess = state.sessions.get(sid)
        if sess is None:
            raise HTTPException(status_code=404, detail=f"Session '{sid}' not found.")
        return sess

    @api.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @api.get("/api/schema")
    def schema() -> dict[str, Any]:
        params = [
            {
                "path": info.path,
                "section": info.path.split(".", 1)[0],
                "type": info.type,
                "default": list(info.default) if info.default == () else info.default,
                "lo": info.lo,
                "hi": info.hi,
                "choices": list(info.choices) if info.choices is not None else None,
                "doc": info.doc,
            }
            for info in iter_params()
        ]
        models = [m.to_dict() for m in MODEL_CATALOG]
        # Auto-select the first live API model with a configured key, else offline strategic core
        live_ready = next(
            (
                m["id"]
                for m in models
                if m["provider"] != "offline" and m["id"] != "ollama" and m["key_configured"]
            ),
            None,
        )
        default_model_family = live_ready or "strategic_core"
        return {
            "version": __version__,
            "params": params,
            "actions": {
                actor: [spec.__dict__ for spec in specs] for actor, specs in ACTIONS.items()
            },
            "outcomes": [o.__dict__ for o in OUTCOMES],
            "shocks": shock_catalog_payload(),
            "models": models,
            "default_model_family": default_model_family,
            "live_api_available": live_ready is not None,
            "seats": SEAT_META,
            "adversary_presets": AI_ADVERSARY_PRESETS,
            "mandate_presets": NEGOTIATOR_MANDATES,
            "scenarios": _list_scenarios(state.root),
        }

    # ---- Sandbox: instant single run -----------------------------------------

    @api.post("/api/run")
    def api_run(req: RunRequest) -> dict[str, Any]:
        try:
            base = (
                dict(req.raw_config)
                if req.raw_config is not None
                else _load_scenario_raw(state.root, req.scenario)
            )
            raw = apply_overrides(base, req.overrides)
            cfg = config_from_dict(raw)
            result = run_simulation(cfg)
        except (ConfigError, LLMError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        saved_dir: str | None = None
        if req.save:
            out = state.root / "runs" / f"{cfg.run.name}-seed{cfg.run.seed}"
            write_run(result, out)
            write_report(run_report_data(result), out / "report.html")
            saved_dir = out.name

        report = run_report_data(result)
        extra_series = {
            "day": [s.day for s in result.history],
            "food_stock_days": [round(s.food_stock_days, 2) for s in result.history],
            "info_integrity": [round(s.info_integrity, 4) for s in result.history],
            "enclave_security": [round(s.enclave_security, 4) for s in result.history],
            "negotiator_leverage": [round(s.negotiator_leverage, 4) for s in result.history],
            "gov_capacity": [round(s.gov_capacity, 4) for s in result.history],
            "economy": [round(s.economy, 4) for s in result.history],
        }
        return {
            "summary": result.summary,
            "report": report,
            "extra_series": extra_series,
            "config": cfg.to_dict(),
            "saved_dir": saved_dir,
        }

    # ---- Compare scenarios ---------------------------------------------------

    @api.post("/api/compare")
    def api_compare(req: CompareRequest) -> dict[str, Any]:
        if not req.scenarios or len(req.scenarios) > 8:
            raise HTTPException(status_code=400, detail="Provide between 1 and 8 scenarios.")
        try:
            jobs = []
            descriptions: dict[str, str] = {}
            first_cfg = None
            for item in req.scenarios:
                base = _load_scenario_raw(state.root, item.scenario)
                raw = apply_overrides(base, [*req.shared_overrides, *item.overrides])
                cfg = config_from_dict(raw)
                if first_cfg is None:
                    first_cfg = cfg
                descriptions[item.name] = item.description or cfg.run.description
                jobs.extend(scenario_jobs(raw, item.name, seeds_from(raw, req.seeds)))
            assert first_cfg is not None
            results = run_jobs(jobs, workers=1)
            data = compare_report_data(
                results, descriptions, first_cfg.run.start_date, first_cfg.run.days
            )
            return data
        except (ConfigError, LLMError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ---- Parameter sweep with SSE progress -----------------------------------

    @api.post("/api/sweep")
    def api_sweep(req: SweepRequest) -> dict[str, Any]:
        if not req.vary or len(req.vary) > 2:
            raise HTTPException(status_code=400, detail="Sweep accepts 1 or 2 --vary specs.")
        try:
            base = _load_scenario_raw(state.root, req.scenario)
            raw = apply_overrides(base, req.overrides)
            cfg = config_from_dict(raw)
            vary: dict[str, list[Any]] = {}
            for spec in req.vary:
                path, values = parse_vary(spec)
                if path in vary:
                    raise ConfigError(f"vary lists '{path}' twice")
                vary[path] = values
            jobs = grid_jobs(raw, vary, seeds_from(raw, req.seeds))
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        job_id = uuid.uuid4().hex[:10]
        record: dict[str, Any] = {
            "id": job_id,
            "status": "running",
            "completed": 0,
            "total": len(jobs),
            "error": None,
            "result": None,
        }
        with state.lock:
            state.jobs[job_id] = record

        def worker() -> None:
            try:
                results: list[JobResult] = []
                for job in jobs:
                    res = run_jobs([job], workers=1)[0]
                    results.append(res)
                    with state.lock:
                        record["completed"] += 1
                data = sweep_report_data(
                    results, list(vary), cfg.run.name, cfg.run.start_date, cfg.run.days
                )
                with state.lock:
                    record["result"] = data
                    record["status"] = "done"
            except Exception as exc:
                with state.lock:
                    record["error"] = str(exc)
                    record["status"] = "error"

        threading.Thread(target=worker, daemon=True).start()
        return {"job_id": job_id, "total": len(jobs)}

    @api.get("/api/jobs/{job_id}")
    def api_job_status(job_id: str) -> dict[str, Any]:
        with state.lock:
            rec = state.jobs.get(job_id)
            if rec is None:
                raise HTTPException(status_code=404, detail="Job not found.")
            return dict(rec)

    @api.get("/api/jobs/{job_id}/stream")
    async def api_job_stream(job_id: str) -> StreamingResponse:
        with state.lock:
            if job_id not in state.jobs:
                raise HTTPException(status_code=404, detail="Job not found.")

        async def event_gen() -> AsyncIterator[str]:
            last_sent = -1
            while True:
                with state.lock:
                    rec = dict(state.jobs[job_id])
                if rec["completed"] != last_sent or rec["status"] != "running":
                    last_sent = rec["completed"]
                    payload = {
                        "status": rec["status"],
                        "completed": rec["completed"],
                        "total": rec["total"],
                        "error": rec["error"],
                        "result": rec["result"] if rec["status"] == "done" else None,
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                    if rec["status"] in ("done", "error"):
                        break
                await asyncio.sleep(0.1)

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    # ---- Interactive Crisis Wargame Sessions ---------------------------------

    @api.post("/api/sessions")
    def api_create_session(req: CreateSessionRequest) -> dict[str, Any]:
        try:
            scenario_path = _resolve_crisis_scenario(state.root, req.scenario_id)
            sess = create_wargame_session(
                human_actor=req.human_actor,
                scenario_id=req.scenario_id or "custom",
                scenario_path=scenario_path,
                model_family=req.model_family,
                model_id=req.model_id,
                base_url=req.base_url,
                use_live_llm=req.use_live_llm,
                mandate_preset=req.mandate_preset,
                days=req.days,
                seed=req.seed,
                fog_of_war=req.fog_of_war,
                random_shocks=req.random_shocks,
                lock_ai_params=True,
                overrides=req.overrides,
            )
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        with state.lock:
            state.sessions[sess.id] = sess
        return sess.to_payload()

    @api.get("/api/sessions")
    def api_list_sessions() -> list[dict[str, Any]]:
        with state.lock:
            sessions = list(state.sessions.values())
        return [
            {
                "session_id": s.id,
                "human_actor": s.human_actor,
                "adversary_preset": s.adversary_preset,
                "mandate_preset": s.mandate_preset,
                "day": s.branch.history[-1].day,
                "total_days": s.branch.cfg.run.days,
                "branches": len(s.branches),
                "finished": s.finished,
            }
            for s in sessions
        ]

    @api.get("/api/sessions/{sid}")
    def api_get_session(sid: str) -> dict[str, Any]:
        return get_session(sid).to_payload()

    @api.post("/api/sessions/{sid}/step")
    def api_step_session(sid: str, req: StepSessionRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.step_turn(
                human_action=req.human_action,
                internal_directive=req.internal_directive,
                ai_message=req.ai_message,
                free_text=req.free_text,
                deal_response=req.deal_response,
                diplomatic_message=req.diplomatic_message,
                inject_shock_id=req.inject_shock_id,
            )
        except (ConfigError, LLMError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/message")
    def api_message_session(sid: str, req: HotlineMessageRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.send_hotline_message(req.message)
        except (ConfigError, LLMError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/stance")
    def api_stance_session(sid: str, req: StanceRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.set_stance(req.stance)
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/shock")
    def api_shock_session(sid: str, req: ShockRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.inject_shock(req.shock_id)
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/tune")
    def api_tune_session(sid: str, req: TuneRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.tune_mid_run(req.overrides, reveal_truth=req.reveal_truth)
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/branch")
    def api_branch_session(sid: str, req: BranchRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.rewind_and_branch(req.target_day, label=req.label)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/switch-branch")
    def api_switch_branch(sid: str, req: SwitchBranchRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.switch_branch(req.branch_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/sessions/{sid}/autoplay")
    def api_autoplay_session(sid: str, req: AutoplayRequest) -> dict[str, Any]:
        sess = get_session(sid)
        try:
            return sess.autoplay(req.turns)
        except (ConfigError, LLMError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.get("/api/sessions/{sid}/export/report")
    def api_export_session_report(sid: str) -> HTMLResponse:
        sess = get_session(sid)
        b = sess.branch
        summary = summarize(b.history, b.cfg)
        rr = RunResult(b.cfg, b.history, b.decisions, b.events, summary)
        html = render(run_report_data(rr))
        return HTMLResponse(
            content=html,
            headers={"Content-Disposition": f'attachment; filename="wargame-{sid}-{b.id}.html"'},
        )

    @api.get("/api/sessions/{sid}/export/config")
    def api_export_session_config(sid: str) -> JSONResponse:
        sess = get_session(sid)
        return JSONResponse(
            content=sess.branch.cfg.to_dict(),
            headers={
                "Content-Disposition": f'attachment; filename="wargame-{sid}-{sess.branch.id}.json"'
            },
        )

    # ---- Multiplayer Asymmetric Crisis Rooms (REST + WebSockets) -------------

    def get_room(code: str) -> MultiplayerRoom:
        clean = clean_room_code(code)
        with state.lock:
            room = state.rooms.get(clean)
        if room is None:
            raise HTTPException(status_code=404, detail=f"Room '{clean}' not found.")
        return room

    async def broadcast_room(room: MultiplayerRoom) -> None:
        with state.lock:
            sockets = dict(state.room_sockets.get(room.code, {}))
        dead: list[str] = []
        for pid, ws in sockets.items():
            try:
                await ws.send_json({"type": "room_state", "room": room.to_player_view(pid)})
            except Exception:
                dead.append(pid)
        if dead:
            with state.lock:
                bucket = state.room_sockets.get(room.code, {})
                for pid in dead:
                    bucket.pop(pid, None)
                    if pid in room.players:
                        room.players[pid].connected = False

    @api.post("/api/rooms")
    def api_create_room(req: CreateRoomRequest) -> dict[str, Any]:
        try:
            scenario_path = _resolve_crisis_scenario(state.root, req.scenario_id)
            room = MultiplayerRoom(
                host_name=req.host_name,
                host_seat=req.host_seat,
                scenario_id=req.scenario_id or "custom",
                scenario_path=scenario_path,
                model_family=req.model_family,
                model_id=req.model_id,
                base_url=req.base_url,
                use_live_llm=req.use_live_llm,
                days=req.days,
                seed=req.seed,
                fog_of_war=req.fog_of_war,
                random_shocks=req.random_shocks,
                timed=req.timed,
                overrides=req.overrides,
            )
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        with state.lock:
            state.rooms[room.code] = room
            state.room_sockets[room.code] = {}
        return {
            "code": room.code,
            "player_id": room.host_id,
            "room": room.to_player_view(room.host_id),
        }

    @api.post("/api/rooms/{code}/join")
    async def api_join_room(code: str, req: JoinRoomRequest) -> dict[str, Any]:
        room = get_room(code)
        try:
            player = room.join(req.player_name, preferred_seat=req.seat)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await broadcast_room(room)
        return {
            "code": room.code,
            "player_id": player.id,
            "room": room.to_player_view(player.id),
        }

    @api.get("/api/rooms/{code}")
    def api_get_room(code: str, player_id: str | None = None) -> dict[str, Any]:
        room = get_room(code)
        room.check_timeout()
        return room.to_player_view(player_id)

    @api.post("/api/rooms/{code}/seat")
    async def api_claim_seat(code: str, req: ClaimSeatRequest) -> dict[str, Any]:
        room = get_room(code)
        try:
            room.claim_seat(req.player_id, req.seat)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await broadcast_room(room)
        return room.to_player_view(req.player_id)

    @api.post("/api/rooms/{code}/start")
    async def api_start_room(code: str, req: RoomStartRequest) -> dict[str, Any]:
        room = get_room(code)
        try:
            room.start(req.player_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await broadcast_room(room)
        return room.to_player_view(req.player_id)

    @api.post("/api/rooms/{code}/order")
    async def api_room_order(code: str, req: RoomOrderRequest) -> dict[str, Any]:
        room = get_room(code)
        try:
            room.lock_order(
                req.player_id,
                req.action,
                internal_directive=req.internal_directive,
                ai_message=req.ai_message,
                free_text=req.free_text,
                deal_response=req.deal_response,
                note=req.note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await broadcast_room(room)
        return room.to_player_view(req.player_id)

    @api.post("/api/rooms/{code}/whisper")
    async def api_room_whisper(code: str, req: RoomWhisperRequest) -> dict[str, Any]:
        room = get_room(code)
        try:
            room.whisper_to_ai(req.player_id, req.message)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        # Strictly private: return only to the whispering player, do NOT broadcast!
        return room.to_player_view(req.player_id)

    @api.post("/api/rooms/{code}/chat")
    async def api_room_chat(code: str, req: RoomChatRequest) -> dict[str, Any]:
        room = get_room(code)
        try:
            room.post_chat(req.player_id, req.text)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await broadcast_room(room)
        return room.to_player_view(req.player_id)

    @api.websocket("/ws/rooms/{code}")
    async def ws_room(websocket: WebSocket, code: str, player_id: str = "") -> None:
        clean = clean_room_code(code)
        with state.lock:
            room = state.rooms.get(clean)
        if room is None or player_id not in room.players:
            await websocket.close(code=4404)
            return

        await websocket.accept()
        with state.lock:
            state.room_sockets.setdefault(clean, {})[player_id] = websocket
            room.players[player_id].connected = True
        await broadcast_room(room)

        try:
            while True:
                msg = await websocket.receive_json()
                kind = str(msg.get("type", ""))
                try:
                    if kind == "chat":
                        room.post_chat(player_id, str(msg.get("text", "")))
                    elif kind == "claim_seat":
                        seat = msg.get("seat")
                        room.claim_seat(player_id, str(seat) if seat else None)
                    elif kind == "start":
                        room.start(player_id)
                    elif kind == "lock_order":
                        room.lock_order(
                            player_id,
                            str(msg.get("action", "")),
                            internal_directive=str(msg.get("internal_directive", "")),
                            ai_message=str(msg.get("ai_message", "")),
                            free_text=str(msg.get("free_text", "")),
                            deal_response=str(msg.get("deal_response", "ignore")),
                            note=str(msg.get("note", "")),
                        )
                    elif kind == "whisper_ai":
                        room.whisper_to_ai(player_id, str(msg.get("message", "")))
                        await websocket.send_json(
                            {"type": "room_state", "room": room.to_player_view(player_id)}
                        )
                        continue
                    elif kind == "check_timeout":
                        room.check_timeout()
                except ValueError as exc:
                    await websocket.send_json({"type": "error", "detail": str(exc)})
                    continue
                await broadcast_room(room)
        except WebSocketDisconnect:
            with state.lock:
                state.room_sockets.get(clean, {}).pop(player_id, None)
                if player_id in room.players:
                    room.players[player_id].connected = False
            await broadcast_room(room)

    # ---- Saved Runs History --------------------------------------------------

    @api.get("/api/runs")
    def api_list_runs() -> list[dict[str, Any]]:
        runs_dir = state.root / "runs"
        if not runs_dir.is_dir():
            return []
        out: list[dict[str, Any]] = []
        for child in sorted(runs_dir.iterdir(), reverse=True):
            if not child.is_dir():
                continue
            summary_path = child / "summary.json"
            report_path = child / "report.html"
            if not summary_path.is_file() and not report_path.is_file():
                continue
            summary_data: dict[str, Any] = {}
            if summary_path.is_file():
                try:
                    summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    summary_data = {}
            out.append(
                {
                    "id": child.name,
                    "has_report": report_path.is_file(),
                    "summary": summary_data,
                }
            )
        return out

    @api.get("/api/runs/{run_id}/report")
    def api_get_run_report(run_id: str) -> FileResponse:
        clean = Path(run_id).name
        report_path = state.root / "runs" / clean / "report.html"
        if not report_path.is_file():
            raise HTTPException(status_code=404, detail="Report not found.")
        return FileResponse(report_path, media_type="text/html")

    # ---- Built React SPA static files ----------------------------------------

    dist_dir = _web_dist_dir(state.root)
    if dist_dir is not None:
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            api.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @api.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found.")
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return api


app = create_app()


def run_server(host: str = "127.0.0.1", port: int = 8000, reload: bool = False) -> None:
    import uvicorn

    uvicorn.run(
        "takeover_sim.server:app",
        host=host,
        port=port,
        reload=reload,
    )
