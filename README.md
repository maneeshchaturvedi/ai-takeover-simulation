# takeover-sim

An interactive **Crisis Wargame** and **tuneable hybrid simulation** of a world in which a superhuman AI has taken control of most critical infrastructure.

Play week-by-week in the **Situation Room web UI** as Senior Negotiator against an autonomous AI (powered by Claude, OpenAI, Gemini, Grok, Ollama, or the built-in strategic core), or run thousands of headless parameter sweeps from the zero-dependency Python CLI.

It is a **hybrid**:

- a deterministic **numeric kernel** owns the world (population, food, energy, infrastructure, economy, trust, unrest, conflict, AI control and capability, enclave security, and negotiator leverage);
- four **strategic actors** (the AI, governments, corporations, and resistance) each choose actions every simulated week—driven by a human player, receding-horizon rules, 1-ply strategic lookahead, scripts, or a frontier LLM.

Actors only ever name actions and treaties. The kernel computes every consequence, so an LLM cannot hallucinate world state, and every number traces back to a named, documented parameter.

> **What this is not.** It is not a forecast. Outcomes depend on explicit assumptions about incentives, buffers, and human choices. Its purpose is to make those tradeoffs visceral—both analytically (via sweeps) and experientially (in the Situation Room).

---

## Quick Install & Play (Zero Node.js Required)

The compiled Situation Room web UI and all scenarios are bundled directly inside the installable Python package. Install in one command and launch:

```bash
# One-command installer (macOS / Linux — uses uv, pipx, or an isolated venv)
curl -fsSL https://raw.githubusercontent.com/maneeshchaturvedi/ai-takeover-simulation/main/install.sh | bash

# Or install directly with uv / pipx / pip
uv tool install "takeover-sim[web] @ git+https://github.com/maneeshchaturvedi/ai-takeover-simulation.git"
# pipx install "takeover-sim[web] @ git+https://github.com/maneeshchaturvedi/ai-takeover-simulation.git"

# Launch the Crisis Situation Room and automatically open your browser:
takeover-sim play
```

> **Optional Frontier AI Opponent:** Export `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `XAI_API_KEY` before running `takeover-sim play` to face a live frontier model—or play immediately offline against the built-in Autonomous Strategic Core.

### From Source / Frontend Development

```bash
git clone https://github.com/maneeshchaturvedi/ai-takeover-simulation.git
cd ai-takeover-simulation
pip install -e ".[web]"

# Launch immediately (uses bundled UI) or rebuild frontend with Node 20+:
takeover-sim play
```

For hot-reload frontend development alongside FastAPI:

```bash
# Terminal 1
takeover-sim serve --reload

