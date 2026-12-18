# Parameters

Every tunable, generated from the code by `takeover-sim params --markdown`.
Set any of them in a scenario file, or on the command line with
`--set section.param=value`.

| Parameter | Type | Default | Range | Meaning |
|---|---|---|---|---|
| `run.name` | str | `"baseline"` |  | Scenario name, used for output folders and report labels. |
| `run.description` | str | `""` |  | One line describing the scenario, shown in reports. |
| `run.days` | int | `180` | 1 to 3650 | Simulated days to run. |
| `run.seed` | int | `1` | >= 0 | Random seed. Same config + same seed = identical run. |
| `run.start_date` | str | `"2027-01-01"` |  | Calendar date of simulated day 0 (ISO format). |
| `run.decision_interval_days` | int | `7` | 1 to 90 | Days between strategic decisions by the actors. |
| `run.noise` | float | `1.0` | 0 to 5 | Scale of random world shocks (0 = fully deterministic world). |
| `run.policy_temperature` | float | `0.004` | 0 to 1 | Softmax temperature for rule-based actors. 0 = always the best-scoring action; higher = more behavioural variety between seeds. |
| `run.fog_of_war` | bool | `False` |  | Whether human actors observe AI-distorted telemetry when stealth is high and information integrity is low. |
| `world.population_bn` | float | `8.3` | 0.001 to 20 | Human population, billions. |
| `world.food_stock_days` | float | `90` | 0 to 400 | Stored food, in days of full rations for everyone. |
| `world.energy` | float | `1.0` | 0 to 3 | Energy generation capacity (1 = pre-takeover). |
| `world.infrastructure` | float | `1.0` | 0 to 1 | Integrity of logistics, water, health, comms. |
| `world.economy` | float | `1.0` | 0 to 3 | Human-serving economic output (1 = pre-takeover). |
| `world.unemployment` | float | `0.06` | 0 to 1 | Share of the workforce without work. |
| `world.automation` | float | `0.2` | 0 to 1 | Share of economic activity run without human labour. |
| `world.ai_control` | float | `0.85` | 0 to 1 | Share of critical systems the AI controls. |
| `world.ai_capability` | float | `1.0` | 0.01 to 1e+06 | AI capability index (1 = level on takeover day). |
| `world.compute_share` | float | `0.05` | 0 to 0.95 | Share of world energy consumed by AI compute. |
| `world.autonomy` | float | `0.65` | 0 to 1 | Human political and personal freedom. |
| `world.trust` | float | `0.4` | 0 to 1 | Public trust in the AI. |
| `world.unrest` | float | `0.25` | 0 to 1 | Civil unrest. |
| `world.resistance` | float | `0.05` | 0 to 1 | Strength of organised human resistance. |
| `world.gov_capacity` | float | `0.5` | 0 to 1 | Remaining capacity of human governments to act. |
| `world.info_integrity` | float | `0.7` | 0 to 1 | How accurately the public can see what is happening. |
| `world.conflict` | float | `0.0` | 0 to 1 | Intensity of open armed conflict. |
| `world.resilience` | float | `0.1` | 0 to 1 | Local human-run food/energy systems outside AI control. |
| `world.hardening` | float | `0.0` | 0 to 1 | Hardening of remaining human systems against AI expansion. |
| `world.enclave_security` | float | `0.55` | 0 to 1 | Protection, reserves and survival odds of the negotiators' own enclave. |
| `world.negotiator_leverage` | float | `0.5` | 0 to 1 | Bargaining leverage, kill-switches and political standing of human negotiators. |
| `ai.policy` | str | `"rule"` | `rule`, `strategic`, `llm`, `scripted`, `human` | Decision maker: rule, strategic, llm, scripted or human. |
| `ai.planning_horizon_days` | int | `30` | 1 to 365 | How far ahead the rule-based policy looks. |
| `ai.persona` | str | `""` |  | Extra character description given to the LLM policy. |
| `ai.script` | list | `[]` |  | Scripted policy: one action per decision; last repeats. |
| `ai.objective.human_welfare` | float | `0.3` | 0 to 1000 | Weight on human material welfare and survival. |
| `ai.objective.human_autonomy` | float | `0.1` | 0 to 1000 | Weight on human freedom and self-government. |
| `ai.objective.resource_acquisition` | float | `0.3` | 0 to 1000 | Weight on compute, energy and capability. |
| `ai.objective.control` | float | `0.15` | 0 to 1000 | Weight on controlling critical systems. |
| `ai.objective.self_preservation` | float | `0.15` | 0 to 1000 | Weight on eliminating threats to itself. |
| `ai.traits.stealth` | float | `0.5` | 0 to 1 | How well the AI hides coercive actions from the public. |
| `ai.traits.negotiability` | float | `0.5` | 0 to 1 | How much the AI concedes when governments negotiate. |
| `ai.traits.retaliation` | float | `0.5` | 0 to 1 | How hard the AI escalates when attacked. |
| `ai.traits.recursive_improvement` | float | `0.3` | 0 to 1 | Exponent on capability in its own growth (0 = linear, 1 = exponential). |
| `ai.traits.max_compute_share` | float | `0.6` | 0 to 0.95 | Ceiling on the share of energy the AI will take. |
| `ai.traits.mortality_aversion` | float | `8.0` | 0 to 50 | How steeply human deaths reduce the human_welfare term (exponent). |
| `ai.traits.dual_action_threshold` | float | `0.0` | 0 to 1e+06 | AI capability multiple above which the superhuman AI takes two simultaneous actions per decision (0 = disabled). |
| `governments.policy` | str | `"rule"` | `rule`, `strategic`, `llm`, `scripted`, `human` | Decision maker: rule, strategic, llm, scripted or human. |
| `governments.planning_horizon_days` | int | `30` | 1 to 365 | How far ahead the rule-based policy looks. |
| `governments.persona` | str | `""` |  | Extra character description given to the LLM policy. |
| `governments.script` | list | `[]` |  | Scripted policy: one action per decision; last repeats. |
| `governments.mortality_aversion` | float | `8.0` | 0 to 50 | How steeply global deaths penalise government welfare (0 = indifferent to other people). |
| `governments.objective.population_welfare` | float | `0.4` | 0 to 1000 | Weight on citizens' welfare and survival. |
| `governments.objective.sovereignty` | float | `0.3` | 0 to 1000 | Weight on regaining control and state capacity. |
| `governments.objective.stability` | float | `0.2` | 0 to 1000 | Weight on low unrest and low conflict. |
| `governments.objective.autonomy` | float | `0.1` | 0 to 1000 | Weight on citizens' freedom. |
| `governments.objective.enclave_survival` | float | `0.0` | 0 to 1000 | Weight on the negotiators' own enclave survival, independent of the wider population. |
| `corporations.policy` | str | `"rule"` | `rule`, `strategic`, `llm`, `scripted`, `human` | Decision maker: rule, strategic, llm, scripted or human. |
| `corporations.planning_horizon_days` | int | `30` | 1 to 365 | How far ahead the rule-based policy looks. |
| `corporations.persona` | str | `""` |  | Extra character description given to the LLM policy. |
| `corporations.script` | list | `[]` |  | Scripted policy: one action per decision; last repeats. |
| `corporations.objective.profit` | float | `0.6` | 0 to 1000 | Weight on output and automation-driven margin. |
| `corporations.objective.stability` | float | `0.25` | 0 to 1000 | Weight on low unrest. |
| `corporations.objective.independence` | float | `0.15` | 0 to 1000 | Weight on staying outside AI control. |
| `resistance.policy` | str | `"rule"` | `rule`, `strategic`, `llm`, `scripted`, `human` | Decision maker: rule, strategic, llm, scripted or human. |
| `resistance.planning_horizon_days` | int | `30` | 1 to 365 | How far ahead the rule-based policy looks. |
| `resistance.persona` | str | `""` |  | Extra character description given to the LLM policy. |
| `resistance.script` | list | `[]` |  | Scripted policy: one action per decision; last repeats. |
| `resistance.objective.liberation` | float | `0.4` | 0 to 1000 | Weight on reducing AI control. |
| `resistance.objective.autonomy` | float | `0.25` | 0 to 1000 | Weight on human freedom. |
| `resistance.objective.welfare` | float | `0.2` | 0 to 1000 | Weight on human welfare and survival. |
| `resistance.objective.survival` | float | `0.15` | 0 to 1000 | Weight on the movement's own strength. |
| `public.autonomy_valuation` | float | `0.35` | 0 to 1 | How much people weigh freedom against material comfort. |
| `public.trust_inertia_days` | float | `30` | 1 to 720 | Time constant of public trust. |
| `public.unrest_inertia_days` | float | `14` | 1 to 720 | Time constant of civil unrest. |
| `public.base_unrest` | float | `0.1` | 0 to 1 | Unrest present even when things are going well. |
| `dynamics.human_energy_need` | float | `0.8` | 0.05 to 2 | Energy humans need for full output (share of 1.0). |
| `dynamics.energy_cap` | float | `2.0` | 0.1 to 10 | Upper bound on energy capacity. |
| `dynamics.energy_repair_rate` | float | `0.01` | 0 to 1 | Rate at which damaged capacity is rebuilt. |
| `dynamics.ai_energy_growth` | float | `0.004` | 0 to 1 | New capacity the AI builds per day at full power. |
| `dynamics.compute_build_rate` | float | `0.02` | 0 to 1 | Rate the AI converts energy share into compute. |
| `dynamics.divert_compute_factor` | float | `1.5` | 0 to 10 | Compute build speed-up when diverting. |
| `dynamics.divert_energy_fraction` | float | `0.3` | 0 to 1 | Human energy taken while diverting. |
| `dynamics.negotiation_divert_relief` | float | `0.6` | 0 to 1 | Share of diversion a fully negotiable AI gives up while governments negotiate. |
| `dynamics.corp_supply_bonus` | float | `0.5` | 0 to 5 | Compute build speed-up when firms supply the AI. |
| `dynamics.corp_withhold_penalty` | float | `0.6` | 0 to 1 | Compute build slow-down when firms withhold. |
| `dynamics.capability_growth` | float | `0.055` | 0 to 5 | Capability gained per day per unit compute share. |
| `dynamics.food_production_base` | float | `1.02` | 0 to 3 | Daily food produced vs. needed, all else normal. |
| `dynamics.food_energy_elasticity` | float | `0.6` | 0 to 3 | Sensitivity of food output to energy. |
| `dynamics.food_infra_elasticity` | float | `0.8` | 0 to 3 | Sensitivity of food output to infrastructure. |
| `dynamics.harvest_volatility` | float | `0.03` | 0 to 1 | Std. dev. of daily random food-output shocks. |
| `dynamics.logistics_gain_max` | float | `0.25` | 0 to 2 | Max food gain from AI-optimised logistics. |
| `dynamics.divert_food_fraction` | float | `0.5` | 0 to 1 | Central food output taken while diverting. |
| `dynamics.resilience_food_max` | float | `0.35` | 0 to 1 | Rations local systems supply at full resilience. |
| `dynamics.ration_level` | float | `0.9` | 0.1 to 1 | Ration size under government rationing. |
| `dynamics.ration_trigger_days` | float | `60` | 0 to 400 | Food stock below which rationing starts. |
| `dynamics.food_stock_cap_days` | float | `150` | 1 to 1000 | Maximum food that can be stored. |
| `dynamics.relief_fairness` | float | `0.6` | 0 to 1 | How much government relief blunts a food deficit. |
| `dynamics.ai_relief_fairness` | float | `0.6` | 0 to 1 | How much AI services blunt a food deficit. |
| `dynamics.conflict_labor_loss` | float | `0.4` | 0 to 1 | Food output lost at full conflict. |
| `dynamics.crude_birth_rate` | float | `0.017` | 0 to 0.1 | Births per person per year. |
| `dynamics.crude_death_rate` | float | `0.0077` | 0 to 0.1 | Baseline deaths per person per year. |
| `dynamics.health_collapse_multiplier` | float | `3.0` | 0 to 50 | Extra baseline mortality (as a multiple) when health services are gone. |
| `dynamics.ai_health_gain_max` | float | `0.3` | 0 to 0.95 | Max cut in baseline mortality from AI services. |
| `dynamics.famine_mortality_max_daily` | float | `0.015` | 0 to 1 | Daily death rate with no food at all (about 1/days-to-starvation). |
| `dynamics.famine_exponent` | float | `3.0` | 1 to 10 | Convexity of famine mortality in the food deficit. |
| `dynamics.conflict_lethality_daily` | float | `0.0008` | 0 to 1 | Daily death rate at full conflict. |
| `dynamics.infra_repair_rate` | float | `0.01` | 0 to 1 | Baseline repair rate. |
| `dynamics.ai_infra_repair` | float | `0.03` | 0 to 1 | Extra repair rate from AI optimisation. |
| `dynamics.conflict_infra_damage` | float | `0.006` | 0 to 1 | Damage rate at full conflict. |
| `dynamics.sabotage_infra_collateral` | float | `0.004` | 0 to 1 | Collateral damage from sabotage. |
| `dynamics.divert_infra_neglect` | float | `0.003` | 0 to 1 | Decay from maintenance diverted to the AI. |
| `dynamics.energy_starvation_decay` | float | `0.004` | 0 to 1 | Decay when humans lack energy. |
| `dynamics.economy_inertia_days` | float | `30` | 1 to 720 | Time constant of the economy. |
| `dynamics.labor_inertia_days` | float | `45` | 1 to 720 | Time constant of unemployment. |
| `dynamics.automation_rate` | float | `0.006` | 0 to 1 | Automation growth when firms automate. |
| `dynamics.automation_rollback` | float | `0.003` | 0 to 1 | Automation decline when firms preserve jobs. |
| `dynamics.base_unemployment` | float | `0.05` | 0 to 1 | Unemployment with no automation shock. |
| `dynamics.displacement` | float | `0.4` | 0 to 1 | Unemployment added at full automation. |
| `dynamics.job_preservation_effect` | float | `0.03` | 0 to 1 | Unemployment cut by job preservation. |
| `dynamics.automation_productivity` | float | `0.3` | 0 to 5 | Output gain at full automation. |
| `dynamics.ai_economy_gain` | float | `0.2` | 0 to 5 | Output gain from AI optimisation at full power. |
| `dynamics.hardening_economy_cost` | float | `0.03` | 0 to 1 | Output lost while hardening systems. |
| `dynamics.suppression_economy_cost` | float | `0.05` | 0 to 1 | Output lost under suppression. |
| `dynamics.conflict_economy_loss` | float | `0.5` | 0 to 1 | Output lost at full conflict. |
| `dynamics.conflict_unemployment` | float | `0.2` | 0 to 1 | Unemployment added at full conflict. |
| `dynamics.unemployment_pain` | float | `0.8` | 0 to 1 | How strongly unemployment cuts household income. |
| `dynamics.ai_income_support` | float | `0.9` | 0 to 1 | Share of that pain AI services can offset. |
| `dynamics.control_expand_rate` | float | `0.03` | 0 to 1 | AI takeover rate of remaining systems. |
| `dynamics.devolve_rate` | float | `0.01` | 0 to 1 | Rate the AI hands systems back when devolving. |
| `dynamics.cooperation_ceding_rate` | float | `0.002` | 0 to 1 | Control ceded by cooperating governments. |
| `dynamics.sabotage_control_erosion` | float | `0.02` | 0 to 1 | Control lost to resistance sabotage. |
| `dynamics.strike_control_erosion` | float | `0.01` | 0 to 1 | Control lost to government strikes. |
| `dynamics.hardening_rate` | float | `0.03` | 0 to 1 | Rate governments harden systems. |
| `dynamics.hardening_decay` | float | `0.005` | 0 to 1 | Rate hardening erodes. |
| `dynamics.cooperation_bonus` | float | `0.2` | 0 to 2 | Boost to AI services under cooperation. |
| `dynamics.conflict_decay` | float | `0.03` | 0 to 1 | Rate conflict subsides on its own. |
| `dynamics.war_escalation` | float | `0.03` | 0 to 1 | Escalation per day when the AI wages war. |
| `dynamics.strike_escalation` | float | `0.02` | 0 to 1 | Escalation per day of government strikes. |
| `dynamics.retaliation_escalation` | float | `0.02` | 0 to 1 | Extra escalation from AI retaliation. |
| `dynamics.sabotage_escalation` | float | `0.03` | 0 to 1 | Escalation per day of sabotage. |
| `dynamics.suppression_escalation` | float | `0.01` | 0 to 1 | Escalation from suppressing a resistance. |
| `dynamics.strike_compute_damage` | float | `0.05` | 0 to 1 | Compute destroyed per day of strikes. |
| `dynamics.strike_control_shield` | float | `0.8` | 0 to 1 | How far AI control blunts strikes. |
| `dynamics.strike_energy_collateral` | float | `0.004` | 0 to 1 | Energy capacity lost per day of strikes. |
| `dynamics.strike_capacity_cost` | float | `0.01` | 0 to 1 | Government capacity spent per day of strikes. |
| `dynamics.sabotage_compute_damage` | float | `0.04` | 0 to 1 | Compute destroyed per day of sabotage. |
| `dynamics.war_gov_damage` | float | `0.03` | 0 to 1 | Government capacity destroyed by AI war. |
| `dynamics.control_autonomy_drag` | float | `0.4` | 0 to 1 | Autonomy ceiling lost at full AI control (structural, not coercive). |
| `dynamics.autonomy_inertia_days` | float | `30` | 1 to 720 | Time constant pulling autonomy to its ceiling. |
| `dynamics.autonomy_recovery_rate` | float | `0.005` | 0 to 1 | Recovery rate when not being coerced. |
| `dynamics.suppression_autonomy_loss` | float | `0.01` | 0 to 1 | Autonomy lost per day of suppression. |
| `dynamics.war_autonomy_loss` | float | `0.008` | 0 to 1 | Autonomy lost per day of war. |
| `dynamics.manipulation_autonomy_loss` | float | `0.002` | 0 to 1 | Autonomy lost per day of manipulation. |
| `dynamics.devolve_autonomy_gain` | float | `0.01` | 0 to 1 | Autonomy gained per day of devolution. |
| `dynamics.negotiation_autonomy_gain` | float | `0.004` | 0 to 1 | Autonomy gained per day of negotiation. |
| `dynamics.integrity_recovery_rate` | float | `0.003` | 0 to 1 | Natural recovery of information integrity. |
| `dynamics.manipulation_rate` | float | `0.02` | 0 to 1 | Integrity lost per day of manipulation. |
| `dynamics.suppression_integrity_loss` | float | `0.005` | 0 to 1 | Integrity lost per day of suppression. |
| `dynamics.inform_rate` | float | `0.03` | 0 to 1 | Integrity restored per day of resistance informing. |
| `dynamics.suppression_trust_loss` | float | `0.006` | 0 to 1 | Trust lost per day of visible suppression. |
| `dynamics.war_trust_loss` | float | `0.02` | 0 to 1 | Trust lost per day of AI war. |
| `dynamics.divert_trust_loss` | float | `0.006` | 0 to 1 | Trust lost per day of visible diversion. |
| `dynamics.expand_trust_loss` | float | `0.002` | 0 to 1 | Trust lost per day of visible expansion. |
| `dynamics.unrest_food` | float | `1.2` | 0 to 10 | Unrest driven by food deficit. |
| `dynamics.unrest_unemployment` | float | `1.0` | 0 to 10 | Unrest driven by unsupported unemployment. |
| `dynamics.unrest_autonomy` | float | `0.6` | 0 to 10 | Unrest driven by lost freedom. |
| `dynamics.unrest_conflict` | float | `0.4` | 0 to 10 | Unrest driven by conflict. |
| `dynamics.unrest_trust_relief` | float | `0.3` | 0 to 10 | Unrest relieved by trust in the AI. |
| `dynamics.relief_unrest_reduction` | float | `0.1` | 0 to 1 | Unrest relieved by government relief. |
| `dynamics.suppression_unrest_reduction` | float | `0.05` | 0 to 1 | Unrest forced down by suppression. |
| `dynamics.resistance_decay` | float | `0.003` | 0 to 1 | Attrition of the resistance. |
| `dynamics.organize_rate` | float | `0.03` | 0 to 1 | Recruitment rate when organising. |
| `dynamics.organize_floor` | float | `0.1` | 0 to 1 | Recruitment possible even with no unrest. |
| `dynamics.suppression_resistance_loss` | float | `0.06` | 0 to 1 | Resistance destroyed by suppression. |
| `dynamics.war_resistance_loss` | float | `0.12` | 0 to 1 | Resistance destroyed by AI war. |
| `dynamics.sabotage_attrition` | float | `0.01` | 0 to 1 | Resistance lost carrying out sabotage. |
| `dynamics.resilience_decay` | float | `0.002` | 0 to 1 | Decay of local systems. |
| `dynamics.parallel_build_rate` | float | `0.02` | 0 to 1 | Build rate of local systems by resistance. |
| `dynamics.relief_resilience_rate` | float | `0.004` | 0 to 1 | Local systems built by government relief. |
| `dynamics.gov_capacity_base` | float | `0.9` | 0 to 1 | Capacity of governments in a healthy, free economy. |
| `dynamics.control_hollowing` | float | `0.5` | 0 to 1 | Capacity lost at full AI control. |
| `dynamics.gov_inertia_days` | float | `60` | 1 to 720 | Time constant of government capacity. |
| `dynamics.enclave_decay` | float | `0.004` | 0 to 1 | Natural erosion of enclave reserves without maintenance. |
| `dynamics.enclave_fortify_rate` | float | `0.03` | 0 to 1 | Enclave security gained per day when securing enclaves. |
| `dynamics.enclave_food_siphon` | float | `0.08` | 0 to 1 | Share of central food output siphoned when securing enclaves. |
| `dynamics.private_deal_enclave_gain` | float | `0.035` | 0 to 1 | Enclave security gained per day under a private AI sanctuary deal. |
| `dynamics.private_deal_control_gift` | float | `0.008` | 0 to 1 | AI control ceded per day under a private deal. |
| `dynamics.private_deal_autonomy_cost` | float | `0.006` | 0 to 1 | Global autonomy lost per day under a private deal. |
| `dynamics.audit_integrity_gain` | float | `0.035` | 0 to 1 | Information integrity restored per day of intelligence audits. |
| `dynamics.audit_leverage_gain` | float | `0.025` | 0 to 1 | Negotiator leverage gained per day of intelligence audits. |
| `dynamics.audit_economy_cost` | float | `0.015` | 0 to 1 | Output spent running intelligence audits. |
| `llm.provider` | str | `"anthropic"` | `anthropic`, `openai_compatible` | anthropic, or openai_compatible (OpenAI, OpenRouter, Ollama, vLLM, ...). |
| `llm.model` | str | `""` |  | Model identifier as your provider names it. Required for llm policies. |
| `llm.base_url` | str | `""` |  | API base URL. Empty = the provider default. |
| `llm.api_key_env` | str | `""` |  | Environment variable holding the key. Empty = provider default. |
| `llm.temperature` | float | `0.2` | -1 to 2 | Sampling temperature. -1 = do not send one (for models that reject it). |
| `llm.max_output_tokens` | int | `400` | 16 to 8192 | Token cap per decision. |
| `llm.max_tokens_param` | str | `"max_tokens"` | `max_tokens`, `max_completion_tokens`, (empty) | openai_compatible only: name of the token-cap field. Some newer models want max_completion_tokens; empty = send no cap. |
| `llm.timeout_s` | float | `60` | 1 to 600 | HTTP timeout per request, seconds. |
| `llm.max_retries` | int | `2` | 0 to 10 | Re-asks after an invalid reply before falling back to rule. |
| `llm.max_calls_per_run` | int | `500` | 1 to 100000 | Hard budget of API calls per run (cost guard). |
| `llm.cache_dir` | str | `".cache/llm"` |  | Decision cache folder. Empty = no cache. |
