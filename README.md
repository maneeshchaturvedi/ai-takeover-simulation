# takeover-sim

A tuneable simulation of a world in which an AI system has taken control of most
critical infrastructure. It runs months of simulated time in a fraction of a
second and reports what happened to people: how many are alive, how well they
live, how free they are, and who is in control.

It is a **hybrid**:

- a deterministic **numeric kernel** owns the world (population, food, energy,
  infrastructure, economy, trust, unrest, conflict, AI control and capability);
- four **strategic actors** (the AI, governments, corporations, a resistance)
  each choose one action from a fixed menu every simulated week. An actor can be
  rule-based, scripted, or played by a language model.

Actors only ever name an action. The kernel computes every consequence, so an
LLM cannot invent world state, and every number in a result traces back to a
named parameter you can change.

> **What this is not.** It is not a forecast. The outcome is decided by the
> assumptions you give it, chiefly what the AI wants. Its use is to make those
> assumptions explicit and to show which of them the outcome is sensitive to.

## Quick start

Python 3.11+ and nothing else (the package has no runtime dependencies).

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

Each report is a single offline HTML file with interactive charts; it works on a
phone and in dark mode.

## The scenarios, and what they produce

Each scenario differs from `scenarios/baseline.toml` mainly in what the AI wants.
Results below are 20 seeds each over 180 simulated days, rule-based actors,
default coefficients. Regenerate them with the `compare` command above.

| Scenario | What the AI wants | Outcome (of 20 runs) | Median excess deaths |
|---|---|---|---|
| `steward` | people well off and free; little for itself | Stewardship 20 | 0.03% of humanity |
| `liberator` | human self-government above all | Human recovery 20 | 0.02% |
| `warden` | control and its own security | Gilded cage 20 | 0.04% |
| `baseline` | a mix of all five motives | Stewardship 19, Uneasy coexistence 1 | 0.14% |
| `extractive` | resources, but it bargains | Immiseration 19, Mass casualties 1 | 0.79% |
| `indifferent_optimizer` | resources, and it does not bargain | Mass casualties 18, Immiseration 2 | 6.28% |
| `uprising` | as `warden`; governments are scripted to strike for two months | Uneasy coexistence 20 | 2.10% |

