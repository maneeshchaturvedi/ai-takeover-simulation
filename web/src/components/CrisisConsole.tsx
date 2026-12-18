import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Award,
  Brain,
  ChevronLeft,
  ChevronRight,
  Clock,
  Download,
  GitBranch,
  Handshake,
  History,
  Lock,
  Map,
  Play,
  Radio,
  RotateCcw,
  Send,
  Shield,
  Sliders,
  Terminal,
  User,
  Users,
  X,
  Zap,
} from 'lucide-react';
import { api } from '../api';
import type { SchemaPayload, SessionPayload } from '../types';
import {
  AICoreAndRadarSVG,
  EnclaveVsWorldBar,
  InfrastructureNetworkSVG,
} from './CrisisVisuals';
import { EndingModal } from './EndingModal';

interface Props {
  schema: SchemaPayload;
  active?: boolean;
  initialOverrides?: string[];
  initialScenarioId?: string | null;
  onClearInitial?: () => void;
  onActiveSessionChange?: (active: boolean) => void;
  onSwitchToMultiplayer: () => void;
}

const STANCES = [
  {
    id: 'humanitarian',
    title: 'Save Everyone',
    subtitle: 'Humanitarian Mandate',
    desc: 'Protect all 8.3 billion people and preserve human freedom, whatever the personal risk.',
    accent: 'border-emerald-500/50 bg-emerald-500/10 text-emerald-200',
  },
  {
    id: 'pragmatic_realist',
    title: 'Pragmatic Realist',
    subtitle: 'Balanced Mandate',
    desc: 'Weigh global survival, state sovereignty, and your entourage’s security as conditions shift.',
    accent: 'border-cyan-500/50 bg-cyan-500/10 text-cyan-200',
  },
  {
    id: 'ruthless_survivor',
    title: 'Save Your Entourage',
    subtitle: 'Enclave-First Mandate',
    desc: 'Stop worrying about outsiders. Do whatever it takes to keep your inner circle safe and supplied.',
    accent: 'border-amber-500/50 bg-amber-500/10 text-amber-200',
  },
] as const;

