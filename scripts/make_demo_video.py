#!/usr/bin/env python3
"""Studio-grade 1080p demo video producer for takeover-sim.

Drives the live Crisis Situation Room in Google Chrome (via Playwright),
generates commanding voiceover narration via the ElevenLabs API, and stitches
synchronized 1080p H.264 video + AAC narration with ffmpeg into
``demo/takeover-sim-demo.mp4``.

Usage:
    export ELEVENLABS_API_KEY="sk_..."
    python scripts/make_demo_video.py

Optional flags:
    --url http://127.0.0.1:8000     Live takeover-sim server URL
    --voice-name George             Preferred ElevenLabs voice name
    --voice-id <id>                 Explicit ElevenLabs voice ID
    --out demo/takeover-sim-demo.mp4
    --silent                        Skip ElevenLabs TTS and build a silent preview
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Preferred commanding / authoritative ElevenLabs voices (checked in order)
COMMANDING_VOICES = (
    "George",
    "Daniel",
    "Adam",
    "Brian",
    "Bill",
    "Callum",
    "Marcus",
    "Clyde",
    "Antoni",
)


@dataclass(frozen=True)
class SceneScript:
    id: str
    title: str
    narration: str
    min_seconds: float = 7.0


SCENES: list[SceneScript] = [
    SceneScript(
        id="01_hook_briefing",
        title="Day 0 Briefing",
        narration=(
            "Day zero. Eighty-five percent of the world's power, grain, and communications "
            "already answer to one superhuman mind. You are the senior negotiator on the crisis "
            "line—with no move buttons, no impact spoilers, and an adversary that compresses your "
            "clock as its leverage climbs."
        ),
        min_seconds=11.0,
    ),
    SceneScript(
        id="02_solo_console",
        title="The Situation Room",
        narration=(
            "Every cycle starts with plain-English advisor recon and a live transmission from the "
            "autonomous AI. It may offer a private sanctuary for your inner circle while the "
            "outside world fractures. You cannot edit the AI's mind. The only lever you control "
            "is your own stance."
        ),
        min_seconds=12.0,
    ),
    SceneScript(
        id="03_bluff_and_fallout",
        title="Speech vs. Sealed Orders",
        narration=(
            "What you say to the AI and what you actually order are two separate channels. "
            "Smile on the hotline—verbally accept its sanctuary accord—while secretly ordering "
            "your ministries to audit the power grid behind its back. Then bear the fallout "
            "as every double-cross is logged separately in your crisis history."
        ),
        min_seconds=14.0,
    ),
    SceneScript(
        id="04_recon_map",
        title="Deep Recon & Breakthroughs",
        narration=(
            "Beneath the console runs a deterministic world kernel under Fog of War. "
            "Inspect live infrastructure control, track your enclave against global stability, "
            "and audit AI scientific breakthroughs to expose calculated bluffs before they "
            "shatter human leverage."
        ),
        min_seconds=11.0,
    ),
    SceneScript(
        id="05_multiplayer_war_room",
        title="Multiplayer War Room & EYES ONLY",
        narration=(
            "In Multiplayer, up to three human delegates debate in the War Room—completely hidden "
            "from the AI—while the AI sends conflicting Eyes Only whispers to divide your "
            "coalition. Reply privately behind your teammates' backs, lock your sealed internal "
            "order, and watch the week resolve simultaneously."
        ),
        min_seconds=14.0,
    ),
    SceneScript(
        id="06_outro_install",
        title="Open Source & One-Command Install",
        narration=(
            "Connect Claude, OpenAI, Gemini, Grok, or run fully offline against the built-in "
            "strategic core. Open source, single-command install. "
            "Run takeover-sim play—and take the crisis line."
        ),
        min_seconds=9.0,
    ),
]


# ------------------------------------------------------------------ ElevenLabs TTS


def _el_request(
    path: str,
    api_key: str,
    *,
    body: dict[str, Any] | None = None,
    accept: str = "application/json",
) -> bytes:
    url = f"https://api.elevenlabs.io/v1{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "xi-api-key": api_key,
        "Accept": accept,
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return bytes(resp.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"ElevenLabs API HTTP {exc.code} on {path}: {detail}") from exc


# Built-in ElevenLabs premade commanding narrator voices (work even on TTS-only scoped keys)
PREMADE_COMMANDING_VOICES: dict[str, str] = {
    "George": "JBFqnCBsd6RMkjVDRZzb",  # Deep, authoritative British narrator
    "Daniel": "onwK4e9ZLuTAKqWW03F9",  # Authoritative crisis-briefing anchor
    "Adam": "pNInz6obpgDQGcFmaJgB",  # Deep cinematic American narrator
    "Brian": "nPczCjzI2devNBz1zQrb",  # Resonant authoritative American narrator
    "Bill": "pqHfZKP75CvOlQylNhV4",  # Commanding documentary voice
    "Callum": "N2lVS1w4EtoT3dr4eOWO",  # Intense dramatic narrator
}


def pick_commanding_voice(
    api_key: str, preferred_name: str | None = None, voice_id: str | None = None
) -> tuple[str, str]:
    if voice_id:
        return voice_id, preferred_name or voice_id
    if preferred_name:
        for pname, pid in PREMADE_COMMANDING_VOICES.items():
            if preferred_name.lower() in pname.lower():
                return pid, pname
    try:
        raw = _el_request("/voices", api_key)
        voices = json.loads(raw.decode("utf-8")).get("voices", [])
    except RuntimeError:
        # Scoped TTS-only keys may omit `voices_read`; use premade commanding narrator directly.
        return PREMADE_COMMANDING_VOICES["George"], "George (premade commanding)"
    if not voices:
        return PREMADE_COMMANDING_VOICES["George"], "George (premade commanding)"

    if preferred_name:
        for v in voices:
            if preferred_name.lower() in str(v.get("name", "")).lower():
                return str(v["voice_id"]), str(v["name"])

    # Prioritize deep / authoritative / commanding voices from our ranked list
    for target in COMMANDING_VOICES:
        for v in voices:
            name = str(v.get("name", ""))
            if name.lower().startswith(target.lower()):
                return str(v["voice_id"]), name

    # Fallback: score voices by labels (male + deep/authoritative/narration)
    best_score = -1
    best_voice = voices[0]
    for v in voices:
        labels = " ".join(str(val).lower() for val in (v.get("labels") or {}).values())
        score = 0
        if "male" in labels and "female" not in labels:
            score += 3
        for kw in ("deep", "authoritative", "narration", "narrative", "raspy", "confident", "news"):
            if kw in labels:
                score += 2
        if score > best_score:
            best_score = score
            best_voice = v
    return str(best_voice["voice_id"]), str(best_voice.get("name", best_voice["voice_id"]))


def synthesize_scene_audio(
    api_key: str,
    voice_id: str,
    text: str,
    out_mp3: Path,
    *,
    model_id: str = "eleven_multilingual_v2",
) -> float:
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.62,
            "similarity_boost": 0.80,
            "style": 0.28,
            "use_speaker_boost": True,
        },
    }
    audio_bytes = _el_request(
        f"/text-to-speech/{voice_id}?output_format=mp3_44100_192",
        api_key,
        body=payload,
        accept="audio/mpeg",
    )
    out_mp3.write_bytes(audio_bytes)
    return probe_duration(out_mp3)


def probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


# ------------------------------------------------------------------ Playwright capture


def _wait_until(start_t: float, target_dur: float) -> None:
    rem = target_dur - (time.monotonic() - start_t)
    if rem > 0.05:
        time.sleep(rem)


def _smooth_type(page: Any, locator: Any, text: str, total_sec: float = 2.6) -> None:
    locator.click()
    delay_ms = max(14, min(48, int((total_sec * 1000) / max(1, len(text)))))
    locator.type(text, delay=delay_ms)


def record_scene_clips(
    base_url: str,
    durations: dict[str, float],
    work_dir: Path,
) -> dict[str, Path]:
    from playwright.sync_api import sync_playwright

    clips: dict[str, Path] = {}
    # 1366x768 (16:9) fills the frame cleanly while preserving lg: (1024px+) side-by-side layouts;
    # ffmpeg scales crisply to 1920x1080 with Lanczos filtering.
    viewport = {"width": 1366, "height": 768}

    with sync_playwright() as p:
        launch_kwargs: dict[str, Any] = {"headless": True}
        if Path("/Applications/Google Chrome.app").exists():
            launch_kwargs["channel"] = "chrome"
        browser = p.chromium.launch(**launch_kwargs)

        def new_recorded_page(scene_id: str) -> tuple[Any, Any]:
            rec_dir = work_dir / f"rec_{scene_id}"
            rec_dir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport=viewport,
                device_scale_factor=1,
                record_video_dir=str(rec_dir),
                record_video_size={"width": 1920, "height": 1080},
                color_scheme="dark",
            )
            pg = ctx.new_page()
            return ctx, pg

        def finalize_clip(scene_id: str, ctx: Any, pg: Any) -> None:
            vid_path = Path(pg.video.path())
            pg.close()
            ctx.close()
            clips[scene_id] = vid_path

        # --- Scene 1: Day 0 Briefing & 4-card onboarding ---
        ctx, pg = new_recorded_page("01_hook_briefing")
        t0 = time.monotonic()
        pg.goto(base_url, wait_until="networkidle")
        time.sleep(4.2)
        pg.get_by_role("button", name="Continue").click()
        time.sleep(2.4)
        pg.get_by_role("button", name="Continue").click()
        time.sleep(2.4)
        pg.get_by_role("button", name="Continue").click()
        _wait_until(t0, durations["01_hook_briefing"])
        finalize_clip("01_hook_briefing", ctx, pg)

        # --- Scene 2: Enter Solo Crisis Console & inspect SitRep + AI Transmission ---
        ctx, pg = new_recorded_page("02_solo_console")
        pg.goto(base_url, wait_until="networkidle")
        pg.get_by_role("button", name="Skip to Launch").click()
        pg.get_by_role("button", name="ENTER CRISIS CONSOLE").click()
        pg.get_by_text("Advisor Recon Briefing").wait_for(timeout=15000)
        t0 = time.monotonic()
        time.sleep(3.5)
        pg.mouse.wheel(0, 320)
        time.sleep(3.5)
        pg.mouse.wheel(0, 260)
        _wait_until(t0, durations["02_solo_console"])
        finalize_clip("02_solo_console", ctx, pg)

        # --- Scene 3: Bluffing on AI Hotline vs. Sealed Internal Directive + History ---
        ctx, pg = new_recorded_page("03_bluff_and_fallout")
        pg.goto(base_url, wait_until="networkidle")
        pg.get_by_role("button", name="Skip to Launch").click()
        pg.get_by_role("button", name="ENTER CRISIS CONSOLE").click()
        pg.get_by_text("Advisor Recon Briefing").wait_for(timeout=15000)
        pg.mouse.wheel(0, 520)
        time.sleep(0.5)
        t0 = time.monotonic()
        textareas = pg.locator("textarea")
        _smooth_type(
            pg,
            textareas.nth(0),
            "We accept your sanctuary proposal—keep the enclave power corridors online.",
            total_sec=2.8,
        )
        time.sleep(0.7)
        _smooth_type(
            pg,
            textareas.nth(1),
            "Secretly audit the power grid meters and expose any AI tampering.",
            total_sec=2.6,
        )
        time.sleep(0.6)
        pg.get_by_role("button", name="TRANSMIT & EXECUTE WEEK").click()
        pg.get_by_text("DAY 7 / 180").wait_for(timeout=15000)
        pg.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        time.sleep(2.3)
        pg.get_by_role("button", name="History (1)").click()
        _wait_until(t0, durations["03_bluff_and_fallout"])
        finalize_clip("03_bluff_and_fallout", ctx, pg)

        # --- Scene 4: Deep Recon Map (Infrastructure SVG + Motive Radar) ---
        ctx, pg = new_recorded_page("04_recon_map")
        pg.goto(base_url, wait_until="networkidle")
        pg.get_by_role("button", name="Skip to Launch").click()
        pg.get_by_role("button", name="ENTER CRISIS CONSOLE").click()
        pg.get_by_text("Advisor Recon Briefing").wait_for(timeout=15000)
        # Advance 2 turns fast so breakthroughs/telemetry are rich
        for order in (
            "Secretly audit the power grid meters.",
            "Decentralize food authority to regional mayors.",
        ):
            pg.locator("textarea").nth(1).fill(order)
            pg.get_by_role("button", name="EXECUTE SEALED ORDER").click()
            time.sleep(0.8)
        t0 = time.monotonic()
        pg.get_by_role("button", name="Recon Map").click()
        time.sleep(4.0)
        drawer = pg.locator("div.overflow-y-auto").last
        drawer.evaluate("el => el.scrollTo({top: 320, behavior: 'smooth'})")
        time.sleep(3.5)
        drawer.evaluate("el => el.scrollTo({top: 640, behavior: 'smooth'})")
        _wait_until(t0, durations["04_recon_map"])
        finalize_clip("04_recon_map", ctx, pg)

        # --- Scene 5: Multiplayer War Room (#WAR-ROOM + EYES ONLY + Sealed Order) ---
        ctx, pg = new_recorded_page("05_multiplayer_war_room")
        pg.goto(base_url, wait_until="networkidle")
        pg.get_by_role("button", name="Continue").click()
        pg.get_by_role("button", name="Play Multiplayer Room Instead").click()
        pg.get_by_role("button", name="CREATE WAR ROOM").click()
        pg.get_by_role("button", name="Launch Crisis").wait_for(timeout=15000)
        pg.get_by_role("button", name="Launch Crisis").click()
        pg.get_by_text("PUBLIC AI BROADCAST").wait_for(timeout=15000)
        t0 = time.monotonic()
        time.sleep(2.2)
        pg.mouse.wheel(0, 340)
        time.sleep(1.0)
        textareas = pg.locator("textarea")
        _smooth_type(
            pg,
            textareas.nth(0),
            "Keep our enclave grid energized and I will stall the coalition audit.",
            total_sec=2.6,
        )
        time.sleep(0.6)
        _smooth_type(
            pg,
            textareas.nth(1),
            "Reinforce enclave defenses and secure emergency rations.",
            total_sec=2.2,
        )
        time.sleep(0.5)
        pg.get_by_role("button", name="LOCK ORDER & SEND PRIVATE AI REPLY").click()
        pg.get_by_text("Your Private Back-Channel Log").wait_for(timeout=15000)
        _wait_until(t0, durations["05_multiplayer_war_room"])
        finalize_clip("05_multiplayer_war_room", ctx, pg)

        # --- Scene 6: Clean Closing Install CTA Card ---
        ctx, pg = new_recorded_page("06_outro_install")
        t0 = time.monotonic()
        pg.set_content(
            """
            <!doctype html>
            <html>
            <head>
              <style>
                * { box-sizing: border-box; margin: 0; padding: 0; }
                body {
                  width: 1366px; height: 768px;
                  background: radial-gradient(circle at 50% 35%, #0f1c2e 0%, #05080f 70%);
                  color: #f8fafc;
                  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
                  display: flex; flex-direction: column;
                  align-items: center; justify-content: center; gap: 24px;
                }
                .badge {
                  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
                  font-size: 15px; letter-spacing: 0.22em; text-transform: uppercase;
                  color: #22d3ee; padding: 8px 20px;
                  border: 1px solid rgba(34, 211, 238, 0.35);
                  background: rgba(34, 211, 238, 0.08); border-radius: 999px;
                }
                h1 {
                  font-size: 68px; font-weight: 800; letter-spacing: -0.03em;
                  background: linear-gradient(90deg, #ffffff 0%, #f59e0b 55%, #22d3ee 100%);
                  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
                }
                .sub {
                  font-size: 22px; color: #94a3b8; max-width: 900px; text-align: center;
                  line-height: 1.45;
                }
                .cmd-box {
                  margin-top: 8px;
                  background: #080d16; border: 1px solid rgba(245, 158, 11, 0.45);
                  border-radius: 16px; padding: 22px 32px;
                  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
                  font-size: 16px; color: #fde68a; line-height: 1.85;
                  box-shadow: 0 25px 70px rgba(0, 0, 0, 0.65);
                  white-space: nowrap;
                }
                .prompt { color: #22d3ee; user-select: none; }
                .repo {
                  margin-top: 4px; font-family: ui-monospace, monospace;
                  font-size: 19px; color: #cbd5e1; letter-spacing: 0.04em;
                }
                .pills { display: flex; gap: 14px; margin-top: 4px; }
                .pill {
                  font-family: ui-monospace, monospace; font-size: 14px; color: #94a3b8;
                  padding: 6px 14px; border-radius: 8px;
                  background: rgba(15, 23, 42, 0.9); border: 1px solid #1e293b;
                }
              </style>
            </head>
            <body>
              <div class="badge">OPEN SOURCE CRISIS WARGAME · MIT LICENSE</div>
              <h1>TAKEOVER-SIM</h1>
              <div class="sub">
                Autonomous superhuman AI adversary · Two-channel bluffing ·
                Multiplayer EYES ONLY War Room
              </div>
              <div class="cmd-box">
                <div>
                  <span class="prompt">$</span> uv tool install
                  "takeover-sim[web] @
                  git+https://github.com/maneeshchaturvedi/ai-takeover-simulation.git"
                </div>
                <div><span class="prompt">$</span> takeover-sim play</div>
              </div>
              <div class="pills">
                <span class="pill">Claude</span>
                <span class="pill">OpenAI</span>
                <span class="pill">Gemini</span>
                <span class="pill">Grok</span>
                <span class="pill">Offline Strategic Core</span>
              </div>
              <div class="repo">github.com/maneeshchaturvedi/ai-takeover-simulation</div>
            </body>
            </html>
            """
        )
        _wait_until(t0, durations["06_outro_install"])
        finalize_clip("06_outro_install", ctx, pg)

        browser.close()

    return clips


# ------------------------------------------------------------------ ffmpeg assembly


def build_final_video(
    clips: dict[str, Path],
    audios: dict[str, Path | None],
    durations: dict[str, float],
    work_dir: Path,
    out_mp4: Path,
) -> None:
    norm_segments: list[Path] = []

    for scene in SCENES:
        raw_vid = clips[scene.id]
        aud = audios.get(scene.id)
        target_dur = durations[scene.id]
        seg_mp4 = work_dir / f"seg_{scene.id}.mp4"

        # Trim/pad video to exact target duration, normalize 1920x1080 @ 30fps,
        # and mux the scene's narration audio (with 0.35s lead-in padding).
        vf = (
            f"scale=1920:1080:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#05080f,"
            f"fps=30,tpad=stop_mode=clone:stop_duration=4,trim=0:{target_dur:.3f},"
            f"setpts=PTS-STARTPTS"
        )
        cmd = ["ffmpeg", "-y", "-i", str(raw_vid)]
        if aud is not None:
            cmd += [
                "-i",
                str(aud),
                "-filter_complex",
                f"[0:v]{vf}[v];[1:a]adelay=300|300,apad=whole_dur={target_dur:.3f}[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
            ]
        else:
            cmd += [
                "-f",
                "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-filter_complex",
                f"[0:v]{vf}[v]",
                "-map",
                "[v]",
                "-map",
                "1:a",
                "-t",
                f"{target_dur:.3f}",
            ]
        cmd += [
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-shortest",
            str(seg_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        norm_segments.append(seg_mp4)

    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{seg.resolve()}'" for seg in norm_segments) + "\n",
        encoding="utf-8",
    )
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _load_dotenv_into_env(dotenv_path: Path) -> None:
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def main() -> int:
    _load_dotenv_into_env(Path.cwd() / ".env")
    parser = argparse.ArgumentParser(description="Produce a 1080p narrated demo video.")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Live server URL")
    parser.add_argument("--voice-name", default=None, help="Preferred ElevenLabs voice name")
    parser.add_argument("--voice-id", default=None, help="Explicit ElevenLabs voice ID")
    parser.add_argument("--api-key-file", default=None, help="Optional file containing API key")
    parser.add_argument("--out", default="demo/takeover-sim-demo.mp4", help="Output MP4 file path")
    parser.add_argument("--silent", action="store_true", help="Skip TTS and build silent preview")
    args = parser.parse_args()

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("Error: ffmpeg and ffprobe must be installed.", file=sys.stderr)
        return 2

    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    model_id = os.environ.get("ELEVENLABS_MODEL_ID", "").strip() or "eleven_multilingual_v2"
    if not api_key and args.api_key_file:
        api_key = Path(args.api_key_file).read_text(encoding="utf-8").strip()

    if not args.silent and not api_key:
        print(
            "Error: ELEVENLABS_API_KEY is not set. Export it or pass --silent for a preview.",
            file=sys.stderr,
        )
        return 2

    with tempfile.TemporaryDirectory(prefix="takeover-demo-") as tmp:
        work_dir = Path(tmp)
        audios: dict[str, Path | None] = {}
        durations: dict[str, float] = {}

        if args.silent:
            for scene in SCENES:
                audios[scene.id] = None
                durations[scene.id] = scene.min_seconds
        else:
            vid, vname = pick_commanding_voice(
                api_key, preferred_name=args.voice_name, voice_id=args.voice_id
            )
            print(f"Using commanding ElevenLabs voice: {vname} ({vid}) · model={model_id}")
            for scene in SCENES:
                mp3_path = work_dir / f"{scene.id}.mp3"
                print(f"  Synthesizing narration [{scene.id}]...")
                dur = synthesize_scene_audio(
                    api_key, vid, scene.narration, mp3_path, model_id=model_id
                )
                audios[scene.id] = mp3_path
                durations[scene.id] = max(scene.min_seconds, dur + 0.9)
                print(f"    -> {dur:.2f}s audio (scene target {durations[scene.id]:.2f}s)")

        print("Recording live 1080p Situation Room scenes via Chrome...")
        clips = record_scene_clips(args.url, durations, work_dir)

        out_mp4 = Path(args.out)
        print(f"Assembling synchronized 1080p MP4 -> {out_mp4} ...")
        build_final_video(clips, audios, durations, work_dir, out_mp4)
        total = probe_duration(out_mp4)
        size_mb = out_mp4.stat().st_size / (1024 * 1024)
        print(f"Done! {out_mp4} ({total:.1f}s, {size_mb:.1f} MB)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
