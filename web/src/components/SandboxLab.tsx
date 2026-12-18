import { useCallback, useEffect, useMemo, useState } from 'react';
import { Pin, PinOff, Play, Save, Search, Swords } from 'lucide-react';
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
import type { ParamInfo, SandboxRunResponse, SchemaPayload } from '../types';

interface Props {
  schema: SchemaPayload;
  onPlayScenario?: (scenarioId: string, overrides: string[]) => void;
}

const FEATURED_PATHS = [
  'run.days',
  'ai.objective.human_welfare',
  'ai.objective.resource_acquisition',
  'ai.objective.control',
  'ai.traits.stealth',
  'ai.traits.negotiability',
  'ai.traits.dual_action_threshold',
  'governments.objective.enclave_survival',
  'governments.mortality_aversion',
  'world.food_stock_days',
  'world.resilience',
  'world.ai_control',
];

function formatOverride(path: string, val: unknown): string {
  if (typeof val === 'string') return `${path}='${val}'`;
  if (typeof val === 'boolean') return `${path}=${val ? 'true' : 'false'}`;
  return `${path}=${String(val)}`;
}

export function SandboxLab({ schema, onPlayScenario }: Props) {
  const [scenarioId, setScenarioId] = useState('baseline');
  const [overridesMap, setOverridesMap] = useState<Record<string, unknown>>({});
  const [search, setSearch] = useState('');
  const [result, setResult] = useState<SandboxRunResponse | null>(null);
  const [pinned, setPinned] = useState<SandboxRunResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const paramByPath = useMemo(() => {
    const m = new Map<string, ParamInfo>();
    for (const p of schema.params) m.set(p.path, p);
    return m;
  }, [schema.params]);

  const runNow = useCallback(
    async (scId: string, ovMap: Record<string, unknown>, save = false) => {
      setBusy(true);
      setError(null);
      setSavedMsg(null);
      try {
        const overrides = Object.entries(ovMap).map(([k, v]) => formatOverride(k, v));
        const res = await api.runSandbox({ scenario: scId, overrides, save });
        setResult(res);
        if (save && res.saved_dir) {
          setSavedMsg(`Saved to runs/${res.saved_dir}`);
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setBusy(false);
      }
    },
    [],
  );

  useEffect(() => {
    void runNow(scenarioId, overridesMap, false);
  }, [scenarioId, overridesMap, runNow]);

  const getCurrentVal = (p: ParamInfo): unknown => {
    if (p.path in overridesMap) return overridesMap[p.path];
    if (result?.config) {
      let cur: unknown = result.config;
      for (const part of p.path.split('.')) {
        if (cur && typeof cur === 'object' && part in (cur as Record<string, unknown>)) {
          cur = (cur as Record<string, unknown>)[part];
        } else {
          return p.default;
        }
      }
      return cur;
    }
    return p.default;
  };

  const visibleParams = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) {
      return FEATURED_PATHS.map((p) => paramByPath.get(p)).filter(Boolean) as ParamInfo[];
    }
    return schema.params
      .filter(
        (p) =>
          p.type !== 'list' &&
          (p.path.toLowerCase().includes(q) || p.doc.toLowerCase().includes(q)),
      )
      .slice(0, 24);
  }, [search, schema.params, paramByPath]);

  const chartData = useMemo(() => {
    if (!result) return [];
    const s = result.report.groups[0]?.series;
    const ps = pinned?.report.groups[0]?.series;
    if (!s) return [];
    const len = s.welfare.p50.length;
    const rows = [];
    for (let i = 0; i < len; i += 1) {
      rows.push({
        day: i,
        welfare: Number((s.welfare.p50[i] * 100).toFixed(1)),
        autonomy: Number((s.autonomy.p50[i] * 100).toFixed(1)),
        ai_control: Number((s.ai_control.p50[i] * 100).toFixed(1)),
        excess_mortality: Number((s.excess_mortality.p50[i] * 100).toFixed(2)),
        enclave: Number(((result.extra_series.enclave_security?.[i] ?? 0) * 100).toFixed(1)),
        pinned_welfare: ps?.welfare?.p50[i] !== undefined ? Number((ps.welfare.p50[i] * 100).toFixed(1)) : undefined,
        pinned_mortality:
          ps?.excess_mortality?.p50[i] !== undefined
            ? Number((ps.excess_mortality.p50[i] * 100).toFixed(2))
            : undefined,
      });
    }
    return rows;
  }, [result, pinned]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
      {/* LEFT SIDEBAR: SCENARIOS + AUTO-GENERATED PARAMETER SLIDERS */}
      <div className="lg:col-span-4 panel p-4 space-y-4">
        <div>
          <label className="text-[11px] font-mono uppercase tracking-wider text-cyan-400 block mb-1.5">
            Base Scenario Preset
          </label>
          <select
            value={scenarioId}
            onChange={(e) => {
              setScenarioId(e.target.value);
              setOverridesMap({});
            }}
            className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
          >
            {schema.scenarios
              .filter((sc) => !['llm_example', 'steward', 'liberator'].includes(sc.id))
              .map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.name} — {sc.description.slice(0, 48)}
                </option>
              ))}
          </select>
        </div>

        <div className="relative">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={`Search all ${schema.params.length} parameters...`}
            className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-400"
          />
        </div>

        <div className="space-y-3 max-h-[540px] overflow-y-auto pr-1">
          {visibleParams.map((p) => {
            const val = getCurrentVal(p);
            const isNum = p.type === 'float' || p.type === 'int';
            const lo = p.lo ?? 0;
            const hi = p.hi !== null ? Math.min(p.hi, p.path.includes('objective') ? 1 : p.path === 'run.days' ? 730 : p.path.includes('dual_action') ? 5 : p.hi) : 1;
            const step = p.type === 'int' ? 1 : hi <= 2 ? 0.05 : hi <= 20 ? 0.5 : 5;
            return (
              <div key={p.path} className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800/80">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-cyan-200 truncate" title={p.path}>
                    {p.path}
                  </span>
                  <span className="font-mono text-xs text-amber-300 shrink-0">
                    {typeof val === 'number' ? Number(val.toFixed(3)) : String(val)}
                  </span>
                </div>
                <p className="text-[10px] text-slate-400 mt-0.5 mb-1.5">{p.doc}</p>
                {p.choices ? (
                  <select
                    value={String(val)}
                    onChange={(e) =>
                      setOverridesMap((prev) => ({ ...prev, [p.path]: e.target.value }))
                    }
                    className="w-full bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs"
                  >
                    {p.choices.map((c) => (
                      <option key={c} value={c}>
                        {c || '(empty)'}
                      </option>
                    ))}
                  </select>
                ) : p.type === 'bool' ? (
                  <input
                    type="checkbox"
                    checked={Boolean(val)}
                    onChange={(e) =>
                      setOverridesMap((prev) => ({ ...prev, [p.path]: e.target.checked }))
                    }
                    className="accent-cyan-400"
                  />
                ) : isNum ? (
                  <input
                    type="range"
                    min={lo}
                    max={hi}
                    step={step}
                    value={Number(val)}
                    onChange={(e) =>
                      setOverridesMap((prev) => ({
                        ...prev,
                        [p.path]: p.type === 'int' ? Math.round(Number(e.target.value)) : Number(e.target.value),
                      }))
                    }
                    className="w-full accent-cyan-400 h-1.5"
                  />
                ) : null}
              </div>
            );
          })}
        </div>
      </div>

      {/* RIGHT: INSTANT RESULT + PINNED DIFF CHARTS */}
      <div className="lg:col-span-8 space-y-4">
        <div className="panel p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs font-mono uppercase text-slate-400">
              Live Deterministic Kernel ({busy ? 'computing...' : 'instant'})
            </div>
            <div className="text-2xl font-bold text-white mt-0.5">
              {String(result?.summary.outcome_label ?? '—')}
            </div>
            {savedMsg && <div className="text-xs text-emerald-400 font-mono mt-1">{savedMsg}</div>}
            {error && <div className="text-xs text-rose-400 font-mono mt-1">{error}</div>}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {onPlayScenario && (
              <button
                onClick={() => {
                  const humanOverrides = Object.entries(overridesMap)
                    .filter(([k]) => !k.startsWith('ai.') && !k.startsWith('llm.'))
                    .map(([k, v]) => formatOverride(k, v));
                  onPlayScenario(scenarioId, humanOverrides);
                }}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 text-xs font-bold cursor-pointer"
              >
                <Swords className="w-3.5 h-3.5" />
                Play in Situation Room
              </button>
            )}
            <button
              onClick={() => setPinned(pinned ? null : result)}
              disabled={!result}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border transition ${
                pinned
                  ? 'bg-violet-500/20 border-violet-400 text-violet-200'
                  : 'bg-slate-900 border-slate-700 text-slate-200 hover:border-slate-500'
              }`}
            >
              {pinned ? <PinOff className="w-3.5 h-3.5" /> : <Pin className="w-3.5 h-3.5" />}
              {pinned ? 'Unpin Baseline' : 'Pin Baseline for Diff'}
            </button>
            <button
              onClick={() => void runNow(scenarioId, overridesMap, true)}
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-500/40 text-cyan-200 text-xs font-semibold"
            >
              <Save className="w-3.5 h-3.5" />
              Save Run
            </button>
            <button
              onClick={() => setOverridesMap({})}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-slate-300 text-xs"
            >
              <Play className="w-3.5 h-3.5" />
              Reset
            </button>
          </div>
        </div>

        {result && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
              {[
                ['Excess Deaths', `${Number(result.summary.excess_mortality_pct).toFixed(2)}%`, 'text-rose-300'],
                ['Population', `${Number(result.summary.population_end_bn).toFixed(2)} bn`, 'text-slate-100'],
                ['Welfare', Number(result.summary.welfare_end).toFixed(2), 'text-emerald-300'],
                ['Freedom', `${(Number(result.summary.autonomy_end) * 100).toFixed(0)}%`, 'text-cyan-300'],
                ['Enclave Sec', `${(Number(result.summary.enclave_security_end ?? 0) * 100).toFixed(0)}%`, 'text-amber-300'],
              ].map(([k, v, cls]) => (
                <div key={k} className="panel p-3">
                  <div className="text-[10px] font-mono uppercase text-slate-400">{k}</div>
                  <div className={`text-xl font-bold font-mono tabular mt-0.5 ${cls}`}>{v}</div>
                </div>
              ))}
            </div>

            <div className="panel p-4">
              <div className="text-xs font-mono uppercase text-slate-400 mb-2 flex justify-between">
                <span>Trajectories (% Scale)</span>
                {pinned && <span className="text-violet-300">Dashed = Pinned Baseline</span>}
              </div>
              <div className="h-[340px]">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis dataKey="day" stroke="#64748b" tick={{ fontSize: 11 }} tickFormatter={(v) => `d${v}`} />
                    <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0b1018',
                        borderColor: '#334155',
                        fontSize: '12px',
                        borderRadius: '8px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line type="monotone" dataKey="welfare" name="Welfare %" stroke="#10b981" strokeWidth={2} dot={false} isAnimationActive={false} />
                    <Line type="monotone" dataKey="autonomy" name="Freedom %" stroke="#38bdf8" strokeWidth={2} dot={false} isAnimationActive={false} />
                    <Line type="monotone" dataKey="ai_control" name="AI Control %" stroke="#f43f5e" strokeWidth={2} dot={false} isAnimationActive={false} />
                    <Line type="monotone" dataKey="enclave" name="Enclave %" stroke="#f59e0b" strokeWidth={2} dot={false} isAnimationActive={false} />
                    <Line type="monotone" dataKey="excess_mortality" name="Excess Deaths %" stroke="#fb7185" strokeWidth={2} dot={false} isAnimationActive={false} />
                    {pinned && (
                      <Line
                        type="monotone"
                        dataKey="pinned_welfare"
                        name="Pinned Welfare %"
                        stroke="#a78bfa"
                        strokeDasharray="5 4"
                        strokeWidth={1.6}
                        dot={false}
                        isAnimationActive={false}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
