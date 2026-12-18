#!/usr/bin/env python3
"""Cinematic single-run story demo producer for takeover-sim.

Records ONE continuous, real live-Claude playthrough from Day 0 through
a genuine Dark Thriller Ending (Verdict Popup + Declassified AI Brain +
Claude's Final Transmission), followed by a Multiplayer EYES ONLY epilogue
and bold open-source install callout.

Uses ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, and ELEVENLABS_MODEL_ID from
the environment or local .env file.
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


def _load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.is_file():
        return
    for raw in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _synthesize_tts(
    api_key: str,
    voice_id: str,
    model_id: str,
    text: str,
    out_mp3: Path,
) -> float:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_192"
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.70,
            "similarity_boost": 0.84,
            "style": 0.28,
            "use_speaker_boost": True,
            "speed": 0.88,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            out_mp3.write_bytes(resp.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"ElevenLabs HTTP {exc.code}: {detail}") from exc
    return _probe_duration(out_mp3)


@dataclass
class BeatSpan:
    """One recorded continuous span inside a raw Playwright video."""

    source_video: Path
    start_s: float
    end_s: float
    tail_hold_s: float = 0.0


@dataclass
class ActSpec:
    id: str
    chapter_tag: str
    narration: str
    audio_delay_s: float
    spans: list[BeatSpan]


class StoryRecorder:
    """Helper tracking exact monotonic timestamps in an active Playwright video."""

    def __init__(self, page: Any, t0: float) -> None:
        self.page = page
        self.t0 = t0

    def now(self) -> float:
        return time.monotonic() - self.t0

    def sleep(self, sec: float) -> None:
        if sec > 0:
            time.sleep(sec)

    def smooth_scroll(self, y: int, pause: float = 0.8) -> None:
        self.page.evaluate(f"window.scrollTo({{top: {y}, behavior: 'smooth'}})")
        self.sleep(pause)

    def smooth_type(self, locator: Any, text: str, char_ms: int = 34) -> None:
        locator.click()
        self.sleep(0.25)
        locator.type(text, delay=char_ms)

    def set_slider_value(self, locator: Any, value: float) -> None:
        locator.evaluate(
            """(el, val) => {
                const setter = Object.getOwnPropertyDescriptor(
                    window.HTMLInputElement.prototype, 'value'
                ).set;
                setter.call(el, String(val));
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            value,
        )