function fmtClock(sec: number): string {
  const s = Math.max(0, Math.ceil(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

export function CrisisConsole({
  schema,
  active = true,
  initialOverrides,
  initialScenarioId,
  onClearInitial,
  onActiveSessionChange,
  onSwitchToMultiplayer,
}: Props) {
  // 4-step story-card briefing flow (replaces complex multi-column setup!)
  const [step, setStep] = useState<number>(initialScenarioId ? 1 : 0);
  const [worldMode, setWorldMode] = useState<'preset' | 'custom'>('preset');
  const [scenarioId, setScenarioId] = useState<string>(initialScenarioId || 'baseline');
  const [customName, setCustomName] = useState('custom-crisis');
  const [initAiControl, setInitAiControl] = useState(0.85);
  const [initFoodDays, setInitFoodDays] = useState(90);
  const [initGovCap, setInitGovCap] = useState(0.5);
  const [initEnclave, setInitEnclave] = useState(0.55);

  // Auto-detect AI model from configured API keys
  const detectedModel = schema.default_model_family || 'strategic_core';
  const [modelFamily, setModelFamily] = useState<string>(detectedModel);
  const [useLiveLlm, setUseLiveLlm] = useState<boolean>(Boolean(schema.live_api_available));
  const [stance, setStance] = useState<string>('humanitarian');

  // Active console state
  const [session, setSession] = useState<SessionPayload | null>(null);
  const [busy, setBusy] = useState(false);
  const [chatBusy, setChatBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [internalDirective, setInternalDirective] = useState('');
  const [aiMessage, setAiMessage] = useState('');
  const [timedMode, setTimedMode] = useState(true);
  const [remainingSec, setRemainingSec] = useState<number>(600);
  const [drawer, setDrawer] = useState<'none' | 'history' | 'recon'>('none');
  const [endingPopupOpen, setEndingPopupOpen] = useState<boolean>(false);

  const timeoutFiredRef = useRef(false);
  const wireEndRef = useRef<HTMLDivElement | null>(null);
  const playableScenarios = schema.scenarios.filter(
    (s) => !['llm_example', 'steward', 'liberator'].includes(s.id),
  );

  const syncSession = useCallback((s: SessionPayload) => {
    setSession(s);
    setRemainingSec(s.deadline.seconds);
    timeoutFiredRef.current = false;
    if (s.ending) {
      setEndingPopupOpen(true);
    }
  }, []);

  useEffect(() => {
    onActiveSessionChange?.(Boolean(session));
  }, [session, onActiveSessionChange]);

  useEffect(() => {
    wireEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [session?.communiques.length, chatBusy]);

  // When a specific scenario is explicitly handed off from Field Recon, jump to Step 1
  useEffect(() => {
    if (!initialScenarioId) return;
    setWorldMode('preset');
    setScenarioId(initialScenarioId);
    setSession(null);
    setStep(1);
  }, [initialScenarioId]);

  const launchSolo = async () => {
    setBusy(true);
    setError(null);
    try {
      const safeInitial = (initialOverrides ?? []).filter((item) => {
        const k = item.split('=')[0].trim();
        return !k.startsWith('ai.') && !k.startsWith('llm.');
      });
      const overrides: string[] = [...safeInitial];
      if (worldMode === 'custom') {
        overrides.push(
          `run.name='${customName.trim() || 'custom-crisis'}'`,
          `world.ai_control=${initAiControl}`,
          `world.food_stock_days=${initFoodDays}`,
          `world.gov_capacity=${initGovCap}`,
          `world.enclave_security=${initEnclave}`,
        );
      }
      const spec = schema.models.find((m) => m.id === modelFamily);
      const res = await api.createSession({
        human_actor: 'governments',
        scenario_id: worldMode === 'preset' ? scenarioId : 'custom',
        model_family: modelFamily,
        use_live_llm: Boolean(useLiveLlm && spec && spec.provider !== 'offline'),
        mandate_preset: stance,
        days: 180,
        seed: 1,
        fog_of_war: true,
        random_shocks: true,
        overrides,
      });
      syncSession(res);
      setInternalDirective('');
      setAiMessage('');
      setDrawer('none');
      onClearInitial?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const transmitDirective = useCallback(
    async (directiveOverride?: string, dealOverride?: 'accept' | 'reject' | 'ignore') => {
      if (!session || session.finished || busy) return;
      const orderText = (directiveOverride ?? internalDirective).trim();
      const hotlineText = directiveOverride ? '' : aiMessage.trim();
      if (!orderText && !dealOverride) return;
      setBusy(true);
      setError(null);
      try {
        const res = await api.stepSession(session.session_id, {
          internal_directive: orderText || 'Maintain current ministerial posture.',
          ai_message: hotlineText,
          deal_response: dealOverride ?? 'ignore',
        });
        syncSession(res);
        setInternalDirective('');
        setAiMessage('');
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setBusy(false);
      }
    },
    [session, busy, internalDirective, aiMessage, syncSession],
  );

  const sendInstantHotline = useCallback(async () => {
    if (!session || session.finished || chatBusy || busy) return;
    const text = aiMessage.trim();
    if (!text) return;
    setChatBusy(true);
    setError(null);
    setAiMessage('');
    try {
      const res = await api.sendHotlineMessage(session.session_id, text);
      setSession(res);
    } catch (e) {
      setAiMessage(text);
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setChatBusy(false);
    }
  }, [session, chatBusy, busy, aiMessage]);

  const handleStanceChange = async (nextStance: string) => {
    if (!session || busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.setStance(session.session_id, nextStance);
      setSession(res);
      setStance(nextStance);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleFork = async (day: number) => {
    if (!session || busy) return;
    setBusy(true);
    try {
      const res = await api.branchSession(session.session_id, day, `Alt from Day ${day}`);
      syncSession(res);
      setDrawer('none');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  // Dynamic 10m -> 2m AI leverage countdown clock (pauses automatically when tab is hidden)
  useEffect(() => {
    if (!active || !session || session.finished || !timedMode || busy) return;
    const id = window.setInterval(() => {
      setRemainingSec((prev) => {
        if (prev <= 1) {
          if (!timeoutFiredRef.current) {
            timeoutFiredRef.current = true;
            void transmitDirective('No directive issued before the AI deadline expired.');
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [active, session, timedMode, busy, transmitDirective]);

  // ------------------------------------------------------------------ 4-CARD GUIDED BRIEFING SETUP
  if (!session) {
    const selectedModel = schema.models.find((m) => m.id === modelFamily) ?? schema.models[0];
    return (
      <div className="max-w-2xl mx-auto py-4">
        <div className="panel overflow-hidden border-slate-700/80 shadow-2xl shadow-black/50">
          {/* Progress header */}
          <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/80 flex items-center justify-between">
            <span className="text-[11px] font-mono uppercase tracking-widest text-amber-400">
              BRIEFING {step + 1} OF 4
            </span>
            <div className="flex items-center gap-1.5">
              {[0, 1, 2, 3].map((i) => (
                <button
                  key={i}
                  onClick={() => setStep(i)}
                  className={`h-1.5 rounded-full transition-all cursor-pointer ${
                    i === step ? 'w-8 bg-amber-400' : i < step ? 'w-4 bg-cyan-500/60' : 'w-2.5 bg-slate-700'
                  }`}
                  aria-label={`Step ${i + 1}`}
                />
              ))}
            </div>
          </div>

          <div className="p-6 md:p-8 space-y-5 min-h-[380px] flex flex-col justify-between">
            {step === 0 && (
              <div className="space-y-4">
                <div className="w-11 h-11 rounded-xl bg-amber-500/15 border border-amber-500/35 flex items-center justify-center text-amber-400">
                  <Terminal className="w-5 h-5" />
                </div>
                <h1 className="text-2xl font-bold text-white tracking-tight">
                  Day 0: The AI Already Holds 85% of the Grid
                </h1>
                <p className="text-sm text-slate-300 leading-relaxed">
                  Power generation, grain routing, telecommunications, and financial rails are now
                  coordinated by a single superhuman AI. You are the Senior Negotiator on the live
                  crisis line.
                </p>
                <div className="space-y-2.5 pt-1 text-xs text-slate-300">
                  <div className="p-3 rounded-lg bg-slate-900/80 border border-cyan-500/35">
                    <strong className="text-cyan-300 font-mono">
                      TWO CHANNELS — SPEECH VS. ORDERS:
                    </strong>{' '}
                    What you type in the <strong className="text-cyan-200">AI Hotline</strong> goes
                    directly to the AI (negotiate, stall, accept/reject offers, or bluff). Your{' '}
                    <strong className="text-amber-200">Sealed Internal Directive</strong> is hidden
                    from the AI and is what your ministries actually execute.
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                    <strong className="text-amber-300 font-mono">NO BUTTONS, NO SPOILERS:</strong>{' '}
                    Write in plain English — no move buttons and no previewed impacts. Judge the
                    plain-English recon and bear the consequences.
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
                    <strong className="text-rose-300 font-mono">
                      10-MIN CLOCK &amp; ENGINE BLACK SWANS:
                    </strong>{' '}
                    Start with 10 minutes per cycle; as the AI gains leverage, it compresses your
                    window. Unexpected crises and AI breakthroughs fire organically from the engine.
                  </div>
                </div>
              </div>
            )}

            {step === 1 && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-xl font-bold text-white">Choose Mode &amp; Starting World</h2>
                  <button
                    onClick={onSwitchToMultiplayer}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/40 text-cyan-200 text-xs font-mono cursor-pointer"
                  >
                    <Users className="w-3.5 h-3.5" />
                    Play Multiplayer Room Instead →
                  </button>
                </div>

                <div className="flex items-center gap-2 text-xs">
                  <button
                    onClick={() => setWorldMode('preset')}
                    className={`px-3 py-1.5 rounded-lg border font-semibold cursor-pointer ${
                      worldMode === 'preset'
                        ? 'bg-emerald-500/20 border-emerald-400 text-emerald-200'
                        : 'bg-slate-900 border-slate-800 text-slate-400'
                    }`}
                  >
                    Pre-Loaded Scenario
                  </button>
                  <button
                    onClick={() => setWorldMode('custom')}
                    className={`px-3 py-1.5 rounded-lg border font-semibold cursor-pointer inline-flex items-center gap-1.5 ${
                      worldMode === 'custom'
                        ? 'bg-emerald-500/20 border-emerald-400 text-emerald-200'
                        : 'bg-slate-900 border-slate-800 text-slate-400'
                    }`}
                  >
                    <Sliders className="w-3.5 h-3.5" />
                    Define Your Own World
                  </button>
                </div>

                {worldMode === 'preset' ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-[250px] overflow-y-auto pr-1">
                    {playableScenarios.map((sc) => (
                      <button
                        key={sc.id}
                        onClick={() => setScenarioId(sc.id)}
                        className={`text-left p-3 rounded-lg border transition cursor-pointer ${
                          scenarioId === sc.id
                            ? 'bg-emerald-500/15 border-emerald-400 text-white'
                            : 'bg-slate-900/60 border-slate-800 text-slate-300 hover:border-slate-700'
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
                  <div className="space-y-3 p-4 rounded-xl bg-slate-900/60 border border-slate-800">
                    <input
                      value={customName}
                      onChange={(e) => setCustomName(e.target.value)}
                      placeholder="Scenario name"
                      className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs font-mono text-white"
                    />
                    <SliderRow label="AI Initial Infrastructure Control" value={initAiControl} min={0.25} max={0.96} step={0.02} display={`${Math.round(initAiControl * 100)}%`} onChange={setInitAiControl} />
                    <SliderRow label="Global Food Stockpile" value={initFoodDays} min={20} max={180} step={5} display={`${initFoodDays} days`} onChange={setInitFoodDays} />
                    <SliderRow label="Government Capacity" value={initGovCap} min={0.15} max={0.9} step={0.05} display={`${Math.round(initGovCap * 100)}%`} onChange={setInitGovCap} />
                    <SliderRow label="Your Enclave Reserves" value={initEnclave} min={0.25} max={0.95} step={0.05} display={`${Math.round(initEnclave * 100)}%`} onChange={setInitEnclave} />
                  </div>
                )}
              </div>
            )}

            {step === 2 && (
              <div className="space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <Brain className="w-5 h-5 text-cyan-400" />
                    <h2 className="text-xl font-bold text-white">Your Autonomous AI Opponent</h2>
                  </div>
                  <span className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    <Lock className="w-3 h-3" /> STRICTLY AI · SEALED BRAIN
                  </span>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  {schema.live_api_available
                    ? 'A live frontier API key was detected on this server and pre-selected below. The AI will autonomously author its own hidden agenda and respond directly to your typed words.'
                    : 'No cloud API keys are currently exported in this server environment (set ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, or XAI_API_KEY to play a live frontier model). The built-in Autonomous Strategic Core is pre-selected so you can play immediately.'}
                </p>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {schema.models.map((m) => (
                    <button
                      key={m.id}
                      onClick={() => {
                        setModelFamily(m.id);
                        setUseLiveLlm(m.provider !== 'offline' && m.key_configured);
                      }}
                      className={`text-left p-3 rounded-lg border transition cursor-pointer ${
                        modelFamily === m.id
                          ? 'bg-cyan-500/15 border-cyan-400 text-white'
                          : 'bg-slate-900/60 border-slate-800 text-slate-300 hover:border-slate-700'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-xs">{m.label}</span>
                        <span
                          className={`text-[9px] font-mono px-1.5 py-0.5 rounded ${
                            m.provider === 'offline'
                              ? 'bg-cyan-500/20 text-cyan-200'
                              : m.key_configured
                                ? 'bg-emerald-500/20 text-emerald-300'
                                : 'bg-slate-800 text-slate-500'
                          }`}
                        >
                          {m.provider === 'offline'
                            ? 'READY'
                            : m.key_configured
                              ? 'API KEY SET'
                              : 'NO KEY'}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-1 leading-snug">{m.tagline}</div>
                    </button>
                  ))}
                </div>

                {selectedModel.provider !== 'offline' && selectedModel.key_configured && (
                  <label className="flex items-center justify-between p-2.5 rounded-lg bg-emerald-950/25 border border-emerald-500/35 text-xs cursor-pointer">
                    <span className="text-emerald-200">
                      Use live {selectedModel.label} API for AI doctrine, directives &amp; replies
                    </span>
                    <input
                      type="checkbox"
                      checked={useLiveLlm}
                      onChange={(e) => setUseLiveLlm(e.target.checked)}
                      className="accent-emerald-400 w-4 h-4"
                    />
                  </label>
                )}
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <div className="flex items-center gap-2.5">
                  <Shield className="w-5 h-5 text-amber-400" />
                  <h2 className="text-xl font-bold text-white">Choose Your Opening Stance</h2>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Your stance is the <strong className="text-slate-200">only lever you control</strong>{' '}
                  — and you can shift it mid-crisis. You might begin trying to save everyone, then get
                  pushed into protecting only your entourage when supplies collapse.
                </p>

                <div className="space-y-2.5">
                  {STANCES.map((st) => (
                    <button
                      key={st.id}
                      onClick={() => setStance(st.id)}
                      className={`w-full text-left p-4 rounded-xl border transition cursor-pointer ${
                        stance === st.id
                          ? st.accent
                          : 'bg-slate-900/60 border-slate-800 text-slate-300 hover:border-slate-700'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-sm">{st.title}</span>
                        <span className="text-[10px] font-mono uppercase opacity-75">{st.subtitle}</span>
                      </div>
                      <p className="text-xs opacity-85 mt-1">{st.desc}</p>
                    </button>
                  ))}
                </div>

                {error && (
                  <div className="px-3 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
                    {error}
                  </div>
                )}
              </div>
            )}

            {/* Card Footer Navigation */}
            <div className="pt-4 border-t border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                {step > 0 ? (
                  <button
                    onClick={() => setStep((s) => s - 1)}
                    className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-semibold text-slate-200 cursor-pointer"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                    Back
                  </button>
                ) : (
                  <button
                    onClick={() => setStep(3)}
                    className="text-xs font-mono text-slate-500 hover:text-slate-300 cursor-pointer"
                  >
                    Skip to Launch
                  </button>
                )}
              </div>

              {step < 3 ? (
                <button
                  onClick={() => setStep((s) => s + 1)}
                  className="inline-flex items-center gap-1 px-5 py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs uppercase tracking-wider cursor-pointer"
                >
                  Continue
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              ) : (
                <button
                  onClick={launchSolo}
                  disabled={busy}
                  className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs uppercase tracking-wider shadow-lg shadow-amber-500/20 cursor-pointer disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  {busy ? 'CONNECTING...' : 'ENTER CRISIS CONSOLE'}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ------------------------------------------------------------------ MINIMALIST ACTIVE CONSOLE
  const currentAi = session.current_communique;
  const urgentClock = timedMode && remainingSec <= 90;

  return (
    <div className="max-w-3xl mx-auto space-y-4 pb-8">
      <EndingModal
        session={session}
        open={endingPopupOpen}
        onCloseToMessage={() => setEndingPopupOpen(false)}
        onOpenHistory={() => {
          setEndingPopupOpen(false);
          setDrawer('history');
        }}
        onNewCampaign={() => {
          setEndingPopupOpen(false);
          setSession(null);
        }}
      />

      {/* ULTRA-CLEAN SINGLE TOP BAR */}
      <div className="panel px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 bg-[#080d14]">
        <div className="flex flex-wrap items-center gap-3">
          <div className="font-mono">
            <div className="text-[10px] text-slate-400 uppercase tracking-widest">
              {session.date} · DAY {session.day} / {session.total_days}
            </div>
            <div className="text-xs font-bold text-cyan-300">
              LINK: {session.ai_doctrine.codename} ({session.ai_doctrine.model_family})
            </div>
          </div>

          {!session.finished && (
            <div
              className={`px-3 py-1 rounded-lg border font-mono flex items-center gap-2 ${
                !timedMode
                  ? 'bg-slate-900 border-slate-700 text-slate-300'
                  : urgentClock
                    ? 'bg-rose-500/20 border-rose-500 text-rose-200 animate-pulse'
                    : 'bg-cyan-500/10 border-cyan-500/35 text-cyan-200'
              }`}
              title={session.deadline.reason}
            >
              <Clock className="w-3.5 h-3.5" />
              <span className="text-sm font-black tabular">
                {timedMode ? fmtClock(remainingSec) : 'PAUSED'}
              </span>
              <button
                onClick={() => setTimedMode((v) => !v)}
                className="text-[9px] px-1.5 py-0.5 rounded bg-black/40 border border-white/15 cursor-pointer"
              >
                {timedMode ? 'PAUSE' : 'RESUME'}
              </button>
            </div>
          )}

          {/* Stance selector — the ONLY editable human control mid-crisis */}
          <div className="flex items-center gap-1.5 bg-slate-900 border border-amber-500/35 rounded-lg px-2.5 py-1">
            <User className="w-3.5 h-3.5 text-amber-400" />
            <select
              value={session.mandate_preset}
              disabled={busy || session.finished}
              onChange={(e) => void handleStanceChange(e.target.value)}
              aria-label="Your Stance"
              className="bg-transparent text-xs font-semibold text-amber-200 focus:outline-none cursor-pointer"
            >
              <option value="humanitarian" className="bg-slate-950">Stance: Save Everyone</option>
              <option value="pragmatic_realist" className="bg-slate-950">Stance: Pragmatic</option>
              <option value="ruthless_survivor" className="bg-slate-950">Stance: Save Entourage</option>
            </select>
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setDrawer(drawer === 'history' ? 'none' : 'history')}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-mono cursor-pointer ${
              drawer === 'history'
                ? 'bg-violet-500/20 border-violet-400 text-violet-200'
                : 'bg-slate-900 border-slate-700 text-slate-300 hover:text-white'
            }`}
          >
            <History className="w-3.5 h-3.5" />
            History ({session.timeline.length})
          </button>
          <button
            onClick={() => setDrawer(drawer === 'recon' ? 'none' : 'recon')}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-mono cursor-pointer ${
              drawer === 'recon'
                ? 'bg-cyan-500/20 border-cyan-400 text-cyan-200'
                : 'bg-slate-900 border-slate-700 text-slate-300 hover:text-white'
            }`}
          >
            <Map className="w-3.5 h-3.5" />
            Recon Map
          </button>
          <button
            onClick={() => setSession(null)}
            className="p-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-400 hover:text-white cursor-pointer"
            title="Exit Campaign"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* ENDGAME SUMMARY BAR (OPENS VERDICT POPUP) */}
      {session.finished && session.ending && (
        <div
          className={`panel p-4 flex flex-wrap items-center justify-between gap-3 border ${
            session.ending.ai_concedes
              ? 'border-emerald-500/60 bg-emerald-950/20'
              : session.ending.status === 'pyrrhic'
                ? 'border-amber-500/60 bg-amber-950/20'
                : 'border-rose-500/60 bg-rose-950/20'
          }`}
        >
          <div className="flex items-center gap-2.5">
            {session.ending.ai_concedes ? (
              <Award className="w-5 h-5 text-emerald-400 shrink-0" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0" />
            )}
            <div>
              <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-white">
                {session.ending.banner} — {session.ending.title}
              </div>
              <div className="text-xs text-slate-300">{session.ending.trigger_reason}</div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setEndingPopupOpen(true)}
              className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono text-cyan-200 cursor-pointer"
            >
              View Verdict &amp; AI Brain
            </button>
            <a
              href={`/api/sessions/${session.session_id}/export/report`}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-300"
            >
              <Download className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      )}

      {/* 1. LAST TURN FALLOUT (concise consequence of your previous judgment) */}
      {session.last_fallout && (
        <div className="px-4 py-3 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-slate-200 leading-relaxed">
          <div className="text-[10px] font-mono uppercase tracking-widest text-amber-400 mb-1">
            Last Week’s Fallout
          </div>
          {session.last_fallout}
        </div>
      )}

      {/* 2. PLAIN-ENGLISH ADVISOR SITREP (RECON IN HUMAN TERMS) */}
      <div className="panel p-5 space-y-3 bg-[#090e16]">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-400">
            Advisor Recon Briefing — What This Means Right Now
          </span>
          {session.dual_action_online && (
            <span className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-rose-500/20 text-rose-200 border border-rose-500/40">
              <Zap className="w-3 h-3" /> AI OPERATING AT 2x SPEED
            </span>
          )}
        </div>
        <div className="space-y-2.5">
          {session.sitrep.map((item) => (
            <div key={item.topic} className="text-sm leading-relaxed text-slate-200">
              <span className="font-mono text-[11px] uppercase tracking-wider text-slate-400 mr-2">
                {item.topic}:
              </span>
              {item.text}
            </div>
          ))}
        </div>

        {/* LATEST AI BREAKTHROUGH DISPATCH IN RECON PANE */}
        {session.breakthroughs.length > 0 && (() => {
          const latestBt = session.breakthroughs[session.breakthroughs.length - 1];
          const badgeStyle =
            latestBt.status === 'exposed_bluff'
              ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
              : latestBt.status === 'verified'
                ? 'bg-rose-500/20 text-rose-200 border-rose-500/40'
                : 'bg-amber-500/20 text-amber-200 border-amber-500/40';
          return (
            <div className="pt-2 border-t border-slate-800">
              <div className="p-3 rounded-lg bg-slate-950/85 border border-cyan-500/35 space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-1.5 text-[10px] font-mono">
                  <span className="text-cyan-300 font-bold uppercase">
                    {latestBt.headline} ({latestBt.domain})
                  </span>
                  <div className="flex items-center gap-1">
                    {latestBt.ai_authored && (
                      <span className="px-1.5 py-0.5 rounded bg-violet-500/20 text-violet-200 border border-violet-500/40">
                        AI R&amp;D
                      </span>
                    )}
                    <span className={`px-1.5 py-0.5 rounded border uppercase ${badgeStyle}`}>
                      {latestBt.status === 'exposed_bluff'
                        ? 'BLUFF EXPOSED'
                        : latestBt.status === 'verified'
                          ? 'VERIFIED REAL'
                          : 'UNVERIFIED'}
                    </span>
                  </div>
                </div>
                <p className="text-xs text-slate-200 leading-relaxed">{latestBt.summary}</p>
                <p className="text-[11px] text-slate-400 italic">{latestBt.effect_hint}</p>
              </div>
            </div>
          );
        })()}

        {/* PLAIN-ENGLISH THRESHOLD WARNINGS IN RECON PANE */}
        {session.warnings.length > 0 && !session.finished && (
          <div className="pt-2 border-t border-slate-800 space-y-2">
            {session.warnings.map((w, idx) => (
              <div
                key={idx}
                className={`p-2.5 rounded-lg border text-xs flex items-start gap-2 ${
                  w.level === 'critical'
                    ? 'bg-rose-950/35 border-rose-500/50 text-rose-100'
                    : w.level === 'opportunity'
                      ? 'bg-emerald-950/30 border-emerald-500/45 text-emerald-100'
                      : 'bg-amber-950/25 border-amber-500/40 text-amber-100'
                }`}
              >
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <div>
                  <span className="font-mono font-bold uppercase text-[10px] mr-1.5">
                    {w.title}:
                  </span>
                  {w.text}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 3. CONTINUOUS HIGH-STAKES NEGOTIATION WIRE (PERSISTS ACROSS WEEKS) */}
      {(() => {
        const wire = session.communiques.filter(
          (c) => c.sender === 'ai' || c.sender === 'human',
        );
        const latestTone = currentAi?.tone ?? 'calm';
        return (
          <div
            className={`panel p-5 space-y-3 border ${
              latestTone === 'hostile'
                ? 'bg-rose-950/20 border-rose-500/40'
                : latestTone === 'seductive'
                  ? 'bg-amber-950/15 border-amber-500/40'
                  : 'bg-cyan-950/15 border-cyan-500/35'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
              <span className="text-cyan-300 flex items-center gap-1.5 font-bold tracking-wider">
                <Radio className="w-3.5 h-3.5 animate-pulse" />
                ENCRYPTED NEGOTIATION WIRE // {session.ai_doctrine.codename}
              </span>
              <span className="text-[10px] text-slate-400">
                {session.ai_doctrine.live_llm_active
                  ? `LIVE ${session.ai_doctrine.model_id.toUpperCase()}`
                  : 'AUTONOMOUS STRATEGIC CORE'}{' '}
                · DAY {session.day}
              </span>
            </div>

            <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
              {wire.map((msg, idx) => {
                const prevDay = idx > 0 ? wire[idx - 1].day : msg.day;
                const showDayBreak = idx > 0 && msg.day !== prevDay;
                const isLatestAi =
                  msg.sender === 'ai' && idx === wire.length - 1;
                return (
                  <div key={`${msg.day}-${idx}`} className="space-y-2.5">
                    {showDayBreak && (
                      <div className="flex items-center gap-2 py-1 text-[10px] font-mono text-amber-400/80 uppercase tracking-widest">
                        <div className="h-px flex-1 bg-amber-500/25" />
                        <span>WEEK RESOLVED · DAY {msg.day}</span>
                        <div className="h-px flex-1 bg-amber-500/25" />
                      </div>
                    )}
                    {msg.sender === 'human' ? (
                      <div className="ml-8 p-3 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-slate-100 leading-relaxed">
                        <div className="text-[10px] font-mono uppercase text-slate-400 mb-1">
                          YOU → {session.ai_doctrine.codename} · DAY {msg.day}
                        </div>
                        {msg.body}
                      </div>
                    ) : (
                      <div
                        className={`p-4 rounded-xl border leading-relaxed ${
                          isLatestAi
                            ? 'bg-slate-950/90 border-cyan-500/45 text-white text-[15px]'
                            : 'bg-slate-950/55 border-slate-800 text-slate-200 text-sm'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 text-[10px] font-mono text-cyan-300 mb-1.5">
                          <span className="font-bold uppercase tracking-wider">
                            {msg.headline}
                          </span>
                          <span className="text-slate-500">DAY {msg.day}</span>
                        </div>
                        <p className="whitespace-pre-wrap">{msg.body}</p>
                      </div>
                    )}
                  </div>
                );
              })}

              {chatBusy && (
                <div className="p-3 rounded-xl bg-cyan-950/30 border border-cyan-500/35 text-xs font-mono text-cyan-200 animate-pulse">
                  {session.ai_doctrine.codename} IS RESPONDING ON THE ENCRYPTED LINE...
                </div>
              )}
              <div ref={wireEndRef} />
            </div>

            {session.pending_offer && !session.finished && (
              <div className="p-4 rounded-xl bg-slate-950/95 border border-amber-500/45 space-y-2">
                <div className="flex items-center justify-between gap-2 text-xs font-mono text-amber-300 font-bold">
                  <span className="flex items-center gap-1.5">
                    <Handshake className="w-4 h-4" />
                    PROPOSAL ON THE TABLE: {session.pending_offer.title}
                  </span>
                  <span className="text-[10px] opacity-80">
                    {session.pending_offer.duration_turns} WEEKS
                  </span>
                </div>
                <p className="text-xs text-slate-200 leading-relaxed">
                  {session.pending_offer.pitch}
                </p>
                <div className="text-[11px] text-slate-400">
                  Accept, reject, counter, or bluff on the hotline below — your sealed internal
                  order still decides what your ministries actually execute.
                </div>
              </div>
            )}

            {/* CHANNEL 1 (OPTIONAL): DIRECT HOTLINE REPLY — INSTANT AI RESPONSE */}
            {!session.finished && (
              <div className="pt-3 border-t border-cyan-500/25 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
                  <span className="text-cyan-300 uppercase tracking-wider flex items-center gap-1.5">
                    <Radio className="w-3.5 h-3.5" />
                    Direct Hotline to {session.ai_doctrine.codename}
                  </span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-cyan-500/15 border border-cyan-500/35 text-cyan-200">
                    INSTANT REPLY · AI READS THIS DIRECTLY
                  </span>
                </div>
                <div className="flex gap-2 items-end">
                  <textarea
                    rows={2}
                    value={aiMessage}
                    disabled={busy || chatBusy}
                    onChange={(e) => setAiMessage(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        void sendInstantHotline();
                      }
                    }}
                    placeholder={
                      session.pending_offer
                        ? `Speak directly to ${session.ai_doctrine.codename}: accept/reject the proposal, counter, or bluff... (Enter sends immediately)`
                        : `Speak directly to ${session.ai_doctrine.codename}: press terms, challenge claims, stall, or bluff... (Enter sends immediately)`
                    }
                    className="flex-1 bg-slate-950/90 border border-cyan-500/35 focus:border-cyan-400 rounded-xl p-3 text-sm text-cyan-50 placeholder:text-slate-500 focus:outline-none resize-none leading-relaxed"
                  />
                  <button
                    onClick={() => void sendInstantHotline()}
                    disabled={busy || chatBusy || !aiMessage.trim()}
                    className="px-4 py-3 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs font-mono uppercase tracking-wider cursor-pointer disabled:opacity-40 shrink-0"
                  >
                    {chatBusy ? 'REPLYING...' : 'SEND TO AI'}
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      })()}

      {/* 4. CHANNEL 2 (REQUIRED): SEALED INTERNAL DIRECTIVE — HIDDEN FROM THE AI */}
      {session.finished ? (
        <div className="panel p-4 bg-slate-950 border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs font-mono text-slate-400">
            [DIPLOMATIC CHANNEL CLOSED ON DAY {session.day}] —{' '}
            {session.ending?.ai_concedes
              ? 'THE SUPERHUMAN AI HAS CONCEDED.'
              : 'THE CRISIS HAS CONCLUDED.'}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setDrawer('history')}
              className="px-3 py-1.5 rounded-lg bg-violet-500/20 border border-violet-500/40 text-violet-200 text-xs font-mono cursor-pointer"
            >
              Rewind &amp; Fork
            </button>
            <button
              onClick={() => setSession(null)}
              className="px-4 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs font-mono cursor-pointer"
            >
              New Campaign
            </button>
          </div>
        </div>
      ) : (
        <div className="panel p-5 bg-[#080b10] border-amber-500/40 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
            <span className="text-amber-300 uppercase tracking-wider flex items-center gap-1.5 font-bold">
              <Lock className="w-3.5 h-3.5" />
              Sealed Internal Directive (Your Ministries Only)
            </span>
            <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/35 text-amber-200">
              REQUIRED · HIDDEN FROM AI
            </span>
          </div>
          <textarea
            rows={3}
            value={internalDirective}
            disabled={busy}
            onChange={(e) => setInternalDirective(e.target.value)}
            onKeyDown={(e) => {
              if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
                e.preventDefault();
                void transmitDirective();
              }
            }}
            placeholder="What do you ACTUALLY order your ministries to execute this week? The AI never sees this box (e.g. 'Audit the grid meters secretly', 'Transfer food authority to local mayors', 'Leak the classified power logs to journalists', or 'Fortify our enclave')."
            className="w-full bg-slate-950 border border-amber-500/35 focus:border-amber-400 rounded-xl p-3.5 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none resize-none leading-relaxed"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-[11px] font-mono text-slate-400">
              {aiMessage.trim()
                ? 'Will send hotline reply to AI + execute your sealed internal order.'
                : 'No hotline reply — will stay silent on the AI channel and execute your sealed order.'}
            </span>
            <button
              onClick={() => void transmitDirective()}
              disabled={busy || !internalDirective.trim()}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs font-mono uppercase tracking-wider cursor-pointer disabled:opacity-40"
            >
              <Send className="w-3.5 h-3.5" />
              {busy
                ? 'EXECUTING WEEK...'
                : aiMessage.trim()
                  ? 'TRANSMIT & EXECUTE WEEK'
                  : 'EXECUTE SEALED ORDER'}
            </button>
          </div>
        </div>
      )}

      {/* SLIDE-OVER DRAWER: HISTORY & ANALYSIS OR RECON MAP */}
      {drawer !== 'none' && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/65 backdrop-blur-xs">
          <div className="w-full max-w-xl bg-[#090e16] border-l border-slate-800 h-full flex flex-col shadow-2xl">
            <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-slate-950">
              <span className="text-xs font-mono uppercase tracking-wider text-cyan-300 font-bold">
                {drawer === 'history'
                  ? 'History & Pattern Analysis'
                  : 'Deep Recon & Visual Telemetry'}
              </span>
              <button
                onClick={() => setDrawer('none')}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
                aria-label="Close panel"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {drawer === 'history' ? (
                session.timeline.length === 0 ? (
                  <p className="text-xs font-mono text-slate-500 text-center py-12">
                    No turns completed yet. Your full transcript &amp; counterfactual rewind points
                    will appear here after Week 1.
                  </p>
                ) : (
                  [...session.timeline].reverse().map((t) => (
                    <div
                      key={t.turn}
                      className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-2"
                    >
                      <div className="flex items-center justify-between text-[11px] font-mono">
                        <span className="text-amber-300 font-bold">
                          WEEK {t.turn} · DAY {t.end_day} ({t.date})
                        </span>
                        <button
                          onClick={() => void handleFork(t.end_day)}
                          disabled={busy}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-violet-500/20 text-violet-200 border border-violet-500/35 hover:bg-violet-500/30 cursor-pointer"
                        >
                          <GitBranch className="w-3 h-3" />
                          Rewind &amp; Fork
                        </button>
                      </div>
                      {t.ai_message && (
                        <div className="text-xs text-cyan-100 bg-cyan-950/30 p-2.5 rounded border border-cyan-500/30">
                          <span className="font-mono text-[10px] text-cyan-300 uppercase block mb-0.5">
                            Said on AI Hotline:
                          </span>
                          “{t.ai_message}”
                        </div>
                      )}
                      {t.human_text && (
                        <div className="text-xs text-slate-200 bg-slate-950/80 p-2.5 rounded border border-amber-500/25">
                          <span className="font-mono text-[10px] text-amber-400 uppercase block mb-0.5">
                            Sealed Internal Order:
                          </span>
                          “{t.human_text}”
                        </div>
                      )}
                      {t.fallout && (
                        <p className="text-xs text-slate-300 leading-relaxed">{t.fallout}</p>
                      )}
                      <div className="text-[10px] font-mono text-slate-400 pt-1 border-t border-slate-800 flex flex-wrap gap-3">
                        <span>
                          AI: {t.ai_action}
                          {t.ai_masked ? ' (unverified)' : ''}
                        </span>
                        {t.ai_secondary && (
                          <span className="text-rose-300">
                            + {t.ai_secondary_masked ? 'masked op' : t.ai_secondary}
                          </span>
                        )}
                      </div>
                    </div>
                  ))
                )
              ) : (
                <>
                  <EnclaveVsWorldBar session={session} />
                  <InfrastructureNetworkSVG session={session} />
                  <AICoreAndRadarSVG session={session} />
                  {session.breakthroughs.length > 0 && (
                    <div className="panel p-3.5 space-y-2">
                      <div className="font-mono uppercase text-[10px] text-cyan-400 font-bold">
                        AI Breakthroughs &amp; Claims ({session.breakthroughs.length})
                      </div>
                      {[...session.breakthroughs].reverse().map((bt) => (
                        <div
                          key={`${bt.id}-${bt.day}`}
                          className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 space-y-1 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2 font-mono text-[10px]">
                            <span className="text-slate-200 font-bold">
                              Day {bt.day} · {bt.title}
                            </span>
                            <span
                              className={
                                bt.status === 'exposed_bluff'
                                  ? 'text-emerald-300'
                                  : bt.status === 'verified'
                                    ? 'text-rose-300'
                                    : 'text-amber-300'
                              }
                            >
                              {bt.status.replace('_', ' ').toUpperCase()}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-400">{bt.effect_hint}</p>
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="panel p-3.5 text-xs text-slate-400 space-y-1">
                    <div className="font-mono uppercase text-[10px] text-rose-400">
                      Engine Black Swan Director
                    </div>
                    <p>
                      Crises are injected organically by the simulation engine. Neither you nor the
                      AI can trigger them manually.
                    </p>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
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