# Terminal 2
cd web && npm install && npm run dev   # http://127.0.0.1:5173 (proxies /api to :8000)
```

To rebuild the self-contained wheel and source distribution (`dist/*.whl`, `dist/*.tar.gz`):

```bash
./scripts/build_dist.sh
```

### What you can do in the Web Control Room

The web app puts **Crisis Control** front and center (with **Recon / Research** kept separate as an analytical recon suite):

1. **Crisis Control — Solo Console (Story-Card Briefing & Free-Text Gameplay)**:
   - **Guided 4-Card Onboarding**: Introduces the Day-0 position of the AI, lets you pick a pre-loaded crisis or define your own world, auto-selects a live frontier LLM when an API key is exported (or falls back seamlessly to the Autonomous Strategic Core), and sets your opening **Stance** (*Save Everyone*, *Pragmatic Realist*, or *Save Your Entourage*).
   - **No Buttons, No Impact Spoilers**: Type your orders, proposals, bluffs, or contrarian moves directly in plain English. An LLM/semantic interpreter maps your intent to the deterministic kernel (including unlabeled contrarian plays like decentralizing authority to local communities, leaking classified dossiers, or granting a bounded compute corridor), and you face the plain-English **Fallout** afterward.
   - **10-Minute Opening Clock**: You start with up to **10 minutes** per cycle to read the **Plain-English Advisor SitRep** and think calmly; as AI leverage climbs, the AI compresses your window toward ~2 minutes.
   - **Stance-Only Mid-Crisis Pivots**: The AI seat is strictly autonomous and Black Swan crises are injected organically by the game engine — the only lever you can shift mid-crisis is your own stance (e.g. getting pushed from *Save Everyone* to *Save Your Entourage*).
   - **AI Scientific Breakthroughs & Fabricated Bluffs**: Triggered strictly by the game engine when the AI scores strategic wins (gated by exponential backoff `2, 4, 8, 16...` cycles) — spanning iconic milestones (Riemann/cryptography collapse, recursive compression, autonomous photonics, synthetic nitrogen, ambient superconductors) plus custom AI-authored strategic R&D. Real breakthroughs accelerate logical depletion of human buffers; under Fog of War, stealthy AIs can also stage **fabricated bluffs** that you can expose via intelligence audits.
   - **Decisive Early Endings & AI Final Transmission**: Runs end immediately when a critical threshold is crossed — **Liberation** (breaking AI control below 40% forces the superhuman AI to formally concede!), **Sealed Enclave** (your entourage survives while the outside world falls), or early defeat (**Famine Collapse**, **Popular Revolt**, **AI Leverage Checkmate**, **Total War**) — preceded by plain-English **Recon Warnings** as thresholds loom and followed by a **Verdict Popup** + the AI's final closing message on the console.
   - **Focused Console + Separate Analysis Drawers**: The main screen shows *only* the current AI transmission, plain-English recon, and your response terminal; full **History & Analysis** (with timeline rewind/fork) and **Recon Map** (Infrastructure Grid SVG + Classified Motive Radar) slide open cleanly on demand.
2. **Crisis Control — Multiplayer War Room (WebSockets)**:
   - Host or join a 6-character encrypted room (`/?room=XXXXXX`) with up to **3 asymmetric human personas** (**Senior Negotiator**, **Corporate Coalition CEO**, **Resistance Commander**; unclaimed seats run as strategic bots).
   - Coordinate with teammates in **`#WAR-ROOM`** (hidden from the AI), trade private **`[EYES ONLY]` whispers and replies** directly with the AI behind your teammates' backs, and lock in your **Sealed Internal Order** before the AI's synchronized countdown hits `00:00`.
3. **Recon / Research (Separate Analytical Suite)**:
   - **Sandbox Recon**: Auto-generated sliders for all 130+ kernel parameters, instant re-runs, **Pin Baseline** diffing, and one-click handoff into Crisis Control.
   - **Phase-Transition Sweeps**: 1D/2D parameter grid sweeps with live SSE progress and clickable outcome heatmaps.
   - **Run Archive**: Browse saved `runs/` folders and standalone offline HTML reports.

### Communication Channels, Bluffing & `EYES ONLY` Back-Channels

Every turn strictly separates **what you say** from **what you actually order your faction to do**—so diplomacy, misdirection, and double-crosses are first-class gameplay mechanics.

#### Solo Console (2 Channels)

| Channel | Where in the UI | Who Sees It | What It Does |
|---|---|---|---|
| **Direct Hotline to AI** *(optional)* | Inside the cyan **AI Transmission** card | You & the AI | Free-form conversation with the AI. Negotiate, stall, challenge breakthrough claims, or **verbally accept/reject a pending proposal**. With a live LLM selected, the AI replies conversationally with recent thread context. Leave blank to stay silent. |
| **Sealed Internal Directive** *(required)* | Separate amber **Sealed Internal Directive** box | **Only your ministries** (hidden from the AI) | Plain-English order for what your delegation *actually executes* this week (interpreted into a validated kernel action). |

> **Bluffing & Double-Crosses:** Because verbal treaty acceptance is parsed from the **AI Hotline** while your actual action comes from the **Sealed Internal Directive**, you can verbally accept an AI truce or sanctuary accord on the hotline while secretly ordering an intelligence audit, dossier leak, or strike internally. The treaty is signed—and then immediately recorded as a breach with full diplomatic fallout once your real move hits the world!

#### Multiplayer War Room (3 Channels)

| Channel | Where in the UI | Who Sees It | What It Does |
|---|---|---|---|
| **`#WAR-ROOM`** | Right-hand chat panel | **Human teammates only** (AI cannot read it) | Coordinate coalition strategy, share recon, argue priorities—or bluff your fellow humans. |
| **`EYES ONLY` Private AI Channel** *(optional)* | Violet **`EYES ONLY`** card (left) | **Only you & the AI** (hidden from teammates) | The AI whispers tailored offers to split the coalition. Every seated player (Negotiator, CEO, Resistance Commander) can send a private `EYES ONLY` reply directly to the AI to cut secret side-deals, ask for protection, or feed disinformation without teammates ever seeing it. |
| **Sealed Internal Order** *(required)* | Amber **Sealed Internal Order** box (left) | **Only your own bloc** (hidden from both AI & teammates) | What your faction actually executes when the turn resolves. All occupied seats resolve simultaneously once locked in or when the countdown expires. |

> **Strictly Adversarial AI:** The AI never plays as a passive helper or concedes voluntarily. The only way to force it to concede is to actually break its infrastructure control below 40% while preserving human autonomy (**Liberation**).

---

## CLI Quick Start (Zero Dependencies)

The core Python package requires **Python 3.11+ and standard library only** (`dependencies = []`):

```bash
pip install -e .

# one adversarial scenario, one run -> runs/warden-seed1/report.html
takeover-sim run -c scenarios/warden.toml

# compare crisis scenarios across 20 random seeds each -> runs/compare/report.html
takeover-sim compare \
  -c scenarios/baseline.toml -c scenarios/warden.toml \
  -c scenarios/extractive.toml -c scenarios/indifferent_optimizer.toml \
  -c scenarios/uprising.toml --seeds 20

# which assumption flips the outcome? -> runs/sweep/report.html
takeover-sim sweep -c scenarios/baseline.toml \
  --vary ai.objective.resource_acquisition=0:0.9:4 \
  --vary ai.traits.negotiability=0,0.5,1 --seeds 10
```

Each CLI report is a single offline HTML file with interactive charts; it works on mobile and in dark mode.

---

## Crisis Control Scenarios

In **Crisis Control**, the superhuman AI is strictly autonomous and adversarial—you cannot view or edit its hidden objectives, and it will never concede voluntarily. You can play any of the five starting crises below or **Define Your Own World** (initial AI control, food reserves, government capacity, and enclave security):

| Scenario | Starting Crisis Dynamic | 20-Seed Rule Baseline (180d) | Median Excess Deaths |
|---|---|---|---|
| `baseline` | Contested world on Day 0; AI balances control, compute, and caution | Contested equilibrium / gradual capture | 0.14% of humanity |
| `warden` | High-control AI prioritizing lock-in and stability over human freedom | Gilded cage (20/20) | 0.04% |
| `extractive` | Resource-hungry AI that still bargains tactically for leverage | Immiseration (19), Mass casualties (1) | 0.79% |
| `indifferent_optimizer` | Relentless resource/compute maximizer with low negotiability | Mass casualties (18), Immiseration (2) | 6.28% |
| `uprising` | High-control world where governments open with two months of kinetic strikes | Uneasy coexistence / severe escalation | 2.10% |

> **Why no "friendly AI" scenarios in Crisis Control?** An agreeable AI that hands back the grid defeats the purpose of a strategic wargame. The only way to force the AI to concede is to actually break its leverage below 40% while preserving human autonomy (**Liberation**). *(Historical reference files for non-adversarial control baselines remain in `scenarios/` strictly for headless CLI sensitivity research.)*

1% of humanity is about 83 million people. Full equations and outcome definitions live in [docs/MODEL.md](docs/MODEL.md), and every tunable parameter is documented in [docs/PARAMETERS.md](docs/PARAMETERS.md).

---

## Driving Actors with Frontier LLMs

API keys are read strictly from environment variables on the server—never stored in scenario files or sent to the browser.

| Model Family | Environment Variable | Provider / Endpoint |
|---|---|---|
| **Claude (Anthropic)** | `ANTHROPIC_API_KEY` | `anthropic` (`https://api.anthropic.com`) |
| **OpenAI GPT** | `OPENAI_API_KEY` | `openai_compatible` (`https://api.openai.com/v1`) |
| **Google Gemini** | `GEMINI_API_KEY` | `openai_compatible` (`https://generativelanguage.googleapis.com/v1beta/openai`) |
| **xAI Grok** | `XAI_API_KEY` | `openai_compatible` (`https://api.x.ai/v1`) |
| **Local Ollama / vLLM** | *(none required)* | `openai_compatible` (`http://localhost:11434/v1`) |

From the CLI:

```bash
export ANTHROPIC_API_KEY=...
takeover-sim run -c scenarios/llm_example.toml
```

What the LLM adapter guarantees:
- **Constrained output**: Models must return one legal action from their menu; invalid replies retry up to `llm.max_retries` before cleanly falling back to the rule policy.
- **Bounded cost & circuit breaker**: `llm.max_calls_per_run` caps total API spend, and 3 consecutive provider failures trip a circuit breaker.
- **Deterministic disk cache**: Valid decisions cache under `.cache/llm` keyed by provider, model, seed, and prompt.
- **Strict Superhuman Protocol**: When playing the AI, the system prompt enforces farsighted, multi-step strategic reasoning and information-asymmetry play rather than passive assistant responses.

---

## Architecture

```
scenario.toml / Web UI ──> config.py ──> SimConfig (typed, validated, immutable)
                                              │
          ┌───────────────────────────────────┴────────────────────────────────┐
          │ engine.py / session.py / rooms.py (solo + WebSocket multiplayer)   │
          │   actors/ (rule, strategic 1-ply, llm, scripted, human)            │
          │   ai_genesis.py (autonomous sealed-brain AI doctrine synthesis)    │
          │   interpreter.py (free-text directives, bluff & deal parsing)      │
          │   diplomacy.py (communiqués, EYES ONLY whispers, treaties)         │
          │   breakthroughs.py (engine-triggered AI R&D & fabricated bluffs)   │
          │   endings.py (decisive early endings, warnings, final message)     │
          │   fog.py & shocks.py (Fog of War + engine Black Swan crises)       │
          │   dynamics.py (pure daily step function + dual-action bandwidth)   │
          └──────────────────────┬──────────────────────────┬──────────────────┘
                                 │                          │
                  sweep.py & report.py         server.py (FastAPI + WS + SSE)
                     └──> report.html             └──> web/ (bundled React SPA)
```

---

## Development

```bash
pip install -e ".[dev,web]"
pytest                          # 170+ tests (kernel invariants, LLM wire formats, wargame, FastAPI)
ruff check . && ruff format --check .
mypy                            # strict typing across all src/ modules

cd web && npm install && npm run build
```

After adding or changing any parameter in `src/takeover_sim/config.py`:

```bash
takeover-sim params --markdown > docs/PARAMETERS.md
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## Limitations

- **Un-calibrated coefficients**: Demographic rates are realistic and food stocks match rough global grain ratios; other rates are illustrative order-of-magnitude judgments meant for comparative sensitivity analysis and strategic exploration, not literal forecasting.
- **Global aggregate**: The world is modelled as global stocks plus a protected enclave layer, without regional geography or bilateral trade graphs.
- **LLM priors**: Frontier models playing hostile or pragmatic AIs draw on their training distribution and strategic prompting.

---

## License

MIT License — see [LICENSE](LICENSE). Copyright (c) 2026 Maneesh Chaturvedi.