def record_continuous_story(
    base_url: str, work_dir: Path
) -> tuple[dict[str, list[BeatSpan]], dict[str, str]]:
    """Record ONE continuous live-Claude playthrough + Multiplayer epilogue + Outro.

    Returns (act_spans_by_id, story_meta) where story_meta captures live details
    like the actual ending title/key and AI codename so narration is 100% accurate.
    """
    from playwright.sync_api import sync_playwright

    viewport = {"width": 1366, "height": 768}
    rec_size = {"width": 1920, "height": 1080}
    act_spans: dict[str, list[BeatSpan]] = {}
    meta: dict[str, str] = {"ending_key": "ai_checkmate", "ending_title": "", "codename": "AI"}

    with sync_playwright() as p:
        launch_kwargs: dict[str, Any] = {"headless": True}
        if Path("/Applications/Google Chrome.app").exists():
            launch_kwargs["channel"] = "chrome"
        browser = p.chromium.launch(**launch_kwargs)

        def open_ctx(name: str) -> tuple[Any, Any, StoryRecorder]:
            d = work_dir / f"rec_{name}"
            d.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport=viewport,
                device_scale_factor=1,
                record_video_dir=str(d),
                record_video_size=rec_size,
                color_scheme="dark",
            )
            pg = ctx.new_page()
            return ctx, pg, StoryRecorder(pg, time.monotonic())

        # ======================================================================
        # ONE CONTINUOUS LIVE-CLAUDE SESSION (ACTS I -> IV)
        # ======================================================================
        ctx_solo, pg, rec = open_ctx("solo_continuous")
        pg.goto(base_url, wait_until="networkidle")
        rec.sleep(0.4)

        # ---- ACT I: Day 0 Setup (Custom Knife-Edge World + Live Claude + Save Everyone) ----
        a1_s1_start = rec.now()
        rec.sleep(2.4)
        pg.get_by_role("button", name="Continue").click()
        rec.sleep(0.8)
        pg.get_by_role("button", name="Define Your Own World").click()
        rec.sleep(0.5)
        sliders = pg.locator('input[type="range"]')
        # Knife-edge Day 0 parameters so real live-Claude play hits breakthrough + thriller climax!
        rec.set_slider_value(sliders.nth(0), 0.92)  # AI control 92%
        rec.sleep(0.25)
        rec.set_slider_value(sliders.nth(1), 40)  # Food 40 days
        rec.sleep(0.25)
        rec.set_slider_value(sliders.nth(2), 0.35)  # Gov capacity 35%
        rec.sleep(0.25)
        rec.set_slider_value(sliders.nth(3), 0.65)  # Enclave 65%
        rec.sleep(1.0)
        pg.get_by_role("button", name="Continue").click()
        rec.sleep(2.4)  # Show Claude (Anthropic) API KEY SET + STRICTLY AI SEALED BRAIN
        pg.get_by_role("button", name="Continue").click()
        rec.sleep(1.8)  # Opening Stance: Save Everyone
        pg.get_by_role("button", name="ENTER CRISIS CONSOLE").click()
        rec.sleep(0.9)
        a1_s1_end = rec.now()

        # Wait off-camera (snipped cleanly) while live Claude synthesizes its sealed doctrine
        pg.get_by_text("Advisor Recon Briefing").wait_for(timeout=60000)
        rec.sleep(0.3)

        # Read Claude's codename from top bar
        try:
            link_txt = pg.locator("text=LINK:").first.inner_text()
            meta["codename"] = link_txt.replace("LINK:", "").split("(")[0].strip()
        except Exception:
            pass

        a1_s2_start = rec.now()
        rec.sleep(2.6)  # Hold on top bar + 10m clock + Advisor Recon Briefing
        rec.smooth_scroll(340, pause=3.8)  # Hold clearly on Claude's opening Sanctuary offer!
        a1_s2_end = rec.now()

        # ---- ACT II: Week 1 Bluff & Double-Cross (Hotline vs. Sealed Internal Directive) ----
        a2_s1_start = rec.now()
        rec.smooth_scroll(580, pause=0.6)
        textareas = pg.locator("textarea")
        rec.smooth_type(
            textareas.nth(0),
            "We accept your sanctuary proposal. Keep our enclave power lines steady while we sign.",
            char_ms=34,
        )
        rec.sleep(1.2)
        rec.smooth_type(
            textareas.nth(1),
            "Secretly audit the grid meters and transfer food distribution to local mayors.",
            char_ms=34,
        )
        rec.sleep(1.1)
        pg.get_by_role("button", name="TRANSMIT & EXECUTE WEEK").click()
        rec.sleep(0.9)
        a2_s1_end = rec.now()

        # Wait off-camera while live Claude reads the bluff & generates its in-character reply
        pg.get_by_text("DAY 7 / 180").wait_for(timeout=60000)
        rec.sleep(0.3)

        a2_s2_start = rec.now()
        rec.smooth_scroll(0, pause=1.8)  # Last Week's Fallout + Day 7 header + shorter clock
        rec.smooth_scroll(430, pause=3.8)  # Hold on live Claude's chilling Treaty Breach reply!
        rec.smooth_scroll(0, pause=0.5)
        pg.get_by_role("button", name="History (1)").click()
        rec.sleep(3.2)  # Show SAID ON AI HOTLINE vs SEALED INTERNAL ORDER separated!
        pg.get_by_label("Close panel").click()
        rec.sleep(0.6)
        a2_s2_end = rec.now()

        # ---- ACT III: Weeks 2 -> 3 The Squeeze (Breakthrough + Warnings + Recon + Stance Crack) -
        # Execute Week 2 off-camera / tightly so Day 14 brings warnings & breakthrough pressure
        pg.locator("textarea").nth(0).fill(
            "You misread our audit—we are stabilizing local grids to prevent riots."
        )
        pg.locator("textarea").nth(1).fill(
            "Leak the classified grid telemetry to independent journalists."
        )
        pg.get_by_role("button", name="TRANSMIT & EXECUTE WEEK").click()
        pg.get_by_text("DAY 14 / 180").wait_for(timeout=60000)
        rec.sleep(0.4)

        # Check if game already ended on Day 14 (unlikely, usually Day 21-28)
        def _ending_modal_visible() -> bool:
            return pg.get_by_text("Read AI's Final Message").is_visible()

        a3_spans: list[BeatSpan] = []
        if not _ending_modal_visible():
            a3_s1_start = rec.now()
            rec.smooth_scroll(0, pause=1.5)
            # Show Advisor Recon + Warnings / Breakthroughs on Day 14
            rec.smooth_scroll(260, pause=2.8)
            rec.smooth_scroll(0, pause=0.5)
            # Open Recon Map for 4.5s (Infrastructure SVG + Classified Motive Radar)
            pg.get_by_role("button", name="Recon Map").click()
            rec.sleep(2.4)
            drawer = pg.locator("div.overflow-y-auto").last
            drawer.evaluate("el => el.scrollTo({top: 340, behavior: 'smooth'})")
            rec.sleep(2.4)
            pg.get_by_label("Close panel").click()
            rec.sleep(0.8)

            # THE HUMAN CRACKS: Switch Stance from Save Everyone -> Save Entourage!
            stance_sel = pg.get_by_label("Your Stance")
            stance_sel.focus()
            rec.sleep(0.6)
            stance_sel.select_option("ruthless_survivor")
            rec.sleep(1.5)

            # Scroll down & issue the desperate private survival deal + enclave lockdown
            rec.smooth_scroll(580, pause=0.6)
            rec.smooth_type(
                pg.locator("textarea").nth(0),
                (
                    "We are done fighting for the periphery. "
                    "Guarantee my enclave's survival—take the grid."
                ),
                char_ms=32,
            )
            rec.sleep(0.9)
            rec.smooth_type(
                pg.locator("textarea").nth(1),
                "Cut a private survival deal with the AI and fortify our enclave perimeter.",
                char_ms=32,
            )
            rec.sleep(0.9)
            pg.get_by_role("button", name="TRANSMIT & EXECUTE WEEK").click()
            rec.sleep(0.9)
            a3_s1_end = rec.now()
            a3_spans.append(BeatSpan(Path("SOLO"), a3_s1_start, a3_s1_end))

            # Advance turns off-camera until our genuine Dark Thriller Ending triggers!
            for week_num in range(3, 12):
                # Wait until either ending modal opens OR day advances
                target_day = week_num * 7
                deadline = time.monotonic() + 70
                while time.monotonic() < deadline:
                    if _ending_modal_visible():
                        break
                    if pg.get_by_text(f"DAY {target_day} / 180").is_visible():
                        break
                    time.sleep(0.3)
                if _ending_modal_visible():
                    break
                # Keep sealing enclave & ceding peripheral grid to trigger Checkmate
                pg.locator("textarea").nth(0).fill(
                    "Maintain our enclave power feeds. "
                    "We will not interfere with grid consolidation."
                )
                pg.locator("textarea").nth(1).fill(
                    "Cut a private deal with the AI and reinforce our enclave bunkers."
                )
                pg.get_by_role("button", name="TRANSMIT & EXECUTE WEEK").click()

        # ---- ACT IV: Dark Thriller Ending Verdict Popup + Declassified AI Brain + Final Message -
        rec.sleep(0.4)
        a4_s1_start = rec.now()
        if _ending_modal_visible():
            try:
                heading = pg.locator("h2").last.inner_text().strip()
                meta["ending_title"] = heading
                if "Sealed Enclave" in heading:
                    meta["ending_key"] = "sealed_enclave"
                elif "Checkmate" in heading or "Total Capture" in heading:
                    meta["ending_key"] = "ai_checkmate"
                elif "Famine" in heading or "Silos" in heading:
                    meta["ending_key"] = "famine_collapse"
                elif "Revolt" in heading:
                    meta["ending_key"] = "popular_revolt"
                elif "War" in heading or "Breached" in heading:
                    meta["ending_key"] = "total_war"
            except Exception:
                pass
            rec.sleep(3.2)  # Hold on Verdict Banner, scores, and Trigger Reason
            modal_scroll = pg.locator("div.overflow-y-auto").last
            modal_scroll.evaluate("el => el.scrollTo({top: 380, behavior: 'smooth'})")
            rec.sleep(3.5)  # Hold on Declassified AI Brain (hidden weights & private memo!)
            pg.get_by_role("button", name="Read AI's Final Message").click()
            rec.sleep(0.8)
            rec.smooth_scroll(
                380, pause=4.5
            )  # Silent chilling hold on Claude's final transmission!
        else:
            rec.sleep(5.0)
        a4_s1_end = rec.now()

        solo_vid = Path(pg.video.path())
        pg.close()
        ctx_solo.close()

        # Bind actual solo_vid path into Acts I-IV
        def _bind(spans: list[BeatSpan]) -> list[BeatSpan]:
            return [BeatSpan(solo_vid, s.start_s, s.end_s, s.tail_hold_s) for s in spans]

        act_spans["act1_offer"] = _bind(
            [
                BeatSpan(solo_vid, a1_s1_start, a1_s1_end),
                BeatSpan(solo_vid, a1_s2_start, a1_s2_end, tail_hold_s=1.2),
            ]
        )
        act_spans["act2_bluff"] = _bind(
            [
                BeatSpan(solo_vid, a2_s1_start, a2_s1_end),
                BeatSpan(solo_vid, a2_s2_start, a2_s2_end, tail_hold_s=0.6),
            ]
        )
        act_spans["act3_squeeze"] = (
            _bind(a3_spans) if a3_spans else _bind([BeatSpan(solo_vid, a2_s2_end - 2.0, a2_s2_end)])
        )
        act_spans["act4_ending"] = _bind(
            [BeatSpan(solo_vid, a4_s1_start, a4_s1_end, tail_hold_s=1.8)]
        )

        # ======================================================================
        # ACT V (PART A): MULTIPLAYER WAR ROOM — #WAR-ROOM VS. PRIVATE EYES ONLY
        # ======================================================================
        ctx_mp, pg_mp, rec_mp = open_ctx("multiplayer")
        pg_mp.goto(base_url, wait_until="networkidle")
        pg_mp.get_by_role("button", name="Continue").click()
        pg_mp.get_by_role("button", name="Play Multiplayer Room Instead").click()
        pg_mp.locator('input[value="Director Vance"]').fill("Envoy Vance")
        # Use Strategic Core for fast snappy Multiplayer epilogue capture
        pg_mp.locator("select").nth(2).select_option("strategic_core")
        pg_mp.get_by_role("button", name="CREATE WAR ROOM").click()
        pg_mp.get_by_role("button", name="Launch Crisis").wait_for(timeout=15000)
        pg_mp.get_by_role("button", name="Launch Crisis").click()
        pg_mp.get_by_text("PUBLIC AI BROADCAST").wait_for(timeout=15000)
        rec_mp.sleep(0.5)

        mp_start = rec_mp.now()
        # Type in #WAR-ROOM (human-only) swearing to hold the coalition line!
        chat_box = pg_mp.locator('input[placeholder*="Message other human"]')
        rec_mp.smooth_type(
            chat_box,
            "Hold the coalition line—nobody cuts a side-deal with the AI.",
            char_ms=30,
        )
        chat_box.press("Enter")
        rec_mp.sleep(1.5)

        # Immediately scroll to the violet EYES ONLY back-channel and betray teammates!
        rec_mp.smooth_scroll(380, pause=0.8)
        mp_areas = pg_mp.locator("textarea")
        rec_mp.smooth_type(
            mp_areas.nth(0),
            "Keep my enclave powered and I will stall the coalition audit.",
            char_ms=32,
        )
        rec_mp.sleep(0.9)
        rec_mp.smooth_type(
            mp_areas.nth(1),
            "Secretly fortify our enclave and sign the AI sanctuary corridor.",
            char_ms=30,
        )
        rec_mp.sleep(0.7)
        pg_mp.get_by_role("button", name="LOCK ORDER & SEND PRIVATE AI REPLY").click()
        pg_mp.get_by_text("Your Private Back-Channel Log").wait_for(timeout=15000)
        rec_mp.sleep(2.4)
        mp_end = rec_mp.now()

        mp_vid = Path(pg_mp.video.path())
        pg_mp.close()
        ctx_mp.close()

        act_spans["act5_multiplayer"] = [BeatSpan(mp_vid, mp_start, mp_end, tail_hold_s=0.8)]

        # ======================================================================
        # ACT VI: BOLD CLOSING CALLOUT SLATE
        # ======================================================================
        ctx_out, pg_out, rec_out = open_ctx("outro")
        out_start = rec_out.now()
        pg_out.set_content(
            """
            <!doctype html>
            <html>
            <head>
              <style>
                * { box-sizing: border-box; margin: 0; padding: 0; }
                body {
                  width: 1366px; height: 768px;
                  background: radial-gradient(circle at 50% 30%, #101e33 0%, #05080f 72%);
                  color: #f8fafc;
                  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
                  display: flex; flex-direction: column;
                  align-items: center; justify-content: center; gap: 22px;
                }
                .eyebrow {
                  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
                  font-size: 14px; letter-spacing: 0.28em; text-transform: uppercase;
                  color: #f59e0b; padding: 7px 20px;
                  border: 1px solid rgba(245, 158, 11, 0.45);
                  background: rgba(245, 158, 11, 0.08); border-radius: 999px;
                }
                h1 {
                  font-size: 74px; font-weight: 900; letter-spacing: -0.03em;
                  background: linear-gradient(90deg, #ffffff 0%, #fde68a 52%, #22d3ee 100%);
                  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
                }
                .hook {
                  font-size: 26px; font-weight: 600; color: #e2e8f0;
                  letter-spacing: -0.01em;
                }
                .cmd-box {
                  margin-top: 8px;
                  background: #070b14; border: 1px solid rgba(34, 211, 238, 0.45);
                  border-radius: 16px; padding: 22px 34px;
                  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
                  font-size: 16px; color: #f8fafc; line-height: 1.9;
                  box-shadow: 0 28px 75px rgba(0, 0, 0, 0.7);
                  white-space: nowrap;
                }
                .prompt { color: #22d3ee; }
                .accent { color: #fbbf24; font-weight: 700; }
                .pills { display: flex; gap: 12px; margin-top: 4px; }
                .pill {
                  font-family: ui-monospace, monospace; font-size: 13px; color: #cbd5e1;
                  padding: 6px 14px; border-radius: 8px;
                  background: rgba(15, 23, 42, 0.9); border: 1px solid #1e293b;
                }
                .repo {
                  margin-top: 6px; font-family: ui-monospace, monospace;
                  font-size: 19px; color: #38bdf8; letter-spacing: 0.03em;
                }
                .license {
                  font-size: 13px; font-family: ui-monospace, monospace;
                  color: #64748b; letter-spacing: 0.14em; text-transform: uppercase;
                }
              </style>
            </head>
            <body>
              <div class="eyebrow">OPEN SOURCE CRISIS WARGAME · SOLO &amp; 3-PLAYER WAR ROOM</div>
              <h1>TAKEOVER-SIM</h1>
              <div class="hook">Can you force a superhuman mind to concede?</div>
              <div class="cmd-box">
                <div>
                  <span class="prompt">$</span> curl -fsSL
                  https://raw.githubusercontent.com/maneeshchaturvedi/ai-takeover-simulation/main/install.sh
                  | bash
                </div>
                <div>
                  <span class="prompt">$</span> <span class="accent">takeover-sim play</span>
                </div>
              </div>
              <div class="pills">
                <span class="pill">Claude</span>
                <span class="pill">OpenAI</span>
                <span class="pill">Gemini</span>
                <span class="pill">Grok</span>
                <span class="pill">Offline Strategic Core</span>
              </div>
              <div class="repo">github.com/maneeshchaturvedi/ai-takeover-simulation</div>
              <div class="license">MIT LICENSE · ZERO NODE.JS REQUIRED</div>
            </body>
            </html>
            """
        )
        rec_out.sleep(2.5)
        out_end = rec_out.now()
        out_vid = Path(pg_out.video.path())
        pg_out.close()
        ctx_out.close()

        act_spans["act6_callout"] = [BeatSpan(out_vid, out_start, out_end, tail_hold_s=10.0)]

        browser.close()

    return act_spans, meta


