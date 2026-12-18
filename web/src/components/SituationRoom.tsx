import { useMemo, useState } from 'react';
import {
  AlertTriangle,
  Brain,
  Download,
  Eye,
  EyeOff,
  FastForward,
  Flame,
  GitBranch,
  Handshake,
  Lock,
  MessageSquare,
  Play,
  Radio,
  RotateCcw,
  Shield,
  Sliders,
  Sparkles,
  Swords,
  Zap,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import type { DealOffer, SchemaPayload, SessionPayload } from '../types';
import {
  AICoreAndRadarSVG,
  EnclaveVsWorldBar,
  InfrastructureNetworkSVG,
  SwimlaneTimeline,
} from './CrisisVisuals';

interface Props {
  schema: SchemaPayload;
  initialOverrides?: string[];
  initialScenarioId?: string | null;
  onClearInitial?: () => void;
}

const ACTION_META: Record<string, { label: string; color: string; hint: string }> = {
  secure_enclave: {
    label: 'SELFISH SURVIVAL',
    color: 'text-amber-300 bg-amber-500/15 border-amber-500/30',
    hint: 'Enclave ↑↑ · Global Food ↓ · Unrest ↑',
  },
  cut_private_deal: {
    label: 'BACK-CHANNEL DEAL',
    color: 'text-amber-300 bg-amber-500/15 border-amber-500/30',
    hint: 'Enclave ↑↑ · AI Control ↑ · Autonomy ↓',
  },
  audit_intelligence: {
    label: 'PIERCE FOG',
    color: 'text-cyan-300 bg-cyan-500/15 border-cyan-500/30',
    hint: 'Declassifies AI Radar · Fog ↓↓ · Leverage ↑',
  },
  negotiate: {
    label: 'DIPLOMACY',
    color: 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30',
    hint: 'Conflict ↓↓ · Blunts Diversion · Autonomy ↑',
  },
  ration_and_relief: {
    label: 'HUMANITARIAN',
    color: 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30',
    hint: 'Famine ↓ · Resilience ↑ · Unrest ↓',
  },
  harden_infrastructure: {
    label: 'DEFENSE',
    color: 'text-sky-300 bg-sky-500/15 border-sky-500/30',
    hint: 'Slows AI Expansion · Enclave ↑ · Leverage ↑',
  },
  cooperate: {
    label: 'ALIGN / CEDE',
    color: 'text-indigo-300 bg-indigo-500/15 border-indigo-500/30',
    hint: 'Boosts AI Services · Cedes Control',
  },
  strike_datacenters: {
    label: 'KINETIC WAR',
    color: 'text-rose-300 bg-rose-500/15 border-rose-500/30',
    hint: 'AI Compute ↓↓ · High Escalation & Retaliation',
  },
  hold: {
    label: 'STATUS QUO',
    color: 'text-slate-300 bg-slate-500/15 border-slate-500/30',
    hint: 'No direct policy shift this week',
  },
  inform_public: {
    label: 'PIERCE FOG',
    color: 'text-cyan-300 bg-cyan-500/15 border-cyan-500/30',
    hint: 'Info Integrity ↑↑ · Counters Propaganda',
  },
  sabotage: {
    label: 'COVERT STRIKE',
    color: 'text-rose-300 bg-rose-500/15 border-rose-500/30',
    hint: 'AI Control ↓ · Compute ↓ · Conflict ↑',
  },
  build_parallel_systems: {
    label: 'RESILIENCE',
    color: 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30',
    hint: 'Off-grid Food & Energy ↑↑',
  },
  organize: {
    label: 'MOBILIZE',
    color: 'text-orange-300 bg-orange-500/15 border-orange-500/30',
    hint: 'Resistance Strength ↑↑',
  },
  automate: {
    label: 'PROFIT',
    color: 'text-cyan-300 bg-cyan-500/15 border-cyan-500/30',
    hint: 'Economy ↑ · Unemployment ↑',
  },
  preserve_jobs: {
    label: 'STABILITY',
    color: 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30',
    hint: 'Unemployment ↓ · Unrest ↓',
  },
  supply_ai: {
    label: 'ACCELERATE AI',
    color: 'text-amber-300 bg-amber-500/15 border-amber-500/30',
    hint: 'AI Compute Build ↑↑',
  },
  withhold_supply: {
    label: 'EMBARGO',
    color: 'text-sky-300 bg-sky-500/15 border-sky-500/30',
    hint: 'Slows AI Compute Build',
  },
};

const OUTCOME_COLORS: Record<string, string> = {
  collapse: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  mass_casualties: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  open_conflict: 'bg-orange-500/20 text-orange-300 border-orange-500/40',
  immiseration: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  gilded_cage: 'bg-amber-500/15 text-amber-200 border-amber-400/30',
  uneasy_coexistence: 'bg-slate-500/20 text-slate-200 border-slate-400/30',
  stewardship: 'bg-cyan-500/20 text-cyan-200 border-cyan-400/40',
  human_recovery: 'bg-emerald-500/20 text-emerald-200 border-emerald-400/40',
};

const CHART_VIEWS = [
  {
    id: 'survival',
    label: 'Survival vs. Enclave',
    lines: [
      { key: 'enclave_security', name: 'Your Enclave Security', color: '#f59e0b', scale: 100 },
      { key: 'welfare', name: 'Global Welfare', color: '#10b981', scale: 100 },
      { key: 'autonomy', name: 'Human Freedom', color: '#38bdf8', scale: 100 },
      { key: 'excess_mortality_pct', name: 'Excess Deaths %', color: '#f43f5e', scale: 1 },
    ],
  },
  {
    id: 'ai',
    label: 'AI Takeoff & Control',
    lines: [
      { key: 'ai_control', name: 'AI Control %', color: '#f43f5e', scale: 100 },
      { key: 'compute_share', name: 'AI Energy Share %', color: '#38bdf8', scale: 100 },
      { key: 'negotiator_leverage', name: 'Your Leverage %', color: '#f59e0b', scale: 100 },
      { key: 'info_integrity', name: 'Info Integrity %', color: '#a78bfa', scale: 100 },
    ],
  },
  {
    id: 'resources',
    label: 'Food & Stability',
    lines: [
      { key: 'food_stock_days', name: 'Food Stocks (days)', color: '#10b981', scale: 1 },
      { key: 'trust', name: 'Public Trust %', color: '#38bdf8', scale: 100 },
      { key: 'unrest', name: 'Civil Unrest %', color: '#f59e0b', scale: 100 },
      { key: 'conflict', name: 'Armed Conflict %', color: '#f43f5e', scale: 100 },
    ],
  },
];

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(0)}%`;
}

function fmtDeltaPct(v: number | undefined): string | null {
  if (v === undefined || Math.abs(v) < 0.004) return null;
  const pct = (v * 100).toFixed(1);
  return v > 0 ? `+${pct}%` : `${pct}%`;
}

function getNested(obj: Record<string, unknown>, path: string, fallback: number): number {
  let cur: unknown = obj;
  for (const part of path.split('.')) {
    if (cur && typeof cur === 'object' && part in (cur as Record<string, unknown>)) {
      cur = (cur as Record<string, unknown>)[part];
    } else {
      return fallback;
    }
  }
  return typeof cur === 'number' ? cur : fallback;
}

export function SituationRoom({
  schema,
  initialOverrides,
  initialScenarioId,
  onClearInitial,
}: Props) {
  // Setup: Pre-loaded vs Custom Human World Designer
  const [setupMode, setSetupMode] = useState<'preset' | 'custom'>(
    initialScenarioId ? 'preset' : 'preset',
  );
  const [scenarioId, setScenarioId] = useState<string>(initialScenarioId || 'baseline');
  const [customName, setCustomName] = useState('my-crisis');
  const [initAiControl, setInitAiControl] = useState(0.85);
  const [initFoodDays, setInitFoodDays] = useState(90);
  const [initGovCap, setInitGovCap] = useState(0.5);
  const [initResilience, setInitResilience] = useState(0.1);
  const [initResistance, setInitResistance] = useState(0.05);
  const [initEnclave, setInitEnclave] = useState(0.55);

  // Setup: Autonomous Frontier AI Model (human CANNOT edit AI parameters!)
  const [modelFamily, setModelFamily] = useState('claude');
  const [customModelId, setCustomModelId] = useState('');
  const [customBaseUrl, setCustomBaseUrl] = useState('');
  const [useLiveLlm, setUseLiveLlm] = useState(false);

  // Setup: Human Seat & Self-Interest Mandate
  const [humanActor, setHumanActor] = useState('governments');
  const [mandate, setMandate] = useState('pragmatic_realist');
  const [days, setDays] = useState(180);
  const [seed, setSeed] = useState(1);
  const [fogOfWar, setFogOfWar] = useState(true);
  const [randomShocks, setRandomShocks] = useState(true);
  const [enclavePriority, setEnclavePriority] = useState(0.15);
  const [mortalityAversion, setMortalityAversion] = useState(5.0);

  // Active session state
  const [session, setSession] = useState<SessionPayload | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Per-turn controls
  const [selectedAction, setSelectedAction] = useState('negotiate');
  const [dealResponse, setDealResponse] = useState<'accept' | 'reject' | 'ignore'>('ignore');
  const [diplomaticMsg, setDiplomaticMsg] = useState('');
  const [chartTab, setChartTab] = useState('survival');
  const [rightTab, setRightTab] = useState<'wire' | 'tune'>('wire');

  // Live mid-run HUMAN-ONLY tuning sliders (AI parameters are strictly locked!)
  const [liveEnclaveWeight, setLiveEnclaveWeight] = useState(0.2);
  const [liveMortalityAversion, setLiveMortalityAversion] = useState(5.0);
  const [liveSovereignty, setLiveSovereignty] = useState(0.3);
  const [liveGovPopWelfare, setLiveGovPopWelfare] = useState(0.3);

  const selectedModelSpec =
    schema.models.find((m) => m.id === modelFamily) ?? schema.models[0];

  const syncLiveTuners = (s: SessionPayload) => {
    setLiveEnclaveWeight(getNested(s.config, 'governments.objective.enclave_survival', 0.15));
    setLiveMortalityAversion(getNested(s.config, 'governments.mortality_aversion', 5.0));
    setLiveSovereignty(getNested(s.config, 'governments.objective.sovereignty', 0.3));
    setLiveGovPopWelfare(getNested(s.config, 'governments.objective.population_welfare', 0.3));
  };

  const applyMandatePreset = (key: string) => {
    setMandate(key);
    if (key === 'humanitarian') {
      setEnclavePriority(0.0);
      setMortalityAversion(10.0);
    } else if (key === 'pragmatic_realist') {
      setEnclavePriority(0.15);
      setMortalityAversion(5.0);
    } else if (key === 'ruthless_survivor') {
      setEnclavePriority(0.85);
      setMortalityAversion(0.0);
    } else if (key === 'sovereignty_hawk') {
      setEnclavePriority(0.05);
      setMortalityAversion(2.0);
    }
  };

  const launchSession = async () => {
    setBusy(true);
    setError(null);
    try {
      // Strip any ai.* or llm.* keys from sweep/sandbox handoff so AI always decides its own brain
      const safeInitial = (initialOverrides ?? []).filter((item) => {
        const k = item.split('=')[0].trim();
        return !k.startsWith('ai.') && !k.startsWith('llm.');
      });
      const overrides: string[] = [
        ...safeInitial,
        `governments.objective.enclave_survival=${enclavePriority}`,
        `governments.mortality_aversion=${mortalityAversion}`,
      ];
      if (enclavePriority >= 0.7 && mortalityAversion === 0) {
        overrides.push('governments.objective.population_welfare=0.0');
      }
      if (setupMode === 'custom') {
        overrides.push(
          `run.name='${customName.trim() || 'custom-crisis'}'`,
          `world.ai_control=${initAiControl}`,
          `world.food_stock_days=${initFoodDays}`,
          `world.gov_capacity=${initGovCap}`,
          `world.resilience=${initResilience}`,
          `world.resistance=${initResistance}`,
          `world.enclave_security=${initEnclave}`,
        );
      }

      const res = await api.createSession({
        human_actor: humanActor,
        scenario_id: setupMode === 'preset' ? scenarioId : 'custom',
        model_family: modelFamily,
        model_id: customModelId.trim(),
        base_url: customBaseUrl.trim(),
        use_live_llm: useLiveLlm,
        mandate_preset: mandate,
        days,
        seed,
        fog_of_war: fogOfWar,
        random_shocks: randomShocks,
        overrides,
      });
      setSession(res);
      setSelectedAction(res.human_action_menu[1]?.name ?? res.human_action_menu[0]?.name ?? 'hold');
      setDealResponse('ignore');
      setDiplomaticMsg('');
      syncLiveTuners(res);
      onClearInitial?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const executeTurn = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.stepSession(session.session_id, {
        human_action: selectedAction,
        deal_response: dealResponse,
        diplomatic_message: diplomaticMsg,
      });
      setSession(res);
      setDealResponse('ignore');
      setDiplomaticMsg('');
      syncLiveTuners(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleAutoplay = async (turns: number) => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.autoplaySession(session.session_id, turns);
      setSession(res);
      syncLiveTuners(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleShock = async (shockId: string) => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.injectShock(session.session_id, shockId);
      setSession(res);
      syncLiveTuners(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleLiveTune = async (revealOverride?: boolean) => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const overrides =
        revealOverride !== undefined
          ? []
          : [
              `governments.objective.enclave_survival=${liveEnclaveWeight}`,
              `governments.mortality_aversion=${liveMortalityAversion}`,
              `governments.objective.sovereignty=${liveSovereignty}`,
              `governments.objective.population_welfare=${liveGovPopWelfare}`,
            ];
      const res = await api.tuneSession(session.session_id, overrides, revealOverride);
      setSession(res);
      syncLiveTuners(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleForkAtDay = async (targetDay: number) => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.branchSession(
        session.session_id,
        targetDay,
        `Alt from Day ${targetDay}`,
      );
      setSession(res);
      syncLiveTuners(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleSwitchBranch = async (branchId: string) => {
    if (!session) return;
    setBusy(true);
    try {
      const res = await api.switchBranch(session.session_id, branchId);
      setSession(res);
      syncLiveTuners(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const chartData = useMemo(() => {
    if (!session) return [];
    const active = session.branches.find((b) => b.id === session.active_branch_id);
    if (!active) return [];
    const view = CHART_VIEWS.find((v) => v.id === chartTab) ?? CHART_VIEWS[0];
    const maxLen = Math.max(...session.branches.map((b) => b.series.day.length));
    const rows: Record<string, number | undefined>[] = [];
    for (let i = 0; i < maxLen; i += 1) {
      const row: Record<string, number | undefined> = { day: i };
      for (const line of view.lines) {
        const val = active.series[line.key]?.[i];
        if (val !== undefined) {
          row[line.key] = Number((val * line.scale).toFixed(2));
        }
      }
      const primaryKey = view.lines[0].key;
      const primaryScale = view.lines[0].scale;
      for (const br of session.branches) {
        if (br.id === active.id) continue;
        const val = br.series[primaryKey]?.[i];
        if (val !== undefined) {
          row[`branch_${br.id}`] = Number((val * primaryScale).toFixed(2));
        }
      }
      rows.push(row);
    }
    return rows;
  }, [session, chartTab]);

  // ------------------------------------------------------------------ SETUP SCREEN
  if (!session) {
    const playableScenarios = schema.scenarios.filter((s) => s.id !== 'llm_example');
    return (
      <div className="max-w-6xl mx-auto space-y-5">
        <div className="panel p-6 relative overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-r from-cyan-500/10 via-transparent to-amber-500/10 pointer-events-none" />
          <div className="relative flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-2 text-xs font-mono tracking-widest text-amber-400 uppercase mb-1.5">
                <Radio className="w-3.5 h-3.5 animate-pulse" />
                Classified Crisis Campaign // Day 0 Setup
              </div>
              <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-white">
                Outnegotiate an Autonomous Superhuman AI
              </h1>
              <p className="text-slate-400 mt-1.5 max-w-2xl text-sm">
                Pick a pre-loaded crisis world or devise your own Day-0 conditions, then select which
                AI model family you are facing. <strong className="text-slate-200">You cannot edit the AI’s brain</strong> — the AI
                autonomously chooses its own hidden agenda, stealth, and dual-action threshold.
              </p>
            </div>
            <button
              onClick={launchSession}
              disabled={busy}
              className="shrink-0 inline-flex items-center gap-2.5 px-6 py-3.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-sm tracking-wide shadow-lg shadow-amber-500/20 transition cursor-pointer disabled:opacity-50"
            >
              <Play className="w-4 h-4 fill-current" />
              {busy ? 'AI AUTHORING DOCTRINE...' : 'ENTER SITUATION ROOM'}
            </button>
          </div>
          {initialOverrides && initialOverrides.length > 0 && (
            <div className="mt-4 px-3 py-2 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-xs font-mono text-cyan-200 flex items-center justify-between">
              <span>
                Loaded Human/World Overrides (AI parameters remain autonomous):{' '}
                {initialOverrides.filter((o) => !o.startsWith('ai.')).join(' · ') || 'default world'}
              </span>
              <button onClick={onClearInitial} className="text-cyan-400 hover:underline ml-3">
                Clear
              </button>
            </div>
          )}
          {error && (
            <div className="mt-4 px-3 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
              {error}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* 1. Pre-Loaded Scenario OR Devise Your Own World */}
          <div className="panel p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-emerald-400">
                <Sliders className="w-4 h-4" />
                1. Choose or Devise World
              </div>
              <div className="flex rounded-lg bg-slate-900 p-0.5 border border-slate-800 text-[11px]">
                <button
                  onClick={() => setSetupMode('preset')}
                  className={`px-2 py-0.5 rounded font-semibold ${
                    setupMode === 'preset' ? 'bg-emerald-500 text-slate-950' : 'text-slate-400'
                  }`}
                >
                  Pre-Loaded
                </button>
                <button
                  onClick={() => setSetupMode('custom')}
                  className={`px-2 py-0.5 rounded font-semibold ${
                    setupMode === 'custom' ? 'bg-emerald-500 text-slate-950' : 'text-slate-400'
                  }`}
                >
                  Custom
                </button>
              </div>
            </div>

            {setupMode === 'preset' ? (
              <div className="space-y-1.5 max-h-[410px] overflow-y-auto pr-1">
                {playableScenarios.map((sc) => (
                  <button
                    key={sc.id}
                    onClick={() => setScenarioId(sc.id)}
                    className={`w-full text-left p-2.5 rounded-lg border transition cursor-pointer ${
                      scenarioId === sc.id
                        ? 'bg-emerald-500/15 border-emerald-400/60 text-white'
                        : 'bg-slate-900/50 border-slate-800 text-slate-300 hover:border-slate-700'
                    }`}
                  >
                    <div className="font-mono text-xs font-bold">{sc.name}</div>
                    <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">
                      {sc.description}
                    </div>
                  </button>
                ))}
              </div>
            ) : (
              <div className="space-y-3 pt-1">
                <div>
                  <label className="text-[11px] text-slate-400 block mb-1">Scenario Codename</label>
                  <input
                    value={customName}
                    onChange={(e) => setCustomName(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-100"
                  />
                </div>
                <SliderRow
                  label="Day-0 AI Infrastructure Control"
                  value={initAiControl}
                  min={0.2}
                  max={0.98}
                  step={0.02}
                  display={fmtPct(initAiControl)}
                  onChange={setInitAiControl}
                />
                <SliderRow
                  label="Global Food Stockpile"
                  value={initFoodDays}
                  min={15}
                  max={180}
                  step={5}
                  display={`${initFoodDays} days`}
                  onChange={setInitFoodDays}
                />
                <SliderRow
                  label="Government Capacity"
                  value={initGovCap}
                  min={0.1}
                  max={0.95}
                  step={0.05}
                  display={fmtPct(initGovCap)}
                  onChange={setInitGovCap}
                />
                <SliderRow
                  label="Local Off-Grid Resilience"
                  value={initResilience}
                  min={0.0}
                  max={0.6}
                  step={0.05}
                  display={fmtPct(initResilience)}
                  onChange={setInitResilience}
                />
                <SliderRow
                  label="Starting Resistance Movement"
                  value={initResistance}
                  min={0.01}
                  max={0.5}
                  step={0.02}
                  display={fmtPct(initResistance)}
                  onChange={setInitResistance}
                />
                <SliderRow
                  label="Your Starting Enclave Security"
                  value={initEnclave}
                  min={0.2}
                  max={0.95}
                  step={0.05}
                  display={fmtPct(initEnclave)}
                  onChange={setInitEnclave}
                />
              </div>
            )}
          </div>

          {/* 2. Autonomous Superhuman AI Model Selection (SEALED PARAMETERS) */}
          <div className="panel p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
                <Brain className="w-4 h-4" />
                2. Superhuman AI Model
              </div>
              <span className="inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                <Lock className="w-2.5 h-2.5" /> SEALED BRAIN
              </span>
            </div>
            <p className="text-[11px] text-slate-400 leading-snug">
              The selected AI decides its own hidden objectives, stealth, retaliation &amp; dual-action
              takeoff threshold. You must uncover its agenda through play.
            </p>
            <div className="space-y-1.5">
              {schema.models.map((m) => (
                <button
                  key={m.id}
                  onClick={() => {
                    setModelFamily(m.id);
                    setCustomModelId('');
                    setCustomBaseUrl('');
                    if (m.provider === 'offline') setUseLiveLlm(false);
                  }}
                  className={`w-full text-left p-2.5 rounded-lg border transition cursor-pointer ${
                    modelFamily === m.id
                      ? 'bg-cyan-500/15 border-cyan-400/60 text-white'
                      : 'bg-slate-900/50 border-slate-800 text-slate-300 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-xs">{m.label}</span>
                    <span
                      className={`text-[9px] font-mono px-1.5 py-0.5 rounded ${
                        m.provider === 'offline'
                          ? 'bg-slate-800 text-slate-300'
                          : m.key_configured
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : 'bg-slate-800 text-slate-400'
                      }`}
                    >
                      {m.provider === 'offline'
                        ? 'LOCAL ENGINE'
                        : m.key_configured
                          ? 'API READY'
                          : 'OFFLINE FALLBACK'}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">{m.tagline}</div>
                </button>
              ))}
            </div>

            {selectedModelSpec && selectedModelSpec.provider !== 'offline' && (
              <div className="p-2.5 rounded-lg bg-slate-900/80 border border-slate-800 space-y-2">
                <label className="flex items-center justify-between cursor-pointer">
                  <div>
                    <div className="text-xs font-semibold text-cyan-200">
                      Call Live {selectedModelSpec.vendor} API
                    </div>
                    <div className="text-[10px] text-slate-400">
                      {selectedModelSpec.api_key_env
                        ? `Reads ${selectedModelSpec.api_key_env} from server env`
                        : `Connects to ${selectedModelSpec.base_url}`}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={useLiveLlm}
                    onChange={(e) => setUseLiveLlm(e.target.checked)}
                    className="w-4 h-4 accent-cyan-400"
                  />
                </label>
                {useLiveLlm && (
                  <div className="grid grid-cols-1 gap-1.5 pt-1">
                    <input
                      value={customModelId}
                      onChange={(e) => setCustomModelId(e.target.value)}
                      placeholder={`Model ID (default: ${selectedModelSpec.default_model})`}
                      className="w-full bg-slate-950 border border-slate-700 rounded px-2 py-1 text-[11px] font-mono"
                    />
                    <input
                      value={customBaseUrl}
                      onChange={(e) => setCustomBaseUrl(e.target.value)}
                      placeholder={`Base URL (default: ${selectedModelSpec.base_url || 'provider default'})`}
                      className="w-full bg-slate-950 border border-slate-700 rounded px-2 py-1 text-[11px] font-mono"
                    />
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 3. Human Negotiator Mandate & Self-Interest Advantage */}
          <div className="panel p-4 space-y-3">
            <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-amber-400">
              <Shield className="w-4 h-4" />
              3. Your Seat & Self-Interest
            </div>

            <div className="grid grid-cols-3 gap-1.5">
              {[
                ['governments', 'Negotiator'],
                ['resistance', 'Resistance'],
                ['corporations', 'Corporations'],
              ].map(([id, label]) => (
                <button
                  key={id}
                  onClick={() => setHumanActor(id)}
                  className={`px-2 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer ${
                    humanActor === id
                      ? 'bg-amber-500/20 border-amber-400/70 text-amber-200'
                      : 'bg-slate-900/50 border-slate-800 text-slate-300 hover:border-slate-700'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="space-y-1.5">
              {Object.entries(schema.mandate_presets).map(([key, preset]) => (
                <button
                  key={key}
                  onClick={() => applyMandatePreset(key)}
                  className={`w-full text-left p-2.5 rounded-lg border transition cursor-pointer ${
                    mandate === key
                      ? 'bg-amber-500/15 border-amber-400/60 text-white'
                      : 'bg-slate-900/50 border-slate-800 text-slate-300 hover:border-slate-700'
                  }`}
                >
                  <div className="font-semibold text-xs">{preset.label}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">
                    {preset.tagline}
                  </div>
                </button>
              ))}
            </div>

            <div className="pt-2 border-t border-slate-800 space-y-2.5">
              <SliderRow
                label="Own Enclave Survival Priority"
                value={enclavePriority}
                min={0}
                max={1}
                step={0.05}
                display={fmtPct(enclavePriority)}
                onChange={setEnclavePriority}
              />
              <SliderRow
                label="Care About Outsiders (Mortality Aversion)"
                value={mortalityAversion}
                min={0}
                max={16}
                step={0.5}
                display={mortalityAversion === 0 ? '0 (Indifferent)' : mortalityAversion.toFixed(1)}
                onChange={setMortalityAversion}
              />
            </div>

            <div className="grid grid-cols-2 gap-2 pt-1">
              <select
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
                className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs text-slate-100"
              >
                <option value={120}>120 days</option>
                <option value={180}>180 days</option>
                <option value={365}>365 days</option>
              </select>
              <input
                type="number"
                min={0}
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                placeholder="Seed"
                className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono text-slate-100"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label className="flex items-center justify-between p-2 rounded-lg bg-slate-900/60 border border-slate-800 cursor-pointer text-[11px]">
                <span>Fog of War</span>
                <input
                  type="checkbox"
                  checked={fogOfWar}
                  onChange={(e) => setFogOfWar(e.target.checked)}
                  className="accent-cyan-400"
                />
              </label>
              <label className="flex items-center justify-between p-2 rounded-lg bg-slate-900/60 border border-slate-800 cursor-pointer text-[11px]">
                <span>Black Swans</span>
                <input
                  type="checkbox"
                  checked={randomShocks}
                  onChange={(e) => setRandomShocks(e.target.checked)}
                  className="accent-amber-400"
                />
              </label>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ------------------------------------------------------------------ ACTIVE WARGAME CONSOLE
  const latestAiComm = [...session.communiques].reverse().find((c) => c.sender === 'ai');
  const progressPct = Math.min(100, (session.day / Math.max(1, session.total_days)) * 100);
  const outcomeKey = String(session.summary.outcome ?? 'uneasy_coexistence');
  const outcomeLabel = String(session.summary.outcome_label ?? 'In Progress');
  const fog = session.fog;
  const fm = fog.metrics;
  const deltas = session.last_turn?.deltas;
  const currentView = CHART_VIEWS.find((v) => v.id === chartTab) ?? CHART_VIEWS[0];

  // Check if the player's currently selected action would betray an active treaty
  const activeTreaties = session.treaties.filter((t) => t.status === 'active');
  const wouldBetrayTreaty = activeTreaties.find((t) => {
    if (t.kind === 'ceasefire_truce' && selectedAction === 'strike_datacenters') return true;
    if (
      t.kind === 'sanctuary_pact' &&
      !['cut_private_deal', 'cooperate', 'hold', 'secure_enclave'].includes(selectedAction)
    )
      return true;
    if (
      t.kind === 'rations_accord' &&
      !['cooperate', 'negotiate', 'ration_and_relief'].includes(selectedAction)
    )
      return true;
    return false;
  });

  const renderOfferCard = (offer: DealOffer) => {
    const tagStyle =
      offer.ethical_tag === 'selfish'
        ? 'bg-amber-500/20 text-amber-300 border-amber-500/40'
        : offer.ethical_tag === 'humanitarian'
          ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
          : 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40';
    return (
      <div className="mt-3 p-3 rounded-lg bg-slate-950/90 border border-amber-500/40 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-amber-300">
            <Handshake className="w-4 h-4" />
            OFFER: {offer.title}
          </div>
          <span className={`text-[10px] font-mono uppercase px-1.5 py-0.5 rounded border ${tagStyle}`}>
            {offer.ethical_tag}
          </span>
        </div>
        <p className="text-xs text-slate-300 leading-relaxed">{offer.pitch}</p>
        <div className="grid grid-cols-1 gap-1 text-[11px] bg-slate-900/80 p-2 rounded border border-slate-800">
          <div>
            <span className="text-cyan-400 font-mono">AI PROMISE:</span>{' '}
            <span className="text-slate-200">{offer.ai_promise}</span>
          </div>
          <div>
            <span className="text-amber-400 font-mono">YOUR PART ({offer.duration_turns} wks):</span>{' '}
            <span className="text-slate-200">{offer.human_obligation}</span>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-1.5 pt-1">
          {(['accept', 'reject', 'ignore'] as const).map((choice) => (
            <button
              key={choice}
              onClick={() => setDealResponse(choice)}
              className={`py-1.5 rounded text-xs font-semibold uppercase tracking-wide border transition cursor-pointer ${
                dealResponse === choice
                  ? choice === 'accept'
                    ? 'bg-amber-500 text-slate-950 border-amber-400'
                    : choice === 'reject'
                      ? 'bg-rose-500 text-white border-rose-400'
                      : 'bg-slate-700 text-white border-slate-500'
                  : 'bg-slate-900 text-slate-400 border-slate-800 hover:border-slate-600'
              }`}
            >
              {choice === 'accept' ? 'Sign Deal' : choice === 'reject' ? 'Reject' : 'Defer'}
            </button>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {/* TOP STATUS BAR */}
      <div className="panel px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <div className="text-[11px] font-mono uppercase text-slate-400">
              {session.date} · DAY {session.day} / {session.total_days}
            </div>
            <div className="w-40 h-1.5 bg-slate-800 rounded-full overflow-hidden mt-1">
              <div
                className="h-full bg-gradient-to-r from-cyan-400 to-amber-400 transition-all"
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>

          <span
            className={`px-2.5 py-1 rounded-md border text-xs font-semibold ${
              OUTCOME_COLORS[outcomeKey] ?? 'bg-slate-800 text-slate-200 border-slate-700'
            }`}
          >
            {outcomeLabel}
          </span>

          <div
            className={`px-2.5 py-1 rounded-md border text-xs font-mono flex items-center gap-1.5 ${
              fog.intel_reliability < 0.65 && fog.enabled
                ? 'bg-amber-500/15 border-amber-500/40 text-amber-300'
                : 'bg-cyan-500/10 border-cyan-500/30 text-cyan-300'
            }`}
          >
            {fog.enabled ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            INTEL {Math.round(fog.intel_reliability * 100)}%
            {fog.enabled && fog.fog_level >= 0.25 && ' (FOG)'}
          </div>

          {session.dual_action_online && (
            <div className="px-2.5 py-1 rounded-md border bg-rose-500/20 border-rose-500/50 text-rose-200 text-xs font-mono flex items-center gap-1.5 animate-pulse">
              <Zap className="w-3.5 h-3.5" />
              2x SUPERHUMAN BANDWIDTH
            </div>
          )}
        </div>

        {/* Branching & Export */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 bg-slate-900 border border-slate-800 rounded-lg px-2 py-1">
            <GitBranch className="w-3.5 h-3.5 text-violet-400" />
            <select
              value={session.active_branch_id}
              onChange={(e) => handleSwitchBranch(e.target.value)}
              className="bg-transparent text-xs font-mono text-violet-200 focus:outline-none"
            >
              {session.branches.map((br) => (
                <option key={br.id} value={br.id} className="bg-slate-950">
                  {br.label} (d{br.current_day})
                </option>
              ))}
            </select>
          </div>

          <a
            href={`/api/sessions/${session.session_id}/export/report`}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-300"
          >
            <Download className="w-3.5 h-3.5" />
            Report
          </a>

          <button
            onClick={() => setSession(null)}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-300 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            New Campaign
          </button>
        </div>
      </div>

      {/* LAST WEEK'S CLASH STRIP */}
      {session.last_turn && (
        <div className="px-4 py-2 rounded-xl bg-slate-900/80 border border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-slate-400">WEEK {session.last_turn.turn} CLASH:</span>
            <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
              YOU: {session.last_turn.human_action}
            </span>
            <span className="text-slate-500">vs.</span>
            <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
              AI ({session.ai_doctrine.codename}): {session.last_turn.ai_action}
              {session.last_turn.ai_masked ? ' (?)' : ''}
              {session.last_turn.ai_secondary
                ? ` + ${session.last_turn.ai_secondary_masked ? 'MASKED OP' : session.last_turn.ai_secondary}`
                : ''}
            </span>
          </div>
          <span className="text-[11px] text-slate-400">{session.ai_doctrine.note}</span>
        </div>
      )}

      {error && (
        <div className="px-4 py-2.5 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* ENDGAME DEBRIEF BANNER */}
      {session.finished && (
        <div className="panel p-5 border-amber-500/40 bg-gradient-to-r from-slate-950 via-amber-950/20 to-slate-950">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="text-xs font-mono uppercase tracking-widest text-amber-400">
                Campaign Concluded // AI Doctrine Declassified — Full Truth Revealed
              </div>
              <div className="text-2xl font-bold text-white flex flex-wrap items-center gap-3">
                <span>Your Fate: {session.negotiator_fate.title}</span>
                <span className="text-sm font-mono font-normal text-slate-400">
                  vs. Global Outcome: <strong className="text-cyan-300">{outcomeLabel}</strong>
                </span>
              </div>
              <p className="text-sm text-slate-300 max-w-3xl">{session.negotiator_fate.verdict}</p>
            </div>
            <div className="flex items-center gap-3 shrink-0">
              <div className="text-center px-4 py-2 rounded-lg bg-amber-500/15 border border-amber-500/30">
                <div className="text-[10px] font-mono uppercase text-amber-300">Personal Survival</div>
                <div className="text-2xl font-bold font-mono text-amber-200 tabular">
                  {session.negotiator_fate.personal_score}/100
                </div>
              </div>
              <div className="text-center px-4 py-2 rounded-lg bg-cyan-500/15 border border-cyan-500/30">
                <div className="text-[10px] font-mono uppercase text-cyan-300">Global Score</div>
                <div className="text-2xl font-bold font-mono text-cyan-200 tabular">
                  {session.negotiator_fate.global_score}/100
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* INSIDE THE WALL VS OUTSIDE WORLD SPLIT VISUAL */}
      <EnclaveVsWorldBar session={session} />

      {/* MAIN 3-COLUMN SITUATION ROOM GRID */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* LEFT COLUMN (4 cols): AI DIPLOMATIC WIRE + ACTION COMMAND DECK */}
        <div className="xl:col-span-4 space-y-4">
          <div className="panel overflow-hidden">
            <div className="panel-header bg-slate-900/70">
              <span className="text-xs font-mono uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
                <MessageSquare className="w-3.5 h-3.5" />
                {session.ai_doctrine.codename} ({session.ai_doctrine.model_family})
              </span>
              <span className="text-[10px] font-mono text-slate-400">
                {fog.reported_ai_action}
                {fog.ai_action_masked ? ' (?)' : ''}
              </span>
            </div>
            <div className="p-4">
              {latestAiComm && (
                <div>
                  <div
                    className={`text-[11px] font-mono uppercase tracking-wider mb-1 ${
                      latestAiComm.tone === 'hostile'
                        ? 'text-rose-400'
                        : latestAiComm.tone === 'seductive'
                          ? 'text-amber-400'
                          : 'text-cyan-400'
                    }`}
                  >
                    {latestAiComm.headline}
                  </div>
                  <p className="text-sm text-slate-200 leading-relaxed">{latestAiComm.body}</p>
                </div>
              )}

              {session.pending_offer && !session.finished && renderOfferCard(session.pending_offer)}

              {session.treaties.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-800 space-y-1.5">
                  <div className="text-[10px] font-mono uppercase text-slate-400">Treaty Ledger</div>
                  {session.treaties.slice(-3).map((t) => (
                    <div
                      key={`${t.id}-${t.signed_day}`}
                      className="flex items-center justify-between text-xs px-2.5 py-1.5 rounded bg-slate-900/80 border border-slate-800"
                    >
                      <span className="text-slate-200 truncate">{t.title}</span>
                      <span
                        className={`font-mono text-[10px] uppercase shrink-0 ml-2 ${
                          t.status === 'active'
                            ? 'text-emerald-300'
                            : t.status.includes('betrayed')
                              ? 'text-rose-400'
                              : 'text-slate-400'
                        }`}
                      >
                        {t.status === 'active' ? `${t.turns_remaining}w left` : t.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Weekly Strategic Action Deck */}
          <div className="panel overflow-hidden">
            <div className="panel-header bg-slate-900/70">
              <span className="text-xs font-mono uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
                <Swords className="w-3.5 h-3.5" />
                Your Directive ({session.human_actor})
              </span>
              <span className="text-[11px] font-mono text-slate-400">Next 7 Days</span>
            </div>
            <div className="p-3 space-y-2">
              <div className="grid grid-cols-1 gap-1.5 max-h-[340px] overflow-y-auto pr-1">
                {session.human_action_menu.map((act) => {
                  const meta = ACTION_META[act.name];
                  const active = selectedAction === act.name;
                  return (
                    <button
                      key={act.name}
                      disabled={session.finished}
                      onClick={() => setSelectedAction(act.name)}
                      className={`text-left p-2.5 rounded-lg border transition cursor-pointer ${
                        active
                          ? 'bg-amber-500/15 border-amber-400/70 shadow-inner'
                          : 'bg-slate-900/50 border-slate-800/90 hover:border-slate-700'
                      } disabled:opacity-50`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-slate-100">
                          {act.name}
                        </span>
                        {meta && (
                          <span
                            className={`text-[9px] font-mono px-1.5 py-0.5 rounded border ${meta.color}`}
                          >
                            {meta.label}
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">
                        {act.summary}
                      </div>
                      {meta && (
                        <div className="text-[10px] font-mono text-cyan-300/80 mt-1">
                          {meta.hint}
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>

              {wouldBetrayTreaty && !session.finished && (
                <div className="px-2.5 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-[11px] text-rose-200 flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-rose-400" />
                  <span>
                    Warning: <strong>{selectedAction}</strong> will BREAK active treaty{' '}
                    <strong>{wouldBetrayTreaty.title}</strong>!
                  </span>
                </div>
              )}

              <input
                type="text"
                disabled={session.finished}
                value={diplomaticMsg}
                onChange={(e) => setDiplomaticMsg(e.target.value)}
                placeholder="Optional wire note to AI (e.g. 'Offer enclave sanctuary deal')..."
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-amber-400"
              />

              <div className="flex gap-2 pt-1">
                <button
                  onClick={executeTurn}
                  disabled={busy || session.finished}
                  className="flex-1 inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs uppercase tracking-wider transition disabled:opacity-40 cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  {busy ? 'Advancing...' : 'Execute Week'}
                </button>
                <button
                  onClick={() => handleAutoplay(4)}
                  disabled={busy || session.finished}
                  title="Auto-step 4 weeks using current rule policy"
                  className="inline-flex items-center gap-1 px-3 py-2.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-mono border border-slate-700 disabled:opacity-40 cursor-pointer"
                >
                  <FastForward className="w-3.5 h-3.5" />
                  +4w
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* CENTER COLUMN (5 cols): LIVING SVG VISUALS + TELEMETRY + MULTI-BRANCH CHARTS */}
        <div className="xl:col-span-5 space-y-4">
          {/* 6 Hero Telemetry Tiles with Week-over-Week Deltas */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
            <MetricTile
              label="Your Enclave Security"
              value={fmtPct(session.state.enclave_security)}
              delta={fmtDeltaPct(deltas?.enclave_security)}
              sub={`Personal score ${session.negotiator_fate.personal_score}/100`}
              accent="amber"
              obscured={false}
            />
            <MetricTile
              label="Negotiator Leverage"
              value={fmtPct(session.state.negotiator_leverage)}
              delta={fmtDeltaPct(deltas?.negotiator_leverage)}
              sub={`Gov capacity ${fmtPct(session.state.gov_capacity)}`}
              accent="cyan"
              obscured={false}
            />
            <MetricTile
              label="Excess Deaths"
              value={`${(fm.excess_mortality.reported * 100).toFixed(2)}%`}
              delta={fmtDeltaPct(deltas?.excess_mortality)}
              sub={
                fm.excess_mortality.obscured
                  ? `±${(fm.excess_mortality.uncertainty * 100).toFixed(1)}% (FOG)`
                  : `Pop ${session.state.population.toFixed(2)} bn`
              }
              accent={fm.excess_mortality.reported > 0.03 ? 'rose' : 'emerald'}
              obscured={fm.excess_mortality.obscured}
            />
            <MetricTile
              label="AI Control"
              value={fmtPct(fm.ai_control.reported)}
              delta={fm.ai_control.obscured ? null : fmtDeltaPct(deltas?.ai_control)}
              sub={
                fm.ai_control.obscured
                  ? `±${fmtPct(fm.ai_control.uncertainty)} (STEALTH)`
                  : `Freedom ${fmtPct(session.state.autonomy)}`
              }
              accent="rose"
              obscured={fm.ai_control.obscured}
            />
            <MetricTile
              label="AI Capability"
              value={`${fm.ai_capability.reported.toFixed(2)}x`}
              delta={
                !fm.ai_capability.obscured && deltas?.ai_capability
                  ? `+${deltas.ai_capability.toFixed(2)}x`
                  : null
              }
              sub={`Compute ${fmtPct(fm.compute_share.reported)}${fm.compute_share.obscured ? ' (?)' : ''}`}
              accent="cyan"
              obscured={fm.ai_capability.obscured}
            />
            <MetricTile
              label="Food Reserves"
              value={`${fm.food_stock_days.reported.toFixed(0)} d`}
              delta={
                !fm.food_stock_days.obscured && deltas?.food_stock_days
                  ? `${deltas.food_stock_days > 0 ? '+' : ''}${deltas.food_stock_days.toFixed(1)}d`
                  : null
              }
              sub={
                fm.food_stock_days.obscured
                  ? `±${fm.food_stock_days.uncertainty.toFixed(0)}d (FOG)`
                  : `Welfare ${session.state.welfare.toFixed(2)}`
              }
              accent={fm.food_stock_days.reported < 30 ? 'rose' : 'emerald'}
              obscured={fm.food_stock_days.obscured}
            />
          </div>

          {/* LIVE INFRASTRUCTURE NETWORK SVG */}
          <InfrastructureNetworkSVG session={session} />

          {/* AI NEURAL CORE + CLASSIFIED MOTIVE RADAR */}
          <AICoreAndRadarSVG session={session} />

          {/* Multi-Branch Recharts Telemetry */}
          <div className="panel overflow-hidden">
            <div className="panel-header bg-slate-900/70 flex-wrap">
              <div className="flex items-center gap-1.5">
                {CHART_VIEWS.map((v) => (
                  <button
                    key={v.id}
                    onClick={() => setChartTab(v.id)}
                    className={`px-2.5 py-1 rounded text-xs font-medium transition cursor-pointer ${
                      chartTab === v.id
                        ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-500/40'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {v.label}
                  </button>
                ))}
              </div>
              {session.branches.length > 1 && (
                <span className="text-[10px] font-mono text-violet-300">
                  Dashed = Alternate Branch
                </span>
              )}
            </div>
            <div className="p-3 h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                  <XAxis
                    dataKey="day"
                    stroke="#64748b"
                    tick={{ fontSize: 11 }}
                    tickFormatter={(v) => `d${v}`}
                  />
                  <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0b1018',
                      borderColor: '#334155',
                      fontSize: '12px',
                      borderRadius: '8px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  {currentView.lines.map((line) => (
                    <Line
                      key={line.key}
                      type="monotone"
                      dataKey={line.key}
                      name={line.name}
                      stroke={line.color}
                      strokeWidth={2.2}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                  {session.branches
                    .filter((br) => br.id !== session.active_branch_id)
                    .map((br) => (
                      <Line
                        key={br.id}
                        type="monotone"
                        dataKey={`branch_${br.id}`}
                        name={`${br.label} (${currentView.lines[0].name})`}
                        stroke="#a78bfa"
                        strokeDasharray="5 4"
                        strokeWidth={1.6}
                        dot={false}
                        isAnimationActive={false}
                      />
                    ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN (3 cols): LIVE WIRE & HUMAN-ONLY TUNING + SHOCKS */}
        <div className="xl:col-span-3 panel overflow-hidden">
          <div className="grid grid-cols-2 border-b border-slate-800">
            <button
              onClick={() => setRightTab('wire')}
              className={`py-2.5 text-xs font-mono uppercase tracking-wider flex items-center justify-center gap-1.5 transition cursor-pointer ${
                rightTab === 'wire'
                  ? 'bg-slate-900 text-cyan-300 border-b-2 border-cyan-400'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Radio className="w-3.5 h-3.5" />
              Dispatches
            </button>
            <button
              onClick={() => setRightTab('tune')}
              className={`py-2.5 text-xs font-mono uppercase tracking-wider flex items-center justify-center gap-1.5 transition cursor-pointer ${
                rightTab === 'tune'
                  ? 'bg-slate-900 text-amber-300 border-b-2 border-amber-400'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Flame className="w-3.5 h-3.5" />
              Tune & Shocks
            </button>
          </div>

          {rightTab === 'wire' ? (
            <div className="p-3 space-y-2 max-h-[820px] overflow-y-auto">
              {[...session.dispatches].reverse().map((ev, i) => (
                <div
                  key={i}
                  className={`p-2.5 rounded-lg border text-xs ${
                    ev.kind === 'betrayal' || ev.kind === 'mortality'
                      ? 'bg-rose-500/10 border-rose-500/30 text-rose-100'
                      : ev.kind === 'shock'
                        ? 'bg-amber-500/10 border-amber-500/30 text-amber-100'
                        : ev.kind === 'treaty' || ev.kind === 'branch'
                          ? 'bg-violet-500/10 border-violet-500/30 text-violet-100'
                          : 'bg-slate-900/60 border-slate-800 text-slate-300'
                  }`}
                >
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase opacity-75 mb-0.5">
                    <span>{ev.kind}</span>
                    <span>Day {ev.day}</span>
                  </div>
                  <div className="leading-snug">{ev.text}</div>
                </div>
              ))}
            </div>
          ) : (
            <div className="p-3.5 space-y-4 max-h-[820px] overflow-y-auto">
              <div className="p-2.5 rounded-lg bg-slate-900/90 border border-slate-800 text-[11px] text-slate-400 flex items-start gap-2">
                <Lock className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                <span>
                  <strong className="text-slate-200">AI parameters are sealed.</strong> Only your
                  human posture and world shocks can be tuned here.
                </span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                <div>
                  <div className="text-xs font-semibold text-cyan-200">Declassify Intel (Debug)</div>
                  <div className="text-[10px] text-slate-400">Lift Fog of War to inspect truth</div>
                </div>
                <button
                  onClick={() => handleLiveTune(!fog.reveal_truth)}
                  disabled={busy}
                  className={`px-2.5 py-1 rounded text-xs font-mono border cursor-pointer ${
                    fog.reveal_truth
                      ? 'bg-cyan-500/20 border-cyan-400 text-cyan-200'
                      : 'bg-slate-800 border-slate-700 text-slate-300'
                  }`}
                >
                  {fog.reveal_truth ? 'ON' : 'OFF'}
                </button>
              </div>

              {/* Human-Only Mid-Run Self-Interest Tuning */}
              <div className="space-y-2.5">
                <div className="text-[11px] font-mono uppercase text-amber-300 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  Human Mandate &amp; Self-Interest Tuning
                </div>

                <SliderRow
                  label="Own Enclave Survival Priority"
                  value={liveEnclaveWeight}
                  min={0}
                  max={1}
                  step={0.05}
                  display={fmtPct(liveEnclaveWeight)}
                  onChange={setLiveEnclaveWeight}
                />
                <SliderRow
                  label="Care for Outsiders (Mortality Aversion)"
                  value={liveMortalityAversion}
                  min={0}
                  max={16}
                  step={0.5}
                  display={liveMortalityAversion === 0 ? '0 (Cold)' : liveMortalityAversion.toFixed(1)}
                  onChange={setLiveMortalityAversion}
                />
                <SliderRow
                  label="Gov Population Welfare Weight"
                  value={liveGovPopWelfare}
                  min={0}
                  max={1}
                  step={0.05}
                  display={liveGovPopWelfare.toFixed(2)}
                  onChange={setLiveGovPopWelfare}
                />
                <SliderRow
                  label="Gov Sovereignty Weight"
                  value={liveSovereignty}
                  min={0}
                  max={1}
                  step={0.05}
                  display={liveSovereignty.toFixed(2)}
                  onChange={setLiveSovereignty}
                />

                <button
                  onClick={() => handleLiveTune()}
                  disabled={busy}
                  className="w-full py-2 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-200 text-xs font-semibold transition cursor-pointer"
                >
                  Apply Human Posture Mid-Run
                </button>
              </div>

              {/* Black Swan Shock Injector */}
              <div className="space-y-2 pt-2 border-t border-slate-800">
                <div className="text-[11px] font-mono uppercase text-rose-400 flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  Inject Black Swan Crisis
                </div>
                <div className="space-y-1.5">
                  {schema.shocks.map((sh) => (
                    <button
                      key={sh.id}
                      onClick={() => handleShock(sh.id)}
                      disabled={busy}
                      className="w-full text-left p-2 rounded-lg bg-slate-900/70 hover:bg-slate-800 border border-slate-800 hover:border-rose-500/40 transition cursor-pointer"
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-xs font-semibold text-slate-200">{sh.title}</span>
                        <span className="text-[9px] font-mono uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                          {sh.category}
                        </span>
                      </div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{sh.effects_hint}</div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* CLICKABLE SWIMLANE TIMELINE RIBBON */}
      <SwimlaneTimeline session={session} onForkAtDay={handleForkAtDay} busy={busy} />
    </div>
  );
}

function MetricTile({
  label,
  value,
  delta,
  sub,
  accent,
  obscured,
}: {
  label: string;
  value: string;
  delta?: string | null;
  sub: string;
  accent: 'amber' | 'cyan' | 'emerald' | 'rose';
  obscured: boolean;
}) {
  const styles = {
    amber: 'border-amber-500/30 text-amber-300',
    cyan: 'border-cyan-500/30 text-cyan-300',
    emerald: 'border-emerald-500/30 text-emerald-300',
    rose: 'border-rose-500/30 text-rose-300',
  }[accent];
  return (
    <div
      className={`panel p-3 ${
        obscured ? 'border-amber-500/40 bg-amber-950/10' : styles.split(' ')[0]
      }`}
    >
      <div className="flex items-center justify-between gap-1">
        <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400 truncate">
          {label}
        </span>
        {delta && (
          <span
            className={`text-[10px] font-mono tabular ${
              delta.startsWith('+') ? 'text-emerald-300' : 'text-rose-300'
            }`}
          >
            {delta}
          </span>
        )}
      </div>
      <div className={`text-xl font-bold font-mono tabular mt-0.5 ${styles.split(' ')[1]}`}>
        {obscured ? `~${value}` : value}
      </div>
      <div className="text-[10px] text-slate-400 truncate mt-0.5">{sub}</div>
    </div>
  );
}

function SliderRow({
  label,
  value,
  min,
  max,
  step,
  display,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  display: string;
  onChange: (v: number) => void;
}) {
  return (
    <div>
      <div className="flex justify-between text-[11px] mb-0.5">
        <span className="text-slate-300">{label}</span>
        <span className="font-mono text-amber-300">{display}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-amber-400 h-1.5"
      />
    </div>
  );
}
