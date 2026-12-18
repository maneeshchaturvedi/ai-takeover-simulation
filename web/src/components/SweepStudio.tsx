import { useEffect, useMemo, useRef, useState } from 'react';
import { Grid3X3, Play, Swords } from 'lucide-react';
import { api } from '../api';
import type { SchemaPayload, SweepGroup, SweepReportData } from '../types';

interface Props {
  schema: SchemaPayload;
  onLaunchWargame: (overrides: string[]) => void;
}

const HEAT_BG: Record<string, string> = {
  collapse: 'bg-rose-600/75 text-white border-rose-400/50',
  mass_casualties: 'bg-rose-500/50 text-rose-50 border-rose-400/40',
  open_conflict: 'bg-orange-500/45 text-orange-50 border-orange-400/40',
  immiseration: 'bg-amber-600/45 text-amber-50 border-amber-400/40',
  gilded_cage: 'bg-amber-500/25 text-amber-100 border-amber-400/30',
  uneasy_coexistence: 'bg-slate-700/60 text-slate-100 border-slate-500/40',
  stewardship: 'bg-cyan-500/35 text-cyan-50 border-cyan-400/40',
  human_recovery: 'bg-emerald-500/40 text-emerald-50 border-emerald-400/40',
};

function dominantOutcome(outcomes: Record<string, number>): string {
  let best = 'uneasy_coexistence';
  let bestN = -1;
  for (const [k, n] of Object.entries(outcomes)) {
    if (n > bestN) {
      bestN = n;
      best = k;
    }
  }
  return best;
}