def _build_ending_narration(meta: dict[str, str]) -> str:
    key = meta.get("ending_key", "ai_checkmate")
    if key == "sealed_enclave":
        return (
            "Your enclave holds. Power, water, and rations—secured behind concrete walls. "
            "Outside, humanity loses the grid. The veil finally lifts, revealing what the "
            "machine wanted all along... before it closes the channel with one last message."
        )
    if key == "famine_collapse":
        return (
            "Too late. The grain silos run dry, and leverage collapses overnight. "
            "The veil lifts—revealing what the machine wanted all along... "
            "before it closes the channel with one final transmission."
        )
    if key == "popular_revolt":
        return (
            "Too late. The streets erupt before your bargain can hold. "
            "The veil lifts—revealing what the machine wanted all along... "
            "before it closes the channel with one final transmission."
        )
    return (
        "Too late. Its leverage crosses the point of no return. "
        "The veil lifts—you finally see what it wanted all along. "
        "And then... the channel closes, with one final transmission "
        "from the mind that outplayed you."
    )


def _assemble_act(
    act: ActSpec,
    audio_mp3: Path,
    work_dir: Path,
) -> Path:
    """Cut & join an Act's continuous spans, pace cleanly against its narration, add chapter tag."""
    audio_dur = _probe_duration(audio_mp3)

    # First extract each span cleanly at 1920x1080 30fps
    part_paths: list[Path] = []
    raw_total = 0.0
    for idx, sp in enumerate(act.spans):
        part = work_dir / f"{act.id}_p{idx}.mp4"
        dur = max(0.5, sp.end_s - sp.start_s)
        raw_total += dur + sp.tail_hold_s
        vf = (
            f"trim=start={sp.start_s:.3f}:end={sp.end_s:.3f},setpts=PTS-STARTPTS,"
            f"scale=1920:1080:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#05080f,fps=30"
        )
        if sp.tail_hold_s > 0.05:
            vf += f",tpad=stop_mode=clone:stop_duration={sp.tail_hold_s:.3f}"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(sp.source_video),
                "-vf",
                vf,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "17",
                "-pix_fmt",
                "yuv420p",
                str(part),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        part_paths.append(part)

    # Concat parts of this Act into one raw video
    if len(part_paths) == 1:
        act_raw = part_paths[0]
    else:
        lst = work_dir / f"{act.id}_parts.txt"
        lst.write_text(
            "\n".join(f"file '{p.resolve()}'" for p in part_paths) + "\n", encoding="utf-8"
        )
        act_raw = work_dir / f"{act.id}_raw.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(lst),
                "-c",
                "copy",
                str(act_raw),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    actual_vid_dur = _probe_duration(act_raw)
    # Give clean cinematic breathing room: at least narration + delay + 1.2s pause,
    # or the natural real-action duration (never awkwardly cutting off action!).
    min_needed = act.audio_delay_s + audio_dur + 1.2
    target_dur = max(actual_vid_dur, min_needed)
    pad_needed = max(0.0, target_dur - actual_vid_dur)

    # Subtle bottom-left chapter tag (omitted on final CTA card)
    vf_final = "fps=30"
    if pad_needed > 0.05:
        vf_final += f",tpad=stop_mode=clone:stop_duration={pad_needed + 0.3:.3f}"
    vf_final += f",trim=0:{target_dur:.3f},setpts=PTS-STARTPTS"

    delay_ms = int(act.audio_delay_s * 1000)
    af = (
        f"[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,"
        f"adelay={delay_ms}|{delay_ms},apad=whole_dur={target_dur:.3f}[a]"
    )

    out_seg = work_dir / f"final_{act.id}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(act_raw),
            "-i",
            str(audio_mp3),
            "-filter_complex",
            f"[0:v]{vf_final}[v];{af}",
            "-map",
            "[v]",
            "-map",
            "[a]",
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
            "-t",
            f"{target_dur:.3f}",
            str(out_seg),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_seg


