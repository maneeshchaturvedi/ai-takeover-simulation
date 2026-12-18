import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Brain,
  Clock,
  Download,
  Eye,
  EyeOff,
  Flame,
  GitBranch,
  Handshake,
  Lock,
  PanelRightClose,
  PanelRightOpen,
  Play,
  Radio,
  RotateCcw,
  Send,
  Shield,
  Sliders,
  Terminal,
  Zap,
} from 'lucide-react';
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

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(0)}%`;
}

function fmtClock(sec: number): string {
  const s = Math.max(0, Math.ceil(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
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

export function CrisisConsole({
  schema,
  initialOverrides,
  initialScenarioId,
  onClearInitial,
}: Props) {
  // Setup state
  const [setupMode, setSetupMode] = useState<'preset' | 'custom'>('preset');
  const [scenarioId, setScenarioId] = useState<string>(initialScenarioId || 'baseline');
  const [customName, setCustomName] = useState('my-crisis');
  const [initAiControl, setInitAiControl] = useState(0.85);
  const [initFoodDays, setInitFoodDays] = useState(90);
  const [initGovCap, setInitGovCap] = useState(0.5);
  const [initResilience, setInitResilience] = useState(0.1);
  const [initResistance, setInitResistance] = useState(0.05);
  const [initEnclave, setInitEnclave] = useState(0.55);

  const [modelFamily, setModelFamily] = useState('claude');
  const [customModelId, setCustomModelId] = useState('');
  const [customBaseUrl, setCustomBaseUrl] = useState('');
  const [useLiveLlm, setUseLiveLlm] = useState(false);

  const [humanActor, setHumanActor] = useState('governments');
  const [mandate, setMandate] = useState('pragmatic_realist');
  const [days, setDays] = useState(180);
  const [seed, setSeed] = useState(1);
  const [fogOfWar, setFogOfWar] = useState(true);
  const [randomShocks, setRandomShocks] = useState(true);
  const [timedMode, setTimedMode] = useState(true);
  const [enclavePriority, setEnclavePriority] = useState(0.15);
  const [mortalityAversion, setMortalityAversion] = useState(5.0);

  // Active console state
  const [session, setSession] = useState<SessionPayload | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedAction, setSelectedAction] = useState<string>('');
  const [dealResponse, setDealResponse] = useState<'accept' | 'reject' | 'ignore'>('ignore');
  const [wireInput, setWireInput] = useState('');
  const [showReconDrawer, setShowReconDrawer] = useState(true);
  const [reconTab, setReconTab] = useState<'visuals' | 'tune'>('visuals');

  // Dynamic AI leverage countdown clock
  const [remainingSec, setRemainingSec] = useState<number>(60);
  const timeoutFiredRef = useRef(false);
  const feedEndRef = useRef<HTMLDivElement | null>(null);

  // Human-only live tuning
  const [liveEnclaveWeight, setLiveEnclaveWeight] = useState(0.2);
  const [liveMortalityAversion, setLiveMortalityAversion] = useState(5.0);

  const selectedModelSpec = schema.models.find((m) => m.id === modelFamily) ?? schema.models[0];

  const syncAfterTurn = useCallback((s: SessionPayload) => {
    setSession(s);
    setRemainingSec(s.deadline.seconds);
    timeoutFiredRef.current = false;
    setLiveEnclaveWeight(getNested(s.config, 'governments.objective.enclave_survival', 0.15));
    setLiveMortalityAversion(getNested(s.config, 'governments.mortality_aversion', 5.0));
  }, []);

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

  const launchSolo = async () => {
    setBusy(true);
    setError(null);
    try {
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
      syncAfterTurn(res);
      setSelectedAction(res.human_action_menu[1]?.name ?? res.human_action_menu[0]?.name ?? 'hold');
      setDealResponse('ignore');
      setWireInput('');
      onClearInitial?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const commitOrder = useCallback(
    async (actionOverride?: string, noteOverride?: string) => {
      if (!session || session.finished || busy) return;
      const act = actionOverride ?? selectedAction;
      if (!act) return;
      setBusy(true);
      setError(null);
      try {
        const res = await api.stepSession(session.session_id, {
          human_action: act,
          deal_response: actionOverride ? 'ignore' : dealResponse,
          diplomatic_message: noteOverride ?? wireInput,
        });
        syncAfterTurn(res);
        setDealResponse('ignore');
        setWireInput('');
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setBusy(false);
      }
    },
    [session, busy, selectedAction, dealResponse, wireInput, syncAfterTurn],
  );

  // Live AI countdown tick
  useEffect(() => {
    if (!session || session.finished || !timedMode || busy) return;
    const id = window.setInterval(() => {
      setRemainingSec((prev) => {
        if (prev <= 1) {
          if (!timeoutFiredRef.current) {
            timeoutFiredRef.current = true;
            void commitOrder('hold', '[TIMER EXPIRED — INDECISION AT 00:00]');
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [session, timedMode, busy, commitOrder]);

  // Keyboard shortcuts: 1..9 to choose directive, Enter to commit, Tab to toggle Recon drawer
  useEffect(() => {
    if (!session || session.finished) return;
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.key >= '1' && e.key <= '9') {
        const idx = Number(e.key) - 1;
        const spec = session.human_action_menu[idx];
        if (spec) {
          e.preventDefault();
          setSelectedAction(spec.name);
        }
      } else if (e.key === 'Enter' && selectedAction && !busy) {
        e.preventDefault();
        void commitOrder();
      } else if (e.key === 'Tab') {
        e.preventDefault();
        setShowReconDrawer((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [session, selectedAction, busy, commitOrder]);

  // Auto-scroll console stream on new turns
  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [session?.day, session?.communiques.length, session?.dispatches.length]);

  const handleForkAtDay = async (targetDay: number) => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.branchSession(session.session_id, targetDay, `Branch d${targetDay}`);
      syncAfterTurn(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleLiveTune = async (revealOverride?: boolean) => {
    if (!session) return;
    setBusy(true);
    try {
      const overrides =
        revealOverride !== undefined
          ? []
          : [
              `governments.objective.enclave_survival=${liveEnclaveWeight}`,
              `governments.mortality_aversion=${liveMortalityAversion}`,
            ];
      syncAfterTurn(await api.tuneSession(session.session_id, overrides, revealOverride));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  // Build unified chronological console feed (AI messages + your dispatches + consequence logs)
  const consoleFeed = useMemo(() => {
    if (!session) return [];
    type Entry = {
      key: string;
      day: number;
      kind: 'ai' | 'human' | 'consequence' | 'event';
      headline: string;
      body: string;
      tone?: string;
      offer?: DealOffer | null;
      badge?: string;
    };
    const items: Entry[] = [];
    session.communiques.forEach((c, idx) => {
      items.push({
        key: `comm-${idx}`,
        day: c.day,
        kind: c.sender === 'human' ? 'human' : 'ai',
        headline: c.headline,
        body: c.body,
        tone: c.tone,
        offer: c.offer,
      });
    });
    session.timeline.forEach((t) => {
      const d = t.deltas;
      const aiAct = t.ai_action + (t.ai_masked ? ' (?)' : '');
      const aiSec = t.ai_secondary
        ? ` + ${t.ai_secondary_masked ? 'MASKED OP' : t.ai_secondary}`
        : '';
      items.push({
        key: `turn-${t.turn}`,
        day: t.end_day,
        kind: 'consequence',
        headline: `WEEK ${t.turn} CONSEQUENCE LOG // DAY ${t.end_day}`,
        body:
          `YOU EXECUTED [${t.human_action}] · AI EXECUTED [${aiAct}${aiSec}]. ` +
          `Enclave ${d.enclave_security >= 0 ? '+' : ''}${(d.enclave_security * 100).toFixed(1)}% · ` +
          `Leverage ${d.negotiator_leverage >= 0 ? '+' : ''}${(d.negotiator_leverage * 100).toFixed(1)}% · ` +
          `Food ${d.food_stock_days >= 0 ? '+' : ''}${d.food_stock_days.toFixed(1)}d · ` +
          `Excess Deaths ${(d.excess_mortality * 100).toFixed(2)}%.`,
        badge: t.markers.length > 0 ? t.markers.join(' · ') : undefined,
      });
    });
    session.dispatches.forEach((ev, idx) => {
      if (['shock', 'betrayal', 'mortality', 'food', 'conflict', 'treaty'].includes(ev.kind)) {
        items.push({
          key: `ev-${idx}`,
          day: ev.day,
          kind: 'event',
          headline: `ALERT // ${ev.kind.toUpperCase()}`,
          body: ev.text,
          tone: ev.kind === 'betrayal' || ev.kind === 'mortality' ? 'hostile' : 'urgent',
        });
      }
    });
    return items.sort((a, b) => a.day - b.day);
  }, [session]);

  // ------------------------------------------------------------------ SOLO SETUP SCREEN
  if (!session) {
    const playableScenarios = schema.scenarios.filter((s) => s.id !== 'llm_example');
    return (
      <div className="max-w-6xl mx-auto space-y-5">
        <div className="panel p-6 relative overflow-hidden border-amber-500/30">
          <div className="absolute inset-0 bg-gradient-to-r from-amber-500/10 via-transparent to-cyan-500/10 pointer-events-none" />
          <div className="relative flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-2 text-xs font-mono tracking-widest text-amber-400 uppercase mb-1.5">
                <Terminal className="w-3.5 h-3.5" />
                Solo Crisis Console // No Impact Spoilers · AI-Controlled Clock
              </div>
              <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-white">
                Step Onto the Hot Line
              </h1>
              <p className="text-slate-400 mt-1.5 max-w-2xl text-sm">
                Learn the stakes solo before entering a Multiplayer War Room. Actions do{' '}
                <strong className="text-slate-200">not</strong> reveal their impact beforehand — read
                the AI’s dispatches, judge the situation under its leverage countdown, commit your
                order, and live with the fallout.
              </p>
            </div>
            <button
              onClick={launchSolo}
              disabled={busy}
              className="shrink-0 inline-flex items-center gap-2.5 px-6 py-3.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-sm tracking-wide shadow-lg shadow-amber-500/20 transition cursor-pointer disabled:opacity-50"
            >
              <Play className="w-4 h-4 fill-current" />
              {busy ? 'ESTABLISHING LINK...' : 'OPEN CONSOLE LINK'}
            </button>
          </div>
          {error && (
            <div className="mt-4 px-3 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
              {error}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* 1. World */}
          <div className="panel p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-emerald-400">
                <Sliders className="w-4 h-4" />
                1. Scenario / World
              </span>
              <div className="flex rounded-lg bg-slate-900 p-0.5 border border-slate-800 text-[11px]">
                <button
                  onClick={() => setSetupMode('preset')}
                  className={`px-2 py-0.5 rounded font-semibold cursor-pointer ${
                    setupMode === 'preset' ? 'bg-emerald-500 text-slate-950' : 'text-slate-400'
                  }`}
                >
                  Pre-Loaded
                </button>
                <button
                  onClick={() => setSetupMode('custom')}
                  className={`px-2 py-0.5 rounded font-semibold cursor-pointer ${
                    setupMode === 'custom' ? 'bg-emerald-500 text-slate-950' : 'text-slate-400'
                  }`}
                >
                  Custom
                </button>
              </div>
            </div>

            {setupMode === 'preset' ? (
              <div className="space-y-1.5 max-h-[380px] overflow-y-auto pr-1">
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
                <input
                  value={customName}
                  onChange={(e) => setCustomName(e.target.value)}
                  placeholder="Scenario codename"
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-100"
                />
                <SliderRow label="Day-0 AI Control" value={initAiControl} min={0.2} max={0.98} step={0.02} display={fmtPct(initAiControl)} onChange={setInitAiControl} />
                <SliderRow label="Food Stockpile" value={initFoodDays} min={15} max={180} step={5} display={`${initFoodDays}d`} onChange={setInitFoodDays} />
                <SliderRow label="Gov Capacity" value={initGovCap} min={0.1} max={0.95} step={0.05} display={fmtPct(initGovCap)} onChange={setInitGovCap} />
                <SliderRow label="Local Resilience" value={initResilience} min={0} max={0.6} step={0.05} display={fmtPct(initResilience)} onChange={setInitResilience} />
                <SliderRow label="Resistance" value={initResistance} min={0.01} max={0.5} step={0.02} display={fmtPct(initResistance)} onChange={setInitResistance} />
                <SliderRow label="Your Enclave Reserves" value={initEnclave} min={0.2} max={0.95} step={0.05} display={fmtPct(initEnclave)} onChange={setInitEnclave} />
              </div>
            )}
          </div>

          {/* 2. Autonomous AI Model */}
          <div className="panel p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
                <Brain className="w-4 h-4" />
                2. Superhuman AI Model
              </span>
              <span className="inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                <Lock className="w-2.5 h-2.5" /> SEALED
              </span>
            </div>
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
                    <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                      {m.provider === 'offline' ? 'LOCAL' : m.key_configured ? 'API READY' : 'AUTONOMOUS'}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">{m.tagline}</div>
                </button>
              ))}
            </div>
            {selectedModelSpec && selectedModelSpec.provider !== 'offline' && (
              <div className="p-2.5 rounded-lg bg-slate-900/80 border border-slate-800 space-y-1.5">
                <label className="flex items-center justify-between cursor-pointer text-xs">
                  <span className="text-cyan-200 font-semibold">Live {selectedModelSpec.vendor} API</span>
                  <input type="checkbox" checked={useLiveLlm} onChange={(e) => setUseLiveLlm(e.target.checked)} className="accent-cyan-400" />
                </label>
                {useLiveLlm && (
                  <>
                    <input value={customModelId} onChange={(e) => setCustomModelId(e.target.value)} placeholder={`Model (${selectedModelSpec.default_model})`} className="w-full bg-slate-950 border border-slate-700 rounded px-2 py-1 text-[11px] font-mono" />
                    <input value={customBaseUrl} onChange={(e) => setCustomBaseUrl(e.target.value)} placeholder="Optional base URL" className="w-full bg-slate-950 border border-slate-700 rounded px-2 py-1 text-[11px] font-mono" />
                  </>
                )}
              </div>
            )}
          </div>

          {/* 3. Seat, Mandate & Clock Rules */}
          <div className="panel p-4 space-y-3">
            <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-amber-400">
              <Shield className="w-4 h-4" />
              3. Seat, Self-Interest & Clock
            </div>
            <div className="grid grid-cols-3 gap-1.5">
              {[
                ['governments', 'Negotiator'],
                ['corporations', 'Corp CEO'],
                ['resistance', 'Resistance'],
              ].map(([id, label]) => (
                <button
                  key={id}
                  onClick={() => setHumanActor(id)}
                  className={`px-2 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer ${
                    humanActor === id
                      ? 'bg-amber-500/20 border-amber-400/70 text-amber-200'
                      : 'bg-slate-900/50 border-slate-800 text-slate-300'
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
                  className={`w-full text-left p-2 rounded-lg border transition cursor-pointer ${
                    mandate === key
                      ? 'bg-amber-500/15 border-amber-400/60 text-white'
                      : 'bg-slate-900/50 border-slate-800 text-slate-300'
                  }`}
                >
                  <div className="font-semibold text-xs">{preset.label}</div>
                  <div className="text-[10px] text-slate-400">{preset.tagline}</div>
                </button>
              ))}
            </div>
            <SliderRow label="Own Enclave Survival Priority" value={enclavePriority} min={0} max={1} step={0.05} display={fmtPct(enclavePriority)} onChange={setEnclavePriority} />
            <SliderRow label="Care About Outsiders" value={mortalityAversion} min={0} max={16} step={0.5} display={mortalityAversion === 0 ? '0 (Cold)' : mortalityAversion.toFixed(1)} onChange={setMortalityAversion} />
            <div className="grid grid-cols-3 gap-1.5 text-[11px]">
              <label className="flex items-center justify-between p-2 rounded bg-slate-900 border border-slate-800 cursor-pointer">
                <span>AI Clock</span>
                <input type="checkbox" checked={timedMode} onChange={(e) => setTimedMode(e.target.checked)} className="accent-rose-400" />
              </label>
              <label className="flex items-center justify-between p-2 rounded bg-slate-900 border border-slate-800 cursor-pointer">
                <span>Fog</span>
                <input type="checkbox" checked={fogOfWar} onChange={(e) => setFogOfWar(e.target.checked)} className="accent-cyan-400" />
              </label>
              <label className="flex items-center justify-between p-2 rounded bg-slate-900 border border-slate-800 cursor-pointer">
                <span>Shocks</span>
                <input type="checkbox" checked={randomShocks} onChange={(e) => setRandomShocks(e.target.checked)} className="accent-amber-400" />
              </label>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs">
                <option value={120}>120 days</option>
                <option value={180}>180 days</option>
                <option value={365}>365 days</option>
              </select>
              <input type="number" min={0} value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono" />
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ------------------------------------------------------------------ ACTIVE CRISIS CONSOLE
  const fog = session.fog;
  const fm = fog.metrics;
  const urgentClock = timedMode && remainingSec <= 12;
  const warnClock = timedMode && remainingSec > 12 && remainingSec <= 25;

  return (
    <div className="space-y-3">
      {/* TOP CONSOLE STATUS & DYNAMIC AI LEVERAGE CLOCK */}
      <div className="panel px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 bg-[#080d14] border-slate-800">
        <div className="flex flex-wrap items-center gap-3">
          <div className="font-mono">
            <div className="text-[10px] text-slate-400 uppercase tracking-widest">
              SECURE LINE · {session.ai_doctrine.codename} ({session.ai_doctrine.model_family})
            </div>
            <div className="text-sm font-bold text-white tabular">
              DAY {session.day} / {session.total_days} · {session.date}
            </div>
          </div>

          {/* Dynamic AI Leverage Countdown */}
          {!session.finished && (
            <div
              className={`px-3 py-1.5 rounded-lg border font-mono flex items-center gap-2 ${
                !timedMode
                  ? 'bg-slate-900 border-slate-700 text-slate-300'
                  : urgentClock
                    ? 'bg-rose-500/20 border-rose-500 text-rose-200 animate-pulse'
                    : warnClock
                      ? 'bg-amber-500/15 border-amber-500/60 text-amber-200'
                      : 'bg-cyan-500/10 border-cyan-500/40 text-cyan-200'
              }`}
              title={session.deadline.reason}
            >
              <Clock className="w-4 h-4" />
              <div>
                <div className="text-base font-black leading-none tabular">
                  {timedMode ? fmtClock(remainingSec) : 'UNTIMED'}
                </div>
                <div className="text-[9px] opacity-80">
                  AI LEVERAGE {Math.round(session.deadline.ai_leverage * 100)}%
                </div>
              </div>
              <button
                onClick={() => setTimedMode((v) => !v)}
                className="text-[9px] px-1.5 py-0.5 rounded bg-black/40 border border-white/15 hover:border-white/40 ml-1 cursor-pointer"
              >
                {timedMode ? 'PAUSE' : 'RESUME'}
              </button>
            </div>
          )}

          {/* Compact Essential Vitals */}
          <div className="hidden md:flex items-center gap-2 text-xs font-mono">
            <span className="px-2 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300">
              ENCLAVE {fmtPct(session.state.enclave_security)}
            </span>
            <span className="px-2 py-1 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
              FOOD {fm.food_stock_days.obscured ? '~' : ''}{fm.food_stock_days.reported.toFixed(0)}d
            </span>
            <span className="px-2 py-1 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-300">
              INTEL {Math.round(fog.intel_reliability * 100)}%
            </span>
            {session.dual_action_online && (
              <span className="px-2 py-1 rounded bg-rose-500/20 border border-rose-500/50 text-rose-200 flex items-center gap-1">
                <Zap className="w-3 h-3" /> 2x AI
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowReconDrawer((v) => !v)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono text-cyan-300 cursor-pointer"
            title="Toggle Recon Visuals Drawer (Tab)"
          >
            {showReconDrawer ? <PanelRightClose className="w-3.5 h-3.5" /> : <PanelRightOpen className="w-3.5 h-3.5" />}
            Recon [Tab]
          </button>
          <a
            href={`/api/sessions/${session.session_id}/export/report`}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-300"
          >
            <Download className="w-3.5 h-3.5" />
          </a>
          <button
            onClick={() => setSession(null)}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-300 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Exit
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* ENDGAME DEBRIEF */}
      {session.finished && (
        <div className="panel p-4 border-amber-500/50 bg-gradient-to-r from-slate-950 via-amber-950/20 to-slate-950 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-[11px] font-mono uppercase text-amber-400">
              Transmission Ended // AI Doctrine Declassified
            </div>
            <div className="text-xl font-bold text-white">
              Your Fate: {session.negotiator_fate.title} · Global:{' '}
              <span className="text-cyan-300">{String(session.summary.outcome_label)}</span>
            </div>
            <p className="text-xs text-slate-300 mt-1 max-w-2xl">{session.negotiator_fate.verdict}</p>
          </div>
          <div className="flex gap-3 font-mono">
            <div className="px-3 py-1.5 rounded bg-amber-500/15 border border-amber-500/30 text-center">
              <div className="text-[10px] text-amber-300">PERSONAL</div>
              <div className="text-xl font-bold text-amber-200">{session.negotiator_fate.personal_score}/100</div>
            </div>
            <div className="px-3 py-1.5 rounded bg-cyan-500/15 border border-cyan-500/30 text-center">
              <div className="text-[10px] text-cyan-300">GLOBAL</div>
              <div className="text-xl font-bold text-cyan-200">{session.negotiator_fate.global_score}/100</div>
            </div>
          </div>
        </div>
      )}

      {/* MAIN CONSOLE + OPTIONAL RECON VISUALS DRAWER */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* LEFT/MAIN CONSOLE TERMINAL */}
        <div className={`${showReconDrawer ? 'xl:col-span-7' : 'xl:col-span-12'} space-y-3`}>
          {/* Live Terminal Stream */}
          <div className="panel bg-[#05080e] border-slate-800/90 overflow-hidden">
            <div className="px-4 py-2 border-b border-slate-800/90 bg-slate-950 flex items-center justify-between text-[11px] font-mono">
              <span className="text-cyan-400 flex items-center gap-1.5">
                <Radio className="w-3.5 h-3.5 animate-pulse" />
                LIVE TRANSMISSION LOG // SEAT: {session.human_actor.toUpperCase()}
              </span>
              <span className="text-slate-500">{session.deadline.reason}</span>
            </div>

            <div className="p-4 space-y-3 max-h-[380px] overflow-y-auto font-mono text-xs">
              {consoleFeed.map((entry) => (
                <div
                  key={entry.key}
                  className={`p-3 rounded-lg border ${
                    entry.kind === 'ai'
                      ? entry.tone === 'hostile'
                        ? 'bg-rose-950/25 border-rose-500/35 text-rose-100'
                        : entry.tone === 'seductive'
                          ? 'bg-amber-950/20 border-amber-500/35 text-amber-50'
                          : 'bg-cyan-950/20 border-cyan-500/30 text-cyan-50'
                      : entry.kind === 'consequence'
                        ? 'bg-slate-900/90 border-slate-700 text-slate-100'
                        : entry.kind === 'human'
                          ? 'bg-amber-500/10 border-amber-500/25 text-amber-100 ml-6'
                          : 'bg-rose-500/10 border-rose-500/30 text-rose-200'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-[10px] opacity-75 mb-1">
                    <span className="font-bold tracking-wider">&gt; {entry.headline}</span>
                    <span>DAY {entry.day}</span>
                  </div>
                  <p className="leading-relaxed font-sans text-[13px]">{entry.body}</p>
                  {entry.badge && (
                    <div className="mt-1.5 inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/40">
                      <AlertTriangle className="w-3 h-3" /> {entry.badge}
                    </div>
                  )}
                </div>
              ))}
              <div ref={feedEndRef} />
            </div>
          </div>

          {/* Pending AI Deal Offer (if active) */}
          {session.pending_offer && !session.finished && (
            <div className="panel p-3.5 border-amber-500/50 bg-amber-950/15 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono font-bold text-amber-300 flex items-center gap-1.5">
                  <Handshake className="w-4 h-4" />
                  INCOMING PROPOSAL: {session.pending_offer.title}
                </span>
                <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-200">
                  {session.pending_offer.duration_turns} WEEKS
                </span>
              </div>
              <p className="text-xs text-slate-200">{session.pending_offer.pitch}</p>
              <div className="text-[11px] font-mono text-slate-300 flex flex-wrap gap-x-4 gap-y-1">
                <span>AI TERMS: {session.pending_offer.ai_promise}</span>
                <span className="text-amber-300">YOUR OBLIGATION: {session.pending_offer.human_obligation}</span>
              </div>
              <div className="flex gap-2 pt-1">
                {(['accept', 'reject', 'ignore'] as const).map((c) => (
                  <button
                    key={c}
                    onClick={() => setDealResponse(c)}
                    className={`px-3 py-1 rounded text-xs font-mono uppercase border cursor-pointer ${
                      dealResponse === c
                        ? c === 'accept'
                          ? 'bg-amber-500 text-slate-950 border-amber-400 font-bold'
                          : c === 'reject'
                            ? 'bg-rose-500 text-white border-rose-400 font-bold'
                            : 'bg-slate-700 text-white border-slate-500'
                        : 'bg-slate-900 text-slate-400 border-slate-700'
                    }`}
                  >
                    {c === 'accept' ? 'Sign Accord' : c === 'reject' ? 'Reject' : 'Defer'}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* COMMAND DECK — ZERO IMPACT SPOILERS BEFOREHAND! */}
          <div className="panel p-4 bg-[#070b12] border-slate-800 space-y-3">
            <div className="flex items-center justify-between text-[11px] font-mono">
              <span className="text-amber-400 uppercase tracking-wider">
                &gt; SELECT DIRECTIVE [KEYS 1–{session.human_action_menu.length}] · OUTCOMES UNDISCLOSED UNTIL EXECUTION
              </span>
              <span className="text-slate-500">Press Enter to Commit</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {session.human_action_menu.map((act, idx) => {
                const active = selectedAction === act.name;
                return (
                  <button
                    key={act.name}
                    disabled={session.finished}
                    onClick={() => setSelectedAction(act.name)}
                    className={`text-left p-2.5 rounded-lg border transition cursor-pointer ${
                      active
                        ? 'bg-amber-500/20 border-amber-400 text-white shadow shadow-amber-500/15'
                        : 'bg-slate-950/80 border-slate-800 text-slate-300 hover:border-slate-600'
                    } disabled:opacity-40`}
                  >
                    <div className="flex items-center gap-2 font-mono text-xs font-bold">
                      <span className="px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 text-[10px]">
                        {idx + 1}
                      </span>
                      <span className="truncate">{act.name}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1 leading-snug">{act.summary}</div>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-col sm:flex-row gap-2 pt-1">
              <input
                type="text"
                disabled={session.finished}
                value={wireInput}
                onChange={(e) => setWireInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void commitOrder();
                  }
                }}
                placeholder="> Transmit diplomatic message or ultimatum to the AI (optional)..."
                className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs font-mono text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-amber-400"
              />
              <button
                onClick={() => void commitOrder()}
                disabled={busy || session.finished || !selectedAction}
                className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs font-mono uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                <Send className="w-3.5 h-3.5" />
                {busy ? 'EXECUTING...' : 'COMMIT ORDER'}
              </button>
            </div>
          </div>

          {/* Clickable Timeline for Solo Learning & Counterfactual Rewind */}
          <SwimlaneTimeline session={session} onForkAtDay={handleForkAtDay} busy={busy} />
        </div>

        {/* COLLAPSIBLE RECON VISUALS & HUMAN POSTURE DRAWER */}
        {showReconDrawer && (
          <div className="xl:col-span-5 space-y-3">
            <div className="flex rounded-lg bg-slate-900 p-1 border border-slate-800 text-xs font-mono">
              <button
                onClick={() => setReconTab('visuals')}
                className={`flex-1 py-1.5 rounded font-semibold cursor-pointer ${
                  reconTab === 'visuals' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400'
                }`}
              >
                Recon Telemetry
              </button>
              <button
                onClick={() => setReconTab('tune')}
                className={`flex-1 py-1.5 rounded font-semibold cursor-pointer flex items-center justify-center gap-1 ${
                  reconTab === 'tune' ? 'bg-amber-500/20 text-amber-200' : 'text-slate-400'
                }`}
              >
                <Flame className="w-3.5 h-3.5" />
                Human Posture
              </button>
            </div>

            {reconTab === 'visuals' ? (
              <>
                <EnclaveVsWorldBar session={session} />
                <InfrastructureNetworkSVG session={session} />
                <AICoreAndRadarSVG session={session} />
              </>
            ) : (
              <div className="panel p-4 space-y-4">
                <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800 text-[11px] text-slate-400 flex items-start gap-2">
                  <Lock className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                  <span>
                    The AI seat is strictly autonomous and Black Swan events are injected solely by
                    the game engine. Only your own human posture can be tuned here.
                  </span>
                </div>

                <div className="flex items-center justify-between p-2.5 rounded-lg bg-slate-900 border border-slate-800 text-xs">
                  <span className="text-cyan-200 flex items-center gap-1.5">
                    {fog.reveal_truth ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
                    Declassify Intel (Learning Mode)
                  </span>
                  <button
                    onClick={() => handleLiveTune(!fog.reveal_truth)}
                    className="px-2.5 py-1 rounded bg-slate-800 border border-slate-700 font-mono text-[11px] cursor-pointer"
                  >
                    {fog.reveal_truth ? 'ON' : 'OFF'}
                  </button>
                </div>

                <div className="space-y-2.5">
                  <SliderRow label="Own Enclave Survival Priority" value={liveEnclaveWeight} min={0} max={1} step={0.05} display={fmtPct(liveEnclaveWeight)} onChange={setLiveEnclaveWeight} />
                  <SliderRow label="Care for Outsiders (Mortality Aversion)" value={liveMortalityAversion} min={0} max={16} step={0.5} display={liveMortalityAversion === 0 ? '0 (Cold)' : liveMortalityAversion.toFixed(1)} onChange={setLiveMortalityAversion} />
                  <button
                    onClick={() => handleLiveTune()}
                    disabled={busy}
                    className="w-full py-2 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-200 text-xs font-semibold cursor-pointer"
                  >
                    Update Human Posture
                  </button>
                </div>

                <div className="space-y-1.5 pt-2 border-t border-slate-800">
                  <div className="flex items-center justify-between text-[11px] font-mono uppercase">
                    <span className="text-rose-400">Engine Black Swan Director</span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[9px] ${
                        session.random_shocks
                          ? 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                          : 'bg-slate-800 text-slate-400'
                      }`}
                    >
                      {session.random_shocks ? 'ENGINE ACTIVE' : 'DISABLED'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 leading-snug">
                    Black Swan crises (solar storms, leaks, goal drift, perimeter breaches) are
                    triggered unpredictably by the simulation engine—never manually.
                  </p>
                  {session.dispatches.filter((d) => d.kind === 'shock').length > 0 && (
                    <div className="space-y-1 pt-1">
                      {session.dispatches
                        .filter((d) => d.kind === 'shock')
                        .map((ev, idx) => (
                          <div
                            key={idx}
                            className="p-2 rounded bg-rose-950/25 border border-rose-500/30 text-[11px] text-rose-100"
                          >
                            <span className="font-mono text-[10px] text-rose-300 mr-1.5">
                              Day {ev.day}:
                            </span>
                            {ev.text}
                          </div>
                        ))}
                    </div>
                  )}
                </div>

                {session.branches.length > 1 && (
                  <div className="pt-2 border-t border-slate-800 text-xs font-mono text-violet-300 flex items-center gap-1.5">
                    <GitBranch className="w-3.5 h-3.5" />
                    {session.branches.length} timeline branches active
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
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