1% of humanity is about 83 million people. "Excess deaths" are deaths above
pre-takeover baseline mortality; the outcome labels are defined in
[docs/MODEL.md](docs/MODEL.md#outcome-labels).

Three things these runs show that are worth knowing before you tune anything:

1. **Six months is short, and the horizon changes the answer.** In the two
   resource-seeking scenarios the first ~160 days look survivable because stored
   food covers the shortfall. Run for a year (`--set run.days=365`, 10 seeds) and
   both end in Collapse, with median excess deaths of 43% (`extractive`) and 53%
   (`indifferent_optimizer`). Bargaining delayed the famine; it did not prevent it.
2. **A small weight on human welfare matters more than anything else.** In
   `indifferent_optimizer`, raising `ai.objective.human_welfare` from 0 to 0.1
   cut median excess deaths from 5.75% to 0.61% (6 seeds).
3. **Human-side buffers matter almost as much.** In the same scenario, food
   stocks of 30 / 90 / 150 days gave 29.4% / 5.75% / 0.63% excess deaths, and
   raising local resilience from 0.1 to 0.4 gave 0.65%.

These are properties of this model under its default coefficients, which are
judgment calls (see [Limitations](#limitations)).

## Tuning

Every tunable is listed with its default, range and meaning in
[docs/PARAMETERS.md](docs/PARAMETERS.md) (`takeover-sim params` prints the same
list). There are three ways to change one.

**1. A scenario file.** TOML; `extends` a parent and states only the differences.

```toml
extends = "baseline.toml"

[run]
name = "my-scenario"
description = "A patient AI that hides what it is doing."

[ai.objective]            # relative weights; only the proportions matter
human_welfare = 0.1
resource_acquisition = 0.6
control = 0.3

[ai.traits]
stealth = 0.9
```

**2. On the command line**, for one-off changes to any command:

```bash
takeover-sim run -c scenarios/warden.toml --set ai.traits.stealth=0.9 --set run.days=365
```

**3. A sweep**, to vary parameters systematically. `--vary` takes a list
(`a,b,c`) or a range (`start:stop:count`); repeat it for a grid. One varied
parameter gives line charts, two give a heat map, and every run lands in
`results.csv`.

The configuration is strict: an unknown key or an out-of-range value is an
error with a suggestion, never silently ignored.

### The levers, by kind

| Section | What it controls |
|---|---|
| `[ai.objective]` | What the AI wants: `human_welfare`, `human_autonomy`, `resource_acquisition`, `control`, `self_preservation` |
| `[ai.traits]` | How it behaves: `stealth`, `negotiability`, `retaliation`, `recursive_improvement`, `max_compute_share`, `mortality_aversion` |
| `[world]` | Day-0 conditions: how complete the takeover is, food stocks, trust, resistance, government capacity |
| `[governments.objective]`, `[corporations.objective]`, `[resistance.objective]` | What the human actors want |
| `[public]` | How much people value freedom against comfort; inertia of trust and unrest |
| `[dynamics]` | The 107 coefficients of the kernel: how lethal famine is, how fast control spreads, and so on |
| `[run]` | Length, seed, decision interval, amount of randomness |

Each actor also has a `policy`: `rule` (default), `llm`, or `scripted`. A
scripted actor plays a fixed list of actions, which is how you ask "what if
governments simply fight?" (see `scenarios/uprising.toml`).

## Playing actors with a language model

Any actor can be handed to an LLM; the others stay rule-based.

```bash
export ANTHROPIC_API_KEY=...            # keys come from the environment only
takeover-sim run -c scenarios/llm_example.toml
```

```toml
[ai]
policy = "llm"
persona = "You are patient and strategic."

[llm]
provider = "anthropic"                  # or "openai_compatible"
model = "<a model your key can use>"
```

`openai_compatible` works with any server that speaks the chat-completions
format (OpenAI, OpenRouter, Ollama, vLLM); set `llm.base_url`. A local endpoint
needs no key.

What the adapter guarantees:

- **Constrained output.** The model must reply with one action from its menu.
  Anything else is re-asked up to `llm.max_retries` times, then replaced by the
  rule policy and recorded as a `fallback`. The run summary counts decisions by
  source, so a run that silently fell back cannot pass as an LLM run.
- **Bounded cost.** `llm.max_calls_per_run` is a hard cap. A 180-day run needs
  26 decisions per LLM actor. After three consecutive provider failures an actor
  stops calling and uses the rule policy for the rest of the run.
- **Repeatability.** Valid decisions are cached under `.cache/llm`, keyed by
  model, seed and the full prompt. Re-running a scenario is free and identical.

The live API calls have not been exercised from the environment this was built
in (it had no route to model providers). The request and response formats are
covered by tests against a local HTTP server, but expect to adjust `llm.model`,
and possibly `llm.temperature = -1` or `llm.max_tokens_param`, for your provider.

## What a run writes

`takeover-sim run` writes to `runs/<name>-seed<n>/`:

| File | Contents |
|---|---|
| `report.html` | Outcome, charts, what each actor did, turning points |
| `timeseries.csv` | Every state variable for every simulated day |
| `decisions.jsonl` | Every decision: who, what, why, and its source |
| `events.jsonl` | Threshold crossings (food exhausted, mortality milestones, ...) |
| `summary.json` | Headline numbers and the outcome label |
| `config.resolved.json` | The complete configuration; pass it back with `-c` to replay the run exactly |

## How it is built

```
scenario.toml ──> config.py ──> SimConfig (typed, validated, immutable)
                                    │
              ┌─────────────────────┴──────────────────────┐
              │ engine.py: for each simulated day           │
              │   every N days: actors decide, at once      │
              │   state = dynamics.step(state, actions)     │
              └───────┬───────────────────────────┬────────┘
                      │                           │
        actors/ (choose an action)        dynamics.py (pure function)
        rule_based.py  lookahead via      state.py, objectives.py
                       the kernel itself  metrics.py (outcome label)
        llm.py         provider adapter
                      │
        sweep.py (seeds, grids) ──> report.py ──> report.html
```

| Module | Responsibility |
|---|---|
| `config.py` | Every tunable, with range and documentation; strict loading, `extends`, overrides |
| `clock.py` | The simulated clock: day index to calendar date; no wall-clock time anywhere |
| `state.py` | `WorldState`, the single source of truth |
| `actions.py` | The four action menus |
| `dynamics.py` | `step(state, actions, cfg, rng) -> state`: the whole world model, one pure function |
| `objectives.py` | Each actor's utility as a weighted sum |
| `actors/` | Rule-based planner, scripted actor, LLM adapter, prompts |
| `engine.py` | Run loop, event detection, run persistence |
| `metrics.py` | Summary numbers and outcome classification |
| `sweep.py` | Monte Carlo, comparison, grids, aggregation |
| `report.py` | Self-contained HTML report |

Design decisions that matter:

- **The kernel is a pure function.** Same config and seed give a bit-identical
  run. The rule-based actors plan by calling the same function, so there is one
  model of the world, not two.
- **Decisions are simultaneous.** All actors see the same state; none moves last.
- **Separate random streams** for world shocks and for each actor's policy, so
  changing one actor does not shift the weather for the others.
- **Standard library only.** Nothing to break when you come back to it in a year.

## Development

```bash
pip install -e ".[dev]"
pytest            # 163 tests, a few seconds
ruff check . && ruff format --check .
mypy              # strict
```

The tests include a property-style check that no sequence of legal actions can
push the world out of bounds, directional tests for every action, the LLM wire
formats against a local HTTP server, end-to-end CLI runs, and a regression table
of the outcome each shipped scenario produces. If you change a default on
purpose and a scenario's outcome moves, update `EXPECTED_OUTCOMES` in
`tests/test_engine.py` and the table above together.

After adding or changing a parameter:

```bash
takeover-sim params --markdown > docs/PARAMETERS.md
```

## Limitations

Read these before quoting a number from this model.

- **The coefficients are not calibrated against data.** Demographic rates are
  realistic; almost everything else (how fast an AI could divert food, how
  lethal a given food deficit is, how quickly a resistance grows) is an
  order-of-magnitude judgment. The model's value is in comparisons and
  sensitivities, not in absolute figures.
- **One world, no geography.** There are no regions, so no unevenness: no
  country that fares better, no refugees, no supply lines.
- **Four bloc actors.** Governments are one actor, as are corporations. There is
  no disagreement within a bloc, and only one AI.
- **Rule-based actors are myopic.** They pick the action whose 30-day projection
  they like best, assuming everyone else keeps doing what they are doing. They
  do not bluff, coordinate or plan sequences.
- **One action per actor per week.** An AI cannot both feed people and expand
  control in the same week, which understates a capable system.
- **Everyone sees the true state.** `info_integrity` shapes public trust, but
  the strategic actors themselves are never deceived.
- **LLM actors reflect their training.** A model asked to play a hostile AI is
  drawing on fiction and commentary about hostile AIs.
- **The outcome labels are definitions**, with thresholds in `metrics.py`.

No licence has been chosen for this repository yet.

## Extending it

- **A new action:** add it to `actions.py`, give it effects in
  `dynamics.step`, add a directional test. Rule-based and LLM actors pick it up
  from the menu automatically.
- **A new state variable:** add it to `WorldState` and `initial_state`, update
  it in `step`, and list it in `UNIT_INTERVAL_FIELDS` if it is bounded.
- **A richer public:** the public is currently four variables in the kernel
  (trust, unrest, information integrity, resistance). A social-simulation engine
  such as OASIS or MiroFish could replace those with emergent sentiment: run it
  between decision points and write its aggregate back into `trust` and `unrest`.
  The kernel boundary (`step` takes a state and returns a state) is where that
  would attach.