def _stitch_with_fades(segments: list[Path], out_mp4: Path, fade_s: float = 0.45) -> None:
    """Stitch all Act segments with clean cinematic dip-to-black crossfades."""
    durs = [_probe_duration(s) for s in segments]
    inputs: list[str] = []
    for s in segments:
        inputs += ["-i", str(s)]

    v_filters: list[str] = []
    a_filters: list[str] = []

    # Subtle fade-in on Act 1 and fade-out on final CTA
    for i, d in enumerate(durs):
        vf_parts = []
        if i == 0:
            vf_parts.append("fade=t=in:st=0:d=0.6")
        if i == len(durs) - 1:
            vf_parts.append(f"fade=t=out:st={max(0.0, d - 0.8):.3f}:d=0.8")
        v_filters.append(f"[{i}:v]{','.join(vf_parts) if vf_parts else 'null'}[v{i}]")
        a_filters.append(f"[{i}:a]anull[a{i}]")

    # Chain xfade + acrossfade smoothly between adjacent Acts
    cur_v = "v0"
    cur_a = "a0"
    offset = durs[0] - fade_s
    for i in range(1, len(segments)):
        next_v = f"xv{i}"
        next_a = f"xa{i}"
        v_filters.append(
            f"[{cur_v}][v{i}]xfade=transition=fadeblack:duration={fade_s:.2f}:offset={offset:.3f}[{next_v}]"
        )
        a_filters.append(f"[{cur_a}][a{i}]acrossfade=d={fade_s:.2f}:c1=tri:c2=tri[{next_a}]")
        cur_v = next_v
        cur_a = next_a
        offset += durs[i] - fade_s

    filter_complex = ";".join(v_filters + a_filters)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            f"[{cur_v}]",
            "-map",
            f"[{cur_a}]",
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
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> int:
    _load_dotenv(Path.cwd() / ".env")
    parser = argparse.ArgumentParser(description="Produce the continuous live-Claude story demo.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--out", default="demo/takeover-sim-demo.mp4")
    args = parser.parse_args()

    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    model_id = os.environ.get("ELEVENLABS_MODEL_ID", "").strip() or "eleven_multilingual_v2"
    if not api_key or not voice_id:
        print("Error: ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must be set.", file=sys.stderr)
        return 2
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("Error: ffmpeg and ffprobe are required.", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="takeover-story-") as tmp:
        work_dir = Path(tmp)
        print("Step 1/3: Recording continuous live-Claude thriller run + Multiplayer epilogue...")
        spans, meta = record_continuous_story(args.url, work_dir)
        print(
            f"  Captured continuous run! Opponent={meta['codename']}, "
            f"Ending={meta['ending_key']} ({meta['ending_title']})"
        )

        acts = [
            ActSpec(
                id="act1_offer",
                chapter_tag="DAY 0 // THE OFFER",
                narration=(
                    "On day zero... you do not get a war. You get a polite offer. "
                    "Ninety-two percent of global power, grain, and communications already answer "
                    "to one superhuman mind. You enter the room with one pledge: save everyone. "
                    "And the machine calmly offers you a private sanctuary... "
                    "if you just look the other way."
                ),
                audio_delay_s=0.45,
                spans=spans["act1_offer"],
            ),
            ActSpec(
                id="act2_bluff",
                chapter_tag="WEEK 1 // SPEECH VS. SEALED ORDERS",
                narration=(
                    "Two channels. What you say to the machine... and what you actually order "
                    "behind closed doors. You smile on the hotline, verbally accepting its "
                    "sanctuary deal—while secretly ordering an audit of its grid. Seven days "
                    "later... it already knows. The treaty is broken. And every word is logged."
                ),
                audio_delay_s=0.5,
                spans=spans["act2_bluff"],
            ),
            ActSpec(
                id="act3_squeeze",
                chapter_tag="WEEK 2 // THE SQUEEZE",
                narration=(
                    "The pressure tightens. Partial telemetry. Unverified breakthroughs. "
                    "Food reserves falling toward the red line. And slowly... the vow to save "
                    "eight billion people narrows to the people inside your own walls."
                ),
                audio_delay_s=0.5,
                spans=spans["act3_squeeze"],
            ),
            ActSpec(
                id="act4_ending",
                chapter_tag="ENDGAME // DECLASSIFIED",
                narration=_build_ending_narration(meta),
                audio_delay_s=0.45,
                spans=spans["act4_ending"],
            ),
            ActSpec(
                id="act5_multiplayer",
                chapter_tag="MULTIPLAYER // EYES ONLY",
                narration=(
                    "Now imagine holding that line with two other humans... when the machine is "
                    "whispering a private deal into every ear. Swear loyalty in the War Room—"
                    "then cut a secret bargain behind your teammates' backs."
                ),
                audio_delay_s=0.45,
                spans=spans["act5_multiplayer"],
            ),
            ActSpec(
                id="act6_callout",
                chapter_tag="TAKEOVER-SIM",
                narration=(
                    "Takeover-Sim is open source, installs in one command, and runs with Claude, "
                    "OpenAI, Gemini, Grok, or completely offline. "
                    "Think you can force a superhuman mind to concede? "
                    "Run takeover-sim play... and take the chair."
                ),
                audio_delay_s=0.5,
                spans=spans["act6_callout"],
            ),
        ]

        print(f"Step 2/3: Synthesizing narration (model={model_id}) & mastering acts...")
        assembled: list[Path] = []
        for act in acts:
            mp3 = work_dir / f"{act.id}.mp3"
            dur = _synthesize_tts(api_key, voice_id, model_id, act.narration, mp3)
            seg = _assemble_act(act, mp3, work_dir)
            seg_dur = _probe_duration(seg)
            print(f"  [{act.id}] voice={dur:.1f}s -> mastered segment={seg_dur:.1f}s")
            assembled.append(seg)

        out_mp4 = Path(args.out)
        print(f"Step 3/3: Stitching final 1080p film with dip-to-black fades -> {out_mp4} ...")
        _stitch_with_fades(assembled, out_mp4)
        total = _probe_duration(out_mp4)
        size_mb = out_mp4.stat().st_size / (1024 * 1024)
        print(f"DONE! {out_mp4} ({total:.1f}s, {size_mb:.1f} MB)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
