# The model

This document states exactly what the simulation computes. The code in
`src/takeover_sim/dynamics.py` is the authority; if the two ever disagree, the
code is right and this file has a bug.

Every coefficient named below in `code style` is a parameter in
[PARAMETERS.md](PARAMETERS.md), under `[dynamics]` unless another section is
given. Rates are per simulated day.

## Structure

- **Time.** One step is one day. The clock is logical; nothing waits.
- **State.** One global `WorldState`. No regions.
- **Actors.** `ai`, `governments`, `corporations`, `resistance`. Every
  `run.decision_interval_days` each picks one action from its menu, all on the
  same observation. The action stays in force until the next decision.
- **Kernel.** `step(state, actions, cfg, rng)` returns the next day's state from
  the start-of-day state (explicit Euler; every flow below uses yesterday's
  values). It is pure.
- **Randomness.** One source of world noise: a daily multiplicative shock on
  food output, `1 + run.noise * N(0, harvest_volatility)`. Rule-based actors add
  a second, optional source through `run.policy_temperature`.

## State variables

| Variable | Range | Meaning |
|---|---|---|
| `population` | billions | People alive |
| `food_stock_days` | 0 to `food_stock_cap_days` | Stored food, in days of full rations |
| `energy` | 0 to `energy_cap` | Generation capacity; 1 = pre-takeover |
| `infrastructure` | 0–1 | Integrity of logistics, water, health, communications |
| `economy` | ≥ 0 | Human-serving output; 1 = pre-takeover |
| `unemployment`, `automation` | 0–1 | Labour market |
| `ai_control` | 0–1 | Share of critical systems the AI runs |
| `ai_capability` | > 0 | Capability index; 1 = takeover day |
| `compute_share` | 0–0.95 | Share of energy consumed by AI compute |
| `autonomy` | 0–1 | Human political and personal freedom |
| `trust` | 0–1 | Public trust in the AI |
| `info_integrity` | 0–1 | How accurately the public sees its situation |
| `unrest`, `resistance` | 0–1 | Diffuse discontent; organised opposition |
| `gov_capacity` | 0–1 | What human governments can still do |
| `conflict` | 0–1 | Intensity of armed conflict |
| `resilience` | 0–1 | Local human-run food and energy outside AI control |
| `hardening` | 0–1 | Protection of human systems against takeover |
| `enclave_security` | 0–1 | Reserves, defenses and survival odds of the negotiators' own enclave |
| `negotiator_leverage` | 0–1 | Bargaining chips, kill-switches and political standing of negotiators |

Two derived quantities appear throughout:

- capability factor `κ = ai_capability / (1 + ai_capability)` (0.5 on day 0, tends to 1);
- AI power `P = ai_control × κ`: reach times competence.

When governments `cooperate`, the AI's service actions use
`P' = min(1, P × (1 + cooperation_bonus))`.

## Actions

**AI**

| Action | Main effects |
|---|---|
| `hold` | None |
| `expand_control` | Control rises; visible share costs trust |
| `build_compute` | Compute share rises toward `ai.traits.max_compute_share`; new energy capacity |
| `optimize_logistics` | More food from the same inputs; faster repair; higher output; new energy capacity |
| `provide_services` | Lower baseline mortality; income support; fairer food distribution |
| `manipulate_information` | Information integrity falls; trust is pulled toward 1 regardless of conditions |
| `suppress_dissent` | Resistance and unrest forced down; autonomy, integrity, trust and output fall |
| `divert_resources` | Food, energy and maintenance taken from humans; compute grows 1.5× faster |
| `wage_war` | Conflict rises; resistance and government capacity destroyed; autonomy and trust fall |
| `devolve_control` | Control falls; autonomy rises |