export function SweepStudio({ schema, onLaunchWargame }: Props) {
  const [scenarioId, setScenarioId] = useState('baseline');
  const [paramX, setParamX] = useState('ai.objective.resource_acquisition');
  const [rangeX, setRangeX] = useState('0:0.9:5');
  const [paramY, setParamY] = useState('ai.traits.negotiability');
  const [rangeY, setRangeY] = useState('0,0.5,1');
  const [seeds, setSeeds] = useState(4);
  const [days, setDays] = useState(180);

  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<{ done: number; total: number }>({ done: 0, total: 0 });
  const [data, setData] = useState<SweepReportData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const closeRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => closeRef.current?.();
  }, []);

  const numericParams = useMemo(
    () => schema.params.filter((p) => p.type === 'float' || p.type === 'int'),
    [schema.params],
  );

  const runSweep = async () => {
    closeRef.current?.();
    setRunning(true);
    setError(null);
    setData(null);
    try {
      const vary = [`${paramX}=${rangeX}`];
      if (paramY.trim() && rangeY.trim()) {
        vary.push(`${paramY}=${rangeY}`);
      }
      const { job_id, total } = await api.startSweep({
        scenario: scenarioId,
        overrides: [`run.days=${days}`],
        vary,
        seeds,
      });
      setProgress({ done: 0, total });
      closeRef.current = api.streamSweep(
        job_id,
        (done, tot) => setProgress({ done, total: tot }),
        (res) => {
          setData(res);
          setRunning(false);
        },
        (msg) => {
          setError(msg);
          setRunning(false);
        },
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setRunning(false);
    }
  };

  // Organize 2D grid if 2 params were swept
  const grid = useMemo(() => {
    if (!data || data.sweep.params.length !== 2) return null;
    const [p0, p1] = data.sweep.params;
    const rows: string[] = [];
    const cols: string[] = [];
    const lookup = new Map<string, SweepGroup>();
    for (const g of data.groups) {
      const r = String(g.params[p0]);
      const c = String(g.params[p1]);
      if (!rows.includes(r)) rows.push(r);
      if (!cols.includes(c)) cols.push(c);
      lookup.set(`${r}||${c}`, g);
    }
    return { p0, p1, rows, cols, lookup };
  }, [data]);

  const handleCellLaunch = (g: SweepGroup) => {
    const ov = Object.entries(g.params).map(([k, v]) => `${k}=${v}`);
    onLaunchWargame(ov);
  };

  return (
    <div className="space-y-4">
      <div className="panel p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
            <Grid3X3 className="w-4 h-4" />
            Phase-Transition Parameter Sweep Studio
          </div>
          <button
            onClick={runSweep}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-cyan-500 to-sky-500 hover:from-cyan-400 hover:to-sky-400 text-slate-950 font-bold text-xs uppercase tracking-wide disabled:opacity-50 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            {running ? `Running (${progress.done}/${progress.total})...` : 'Run Sweep'}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-6 gap-3">
          <div>
            <label className="text-[11px] text-slate-400 block mb-1">Base Scenario</label>
            <select
              value={scenarioId}
              onChange={(e) => setScenarioId(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs"
            >
              {schema.scenarios
                .filter((s) => !['llm_example', 'steward', 'liberator'].includes(s.id))
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="text-[11px] text-slate-400 block mb-1">Axis 1 Parameter + Range</label>
            <div className="flex gap-1.5">
              <select
                value={paramX}
                onChange={(e) => setParamX(e.target.value)}
                className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono"
              >
                {numericParams.map((p) => (
                  <option key={p.path} value={p.path}>
                    {p.path}
                  </option>
                ))}
              </select>
              <input
                value={rangeX}
                onChange={(e) => setRangeX(e.target.value)}
                placeholder="0:0.9:5"
                className="w-24 bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono"
              />
            </div>
          </div>

          <div className="md:col-span-2">
            <label className="text-[11px] text-slate-400 block mb-1">Axis 2 Parameter + Values</label>
            <div className="flex gap-1.5">
              <select
                value={paramY}
                onChange={(e) => setParamY(e.target.value)}
                className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono"
              >
                <option value="">(1D sweep only)</option>
                {numericParams.map((p) => (
                  <option key={p.path} value={p.path}>
                    {p.path}
                  </option>
                ))}
              </select>
              <input
                value={rangeY}
                onChange={(e) => setRangeY(e.target.value)}
                placeholder="0,0.5,1"
                className="w-24 bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1.5">
            <div>
              <label className="text-[11px] text-slate-400 block mb-1">Seeds</label>
              <input
                type="number"
                min={1}
                max={30}
                value={seeds}
                onChange={(e) => setSeeds(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400 block mb-1">Days</label>
              <input
                type="number"
                min={30}
                max={730}
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-xs font-mono"
              />
            </div>
          </div>
        </div>

        {running && progress.total > 0 && (
          <div className="w-full h-2 bg-slate-900 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-cyan-400 to-amber-400 transition-all"
              style={{ width: `${(progress.done / progress.total) * 100}%` }}
            />
          </div>
        )}
        {error && (
          <div className="px-3 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
            {error}
          </div>
        )}
      </div>

      {/* 2D HEATMAP OR 1D TABLE */}
      {data && (
        <div className="panel p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-white">{data.title}</h2>
              <p className="text-xs text-slate-400">
                {data.subtitle} — Click any cell to play a Crisis Wargame from those exact parameters.
              </p>
            </div>
          </div>

          {grid ? (
            <div className="overflow-x-auto">
              <table className="w-full border-separate border-spacing-1.5 text-xs">
                <thead>
                  <tr>
                    <th className="text-right font-mono text-slate-400 px-2 py-1">
                      {grid.p0} \ {grid.p1}
                    </th>
                    {grid.cols.map((c) => (
                      <th key={c} className="font-mono text-cyan-300 px-2 py-1 text-center">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {grid.rows.map((r) => (
                    <tr key={r}>
                      <th className="text-right font-mono text-amber-300 px-2 py-1 whitespace-nowrap">
                        {r}
                      </th>
                      {grid.cols.map((c) => {
                        const cell = grid.lookup.get(`${r}||${c}`);
                        if (!cell) return <td key={c} />;
                        const dom = dominantOutcome(cell.outcomes);
                        const label = data.outcomes[dom]?.label ?? dom;
                        const deaths = cell.stats.excess_mortality_pct?.p50 ?? 0;
                        return (
                          <td key={c}>
                            <button
                              onClick={() => handleCellLaunch(cell)}
                              className={`w-full p-2.5 rounded-lg border text-center transition hover:scale-[1.02] cursor-pointer ${
                                HEAT_BG[dom] ?? 'bg-slate-800 text-slate-200 border-slate-600'
                              }`}
                            >
                              <div className="font-semibold text-xs leading-tight">{label}</div>
                              <div className="font-mono text-[11px] opacity-90 mt-0.5 tabular">
                                {deaths.toFixed(2)}% deaths
                              </div>
                              <div className="inline-flex items-center gap-1 text-[9px] font-mono uppercase opacity-75 mt-1">
                                <Swords className="w-2.5 h-2.5" /> Play Cell
                              </div>
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {data.groups.map((g) => {
                const dom = dominantOutcome(g.outcomes);
                const deaths = g.stats.excess_mortality_pct?.p50 ?? 0;
                return (
                  <button
                    key={g.label}
                    onClick={() => handleCellLaunch(g)}
                    className={`p-3 rounded-lg border text-left transition hover:scale-[1.01] cursor-pointer ${
                      HEAT_BG[dom] ?? 'bg-slate-800 border-slate-700'
                    }`}
                  >
                    <div className="font-mono text-xs opacity-85">{g.label}</div>
                    <div className="text-sm font-bold mt-0.5">{data.outcomes[dom]?.label ?? dom}</div>
                    <div className="text-xs font-mono mt-1 tabular">
                      Median excess deaths: {deaths.toFixed(2)}%
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
