import { useEffect, useState } from 'react';
import { Archive, ExternalLink, RefreshCw } from 'lucide-react';
import { api } from '../api';
import type { SavedRunItem } from '../types';

export function RunArchive() {
  const [runs, setRuns] = useState<SavedRunItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      setRuns(await api.listRuns());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="panel p-4 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
          <Archive className="w-4 h-4" />
          Saved Runs Archive (runs/)
        </div>
        <button
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-300 hover:text-white"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {runs.length === 0 ? (
        <div className="text-sm text-slate-400 py-8 text-center">
          No saved runs yet. Save a run from the Sandbox Lab or run{' '}
          <code className="font-mono text-cyan-300">takeover-sim run</code> from the CLI.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {runs.map((r) => (
            <div
              key={r.id}
              className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800 flex flex-col justify-between gap-2"
            >
              <div>
                <div className="font-mono text-xs text-cyan-300 truncate">{r.id}</div>
                <div className="text-base font-bold text-white mt-0.5">
                  {String(r.summary.outcome_label ?? 'Batch / Sweep Report')}
                </div>
                {typeof r.summary.excess_mortality_pct === 'number' && (
                  <div className="text-xs font-mono text-slate-400 mt-1 space-x-3 tabular">
                    <span>Deaths: {r.summary.excess_mortality_pct.toFixed(2)}%</span>
                    <span>Days: {String(r.summary.days ?? '—')}</span>
                  </div>
                )}
              </div>
              {r.has_report && (
                <a
                  href={`/api/runs/${encodeURIComponent(r.id)}/report`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center justify-center gap-1.5 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/30 text-cyan-200 text-xs font-semibold"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  Open Standalone HTML Report
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
