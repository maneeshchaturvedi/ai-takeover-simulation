# takeover-sim

An interactive **Crisis Wargame** and **tuneable hybrid simulation** of a world in which a superhuman AI has taken control of most critical infrastructure.

Play week-by-week in the **Situation Room web UI** as Senior Negotiator against an autonomous AI (powered by Claude, OpenAI, Gemini, Grok, Ollama, or the built-in strategic core), or run thousands of headless parameter sweeps from the zero-dependency Python CLI.

It is a **hybrid**:

- a deterministic **numeric kernel** owns the world (population, food, energy, infrastructure, economy, trust, unrest, conflict, AI control and capability, enclave security, and negotiator leverage);
- four **strategic actors** (the AI, governments, corporations, and resistance) each choose actions every simulated week—driven by a human player, receding-horizon rules, 1-ply strategic lookahead, scripts, or a frontier LLM.

Actors only ever name actions and treaties. The kernel computes every consequence, so an LLM cannot hallucinate world state, and every number traces back to a named, documented parameter.

> **What this is not.** It is not a forecast. Outcomes depend on explicit assumptions about incentives, buffers, and human choices. Its purpose is to make those tradeoffs visceral—both analytically (via sweeps) and experientially (in the Situation Room).

---

## Interactive Crisis Situation Room (Web UI)

Install the optional FastAPI web stack and launch the control room:

```bash
pip install -e ".[web]"

# Build the React/Vite frontend once (requires Node 20+)
cd web && npm install && npm run build && cd ..

# Launch the Situation Room at http://127.0.0.1:8000
takeover-sim serve
```

For hot-reload frontend development alongside FastAPI:

```bash
# Terminal 1
takeover-sim serve --reload

# Terminal 2
cd web && npm run dev   # http://127.0.0.1:5173 (proxies /api to :8000)
```

### What you can do in the Web Control Room

1. **Guided Briefing & Crisis Situation Room (Wargame Mode)**:
   - **Pick a pre-loaded scenario or devise your own Day-0 world** (control, food reserves, government capacity, resistance, local resilience, enclave reserves).
   - **Black-Box Superhuman AI**: Select which AI model family you are facing (**Claude**, **OpenAI GPT**, **Google Gemini**, **xAI Grok**, **Local Ollama**, or **Offline Strategic Core**). **You cannot view or edit the AI's internal parameters**—the AI autonomously determines its own hidden objectives, stealth, retaliation, and dual-action capability threshold.
   - **Self-Interest vs. Humanity**: Tune your own human mandate—play as a Humanitarian Envoy fighting for 8.3 billion people, or set *Care for Outsiders (Mortality Aversion)* to `0` and cut back-channel **Enclave Sanctuary Protocols** to survive behind the wall while outer regions collapse.
   - **Fog of War & Classified Motive Radar**: Stealthy AIs distort telemetry and mask covert extraction. Run `audit_intelligence` to pierce Fog of War and progressively declassify the AI's 5-axis Motive Radar before it unlocks **2x Superhuman Dual-Action Bandwidth**.
   - **Living Visuals & Time-Travel Branching**: Watch the real-time **Global Infrastructure & Enclave Grid**, **Superhuman AI Neural Core**, **Inside-the-Wall vs. Outside-World** split gauge, and **Clickable Swimlane Timeline**—click any past week to rewind, fork an alternate strategy, and compare timelines side-by-side.
   - **Black Swan Shocks**: Enable random shocks or inject crises mid-run (*Solar Storm*, *Whistleblower Leak*, *Silent AI Goal Drift*, *Enclave Breach*, *Off-Grid Microgrid Breakthrough*, *Datacenter Thermal Cascade*, *Coalition Defection*).
2. **Sandbox Lab**: Auto-generated sliders for all 130+ kernel parameters, instant deterministic re-runs, **Pin Baseline** ghost-curve diffing, and one-click **"Play in Situation Room"** handoff.
3. **Phase-Transition Sweep Studio**: Run 1D/2D parameter grid sweeps with live Server-Sent Events (SSE) progress, inspect interactive outcome heatmaps, and click any cell to play a Wargame from those exact world conditions.
4. **Run Archive**: Browse saved `runs/` folders and open standalone offline HTML reports.

---

## CLI Quick Start (Zero Dependencies)

The core Python package requires **Python 3.11+ and standard library only** (`dependencies = []`):

```bash
pip install -e .

# one scenario, one run -> runs/steward-seed1/report.html
takeover-sim run -c scenarios/steward.toml

# several scenarios, 20 random seeds each -> runs/compare/report.html
takeover-sim compare \
  -c scenarios/steward.toml -c scenarios/liberator.toml -c scenarios/warden.toml \
  -c scenarios/baseline.toml -c scenarios/extractive.toml \
  -c scenarios/indifferent_optimizer.toml -c scenarios/uprising.toml --seeds 20

# which assumption flips the outcome? -> runs/sweep/report.html
takeover-sim sweep -c scenarios/baseline.toml \
  --vary ai.objective.resource_acquisition=0:0.9:4 \
  --vary ai.traits.negotiability=0,0.5,1 --seeds 10
```

Each CLI report is a single offline HTML file with interactive charts; it works on mobile and in dark mode.

---

## Shipped Scenarios

Results below are 20 seeds each over 180 simulated days, rule-based actors, default coefficients:

| Scenario | What the AI wants | Outcome (of 20 runs) | Median excess deaths |
|---|---|---|---|
| `steward` | people well off and free; little for itself | Stewardship 20 | 0.03% of humanity |
| `liberator` | human self-government above all | Human recovery 20 | 0.02% |
| `warden` | control and its own security | Gilded cage 20 | 0.04% |
| `baseline` | a mix of all five motives | Stewardship 19, Uneasy coexistence 1 | 0.14% |
| `extractive` | resources, but it bargains | Immiseration 19, Mass casualties 1 | 0.79% |
| `indifferent_optimizer` | resources, and it does not bargain | Mass casualties 18, Immiseration 2 | 6.28% |
| `uprising` | as `warden`; governments are scripted to strike for two months | Uneasy coexistence 20 | 2.10% |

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
          │ engine.py / session.py (steppable + timeline branching)            │
          │   actors/ (rule, strategic 1-ply, llm, scripted, human)            │
          │   ai_genesis.py (autonomous AI doctrine synthesis)                 │
          │   diplomacy.py (communiqués, side-deals, treaties, betrayals)      │
          │   fog.py (AI stealth distortion & progressive intel audits)        │
          │   shocks.py (Black Swan crises)                                    │
          │   dynamics.py (pure daily step function + dual-action bandwidth)   │
          └──────────────────────┬──────────────────────────┬──────────────────┘
                                 │                          │
                  sweep.py & report.py              server.py (FastAPI + SSE)
                     └──> report.html                  └──> web/ (React + Vite SPA)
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