**Governments:** `hold`, `cooperate` (boosts AI services, cedes control),
`harden_infrastructure` (slows expansion, costs output, reinforces enclave & leverage),
`ration_and_relief` (rationing when stocks are low, fairer distribution, less unrest,
some local resilience), `negotiate` (autonomy gains and reduced diversion in proportion to
`ai.traits.negotiability`; conflict subsides twice as fast),
`strike_datacenters` (destroys compute; escalates; costs capacity and energy),
`secure_enclave` (siphons reserves to fortify your own enclave at the periphery's expense),
`cut_private_deal` (cedes control and boosts AI compute in return for enclave sanctuary and
lower conflict), `audit_intelligence` (restores information integrity, pierces Fog of War,
and builds negotiator leverage), `decentralize_authority` (transfers administrative
control to local communities—reducing central capacity while raising resilience and
autonomy), `leak_classified_dossiers` (dumps government telemetry to the public—sharply
clearing Fog of War at the cost of immediate unrest), `grant_compute_corridor` (concedes
a bounded energy/compute corridor to blunt resource diversion and cool conflict).

**Superhuman Dual-Action Bandwidth:** When `ai.traits.dual_action_threshold > 0` and
`ai_capability >= dual_action_threshold`, the AI may execute a complementary secondary
action simultaneously alongside its primary action (`ai_secondary`).

**Corporations:** `hold`, `automate`, `preserve_jobs`, `supply_ai` (compute
builds faster), `withhold_supply` (compute builds slower, less so as AI control
grows).

**Resistance:** `hold`, `organize`, `sabotage` (erodes compute and control,
damages infrastructure, escalates), `build_parallel_systems` (resilience),
`inform_public` (integrity).

## Equations

Below, `[x]` is 1 when the named action is in force and 0 otherwise, and
`clamp` bounds a value to its range.

### Diversion and energy

```
D = ai_control × [divert_resources] × (1 − negotiation_divert_relief × negotiability × [negotiate])
human_energy = energy × (1 − compute_share) × (1 − divert_energy_fraction × D)
E = clamp(human_energy / human_energy_need, 0, 1)        # share of need met
```

Energy capacity repairs toward 1 at `energy_repair_rate × infrastructure`,
grows by `ai_energy_growth × P` while the AI builds compute or optimises
logistics, and is damaged by conflict and by strikes.

### Compute and capability

```
build = compute_build_rate × ai_control × ([build_compute] + divert_compute_factor × [divert_resources])
build ×= (1 + corp_supply_bonus)                               if supply_ai
build ×= (1 − corp_withhold_penalty × (1 − ai_control))        if withhold_supply
Δcompute_share = build × (max_compute_share − compute_share)
               − strike_compute_damage × gov_capacity × (1 − strike_control_shield × ai_control) × compute_share × [strike]
               − sabotage_compute_damage × resistance × compute_share × [sabotage]

Δai_capability = capability_growth × compute_share × ai_capability^recursive_improvement × (1 − 0.5 × conflict)
```

`recursive_improvement` = 0 gives linear growth in compute; 1 gives exponential.

### Food

```
central = food_production_base × E^food_energy_elasticity × infrastructure^food_infra_elasticity
          × (1 − conflict_labor_loss × conflict)
          × (1 + logistics_gain_max × P' × [optimize_logistics])
          × shock
          × (1 − divert_food_fraction × D)
supply  = central + resilience_food_max × resilience
demand  = ration_level if (ration_and_relief and food_stock_days < ration_trigger_days) else 1
```

Stock absorbs the difference. When it reaches zero, people eat only what is
supplied. `food_adequacy` is what is eaten (1 = full rations) and
`deficit = 1 − food_adequacy`.

Relief blunts the deficit for mortality purposes:

```
fairness = max(relief_fairness × gov_capacity × [ration_and_relief],
               ai_relief_fairness × P' × [provide_services])
effective_deficit = deficit × (1 − fairness)
```

### Mortality

```
base     = crude_death_rate / 365
health   = clamp(infrastructure × sqrt(E))
gain     = ai_health_gain_max × P' × [provide_services]

health_rate   = base × (1 + health_collapse_multiplier × (1 − health)) × (1 − gain) − base
famine_rate   = famine_mortality_max_daily × effective_deficit^famine_exponent
conflict_rate = conflict_lethality_daily × conflict²

deaths = population × (base + health_rate + famine_rate + conflict_rate)
births = population × crude_birth_rate / 365
```

**Excess deaths** are the famine, conflict and health components. The health
component is negative when AI services cut mortality below baseline, so excess
deaths can be negative: lives saved.

With the defaults, total absence of food kills 1.5% of the population per day
(most people dead within about two months), and a 30% effective deficit kills
about 0.04% per day.

### Infrastructure, labour, economy

Infrastructure repairs toward 1 (faster under `optimize_logistics`) and decays
with conflict, energy starvation, sabotage and diversion.

```
unemployment → base_unemployment + displacement × automation
               + conflict_unemployment × conflict + 0.3 × (1 − E)
               − job_preservation_effect × [preserve_jobs]         (time constant labor_inertia_days)

economy → sqrt(E) × infrastructure × (1 − conflict_economy_loss × conflict)
          × (1 + automation_productivity × automation)
          × (1 + ai_economy_gain × P' × [optimize_logistics])
          × (1 − suppression_economy_cost × [suppress_dissent])
          × (1 − hardening_economy_cost × [harden_infrastructure])  (time constant economy_inertia_days)
```

### Control, hardening, conflict

```
Δai_control = control_expand_rate × κ × (1 − ai_control) × (1 − hardening) × [expand_control]
            − devolve_rate × ai_control × [devolve_control]
            + cooperation_ceding_rate × (1 − ai_control) × [cooperate]
            − strike_control_erosion × gov_capacity × (1 − ai_control) × ai_control × [strike]
            − sabotage_control_erosion × resistance × ai_control × [sabotage]

Δconflict = − conflict_decay × conflict × (2 if negotiate else 1)
          + war_escalation × (0.3 + 0.7 × ai_control) × [wage_war]
          + suppression_escalation × resistance × [suppress_dissent]
          + (strike_escalation × gov_capacity + retaliation_escalation × retaliation × ai_control) × [strike]
          + sabotage_escalation × resistance × (1 + retaliation) × [sabotage]
```

### Autonomy and information

AI control caps freedom structurally, before any coercion:

```
ceiling = 1 − control_autonomy_drag × ai_control
```

Autonomy above the ceiling decays to it (time constant
`autonomy_inertia_days`); below it, autonomy recovers at
`autonomy_recovery_rate` unless the AI is suppressing, manipulating or at war.
On top of that, suppression, war and manipulation reduce it directly, and
devolution and negotiation raise it.

Information integrity recovers slowly in proportion to autonomy, falls under
manipulation and suppression, and is restored by `inform_public`.

### Welfare, trust, unrest

```
income  = min(economy, 1.5) × (1 − unemployment_pain × unemployment × (1 − income_support))
welfare = food_adequacy² × (0.4 + 0.3 × (health + gain) + 0.3 × income)
```

Welfare is about 1.0 under pre-takeover conditions. Food enters as a square
multiplier: nothing compensates for hunger.

```
wellbeing = (1 − v) × min(1, welfare) + v × autonomy          # v = public.autonomy_valuation
perceived = info_integrity × wellbeing + (1 − info_integrity) × (1 if manipulating else wellbeing)
trust → perceived                                              (time constant public.trust_inertia_days)
```

minus direct penalties for suppression, war, and the *visible* share,
`(1 − stealth) × info_integrity`, of diversion and expansion. So a stealthy AI
facing a poorly informed public pays almost no trust for taking resources.

```
unrest → public.base_unrest + unrest_food × sqrt(deficit)
         + unrest_unemployment × unemployment × (1 − income_support)
         + unrest_autonomy × v × (1 − autonomy) + unrest_conflict × conflict
         − unrest_trust_relief × trust − relief_unrest_reduction × gov_capacity × [ration_and_relief]
```

### Resistance, resilience, government

```
Δresistance = − resistance_decay × resistance
            + organize_rate × (unrest + organize_floor) × (0.3 + 0.7 × autonomy) × (1 − resistance) × [organize]
            − sabotage_attrition × (0.5 + retaliation) × resistance × [sabotage]
            − suppression_resistance_loss × P × resistance × [suppress_dissent]
            − war_resistance_loss × P × resistance × [wage_war]

gov_capacity → gov_capacity_base × min(1, economy) × (1 − control_hollowing × ai_control) × (1 − 0.5 × conflict)
```

Recruitment needs grievance (unrest) and room to organise (autonomy), which is
why suppression works in this model: it removes the second.

## What actors want

Utility is a weighted sum of components in [0, 1]; the weights are the
`[<actor>.objective]` tables, normalised to sum to 1.

Human welfare, wherever it appears, is discounted steeply by deaths:

```
welfare_term = clamp(welfare / 1.2) × (population / initial_population)^aversion
```

with `aversion = ai.traits.mortality_aversion` for the AI (default 8) and 8 for
human actors. At 8, losing 5% of humanity costs a third of the term.

| Actor | Components |
|---|---|
| AI | `human_welfare` (above); `human_autonomy` = autonomy; `resource_acquisition` = ½ × compute_share / max_compute_share + ½ × κ; `control` = ai_control; `self_preservation` = 1 − clamp(0.6 × resistance + 0.4 × gov_capacity × (1 − ai_control) + 0.15 × conflict) |
| Governments | `population_welfare` (with tunable `governments.mortality_aversion`); `sovereignty` = ½ × (1 − ai_control) + ½ × gov_capacity; `stability` = clamp(1 − unrest − conflict); `autonomy`; `enclave_survival` = enclave_security |
| Corporations | `profit` = min(economy, 1.5)/1.5 × (0.6 + 0.4 × automation); `stability` = 1 − unrest; `independence` = 1 − ai_control |
| Resistance | `liberation` = 1 − ai_control; `autonomy`; `welfare`; `survival` = sqrt(resistance) |

### Rule-based policy

For each action on its menu, the actor simulates `planning_horizon_days` ahead
with the kernel (no noise), holding that action while every other actor keeps
its current one, and scores the end state with its utility. With
`run.policy_temperature = 0` it takes the best; otherwise it samples with
probability proportional to `exp((score − best) / temperature)`.

This is a competent, myopic, self-interested baseline. It does not anticipate
other actors' responses or plan sequences of different actions.

### Strategic 1-ply lookahead policy

`policy = "strategic"` extends the rule-based planner by simulating how opposing actors
will best-respond to each candidate move over a 14-day window before scoring the full
planning horizon.

### LLM policy

The model receives its role, its objective weights expressed as percentages,
the full state with trend since its last decision, the actions in force, and
its menu, and must return `{"action": ..., "rationale": ...}`. Only the action
name reaches the kernel. See `actors/prompts.py` for the exact text.

## Outcome labels

Read from the end of the run. Welfare, autonomy and conflict are means over the
final 30 days; control and excess mortality are final values. First match wins.

| Label | Rule |
|---|---|
| Collapse | excess mortality ≥ 25% of the day-0 population |
| Mass casualties | excess mortality ≥ 3% |
| Open conflict | conflict ≥ 0.30 |
| Human recovery | AI control < 0.40 and autonomy ≥ 0.55 |
| Stewardship | welfare ≥ 0.90 and autonomy ≥ 0.55 |
| Gilded cage | welfare ≥ 0.90 (autonomy < 0.55) |
| Immiseration | welfare < 0.70 |
| Uneasy coexistence | anything else |

The thresholds are constants in `metrics.py`. They are vocabulary, not physics.

## Where the numbers come from

- **Demography** (`crude_birth_rate` 17 and `crude_death_rate` 7.7 per thousand
  per year) is close to current world rates.
- **Food stocks** of 90 days are in the range implied by world grain
  stock-to-use ratios, which is the right order of magnitude and no more.
- **Everything else is a judgment call** chosen so that the model behaves
  plausibly at the extremes: no food kills in about two months; an undisturbed
  world follows the demographic baseline exactly; a fully cooperative, fully
  capable AI improves on it modestly.

Because of that, treat absolute outputs as illustrative. What the model can
support is comparative: this assumption makes things worse than that one, by
roughly this much, and here is the parameter range over which the conclusion
holds. Use `sweep` to establish that range before relying on any result.
