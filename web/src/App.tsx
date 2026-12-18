import { useEffect, useState } from 'react';
import { Archive, Cpu, Grid3X3, HelpCircle, ShieldAlert, Sliders } from 'lucide-react';
import { api } from './api';
import { GuidedTour } from './components/GuidedTour';
import { RunArchive } from './components/RunArchive';
import { SandboxLab } from './components/SandboxLab';
import { SituationRoom } from './components/SituationRoom';
import { SweepStudio } from './components/SweepStudio';
import type { SchemaPayload } from './types';

type Tab = 'wargame' | 'sandbox' | 'sweep' | 'archive';

const TOUR_STORAGE_KEY = 'takeover_sim_tour_seen_v1';

export default function App() {
  const [schema, setSchema] = useState<SchemaPayload | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>('wargame');
  const [handoffOverrides, setHandoffOverrides] = useState<string[]>([]);
  const [handoffScenarioId, setHandoffScenarioId] = useState<string | null>(null);
  const [tourOpen, setTourOpen] = useState<boolean>(() => {
    try {
      return !window.localStorage.getItem(TOUR_STORAGE_KEY);
    } catch {
      return true;
    }
  });

  const closeTour = () => {
    setTourOpen(false);
    try {
      window.localStorage.setItem(TOUR_STORAGE_KEY, '1');
    } catch {
      // ignore storage restrictions
    }
  };

  useEffect(() => {
    api
      .schema()
      .then(setSchema)
      .catch((e) => setErr(e instanceof Error ? e.message : String(e)));
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      <GuidedTour open={tourOpen} onClose={closeTour} />

      {/* TOP COMMAND BAR */}
      <header className="sticky top-0 z-30 backdrop-blur-md bg-[#06090e]/90 border-b border-slate-800/80">
        <div className="max-w-[1520px] mx-auto px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-amber-500 to-cyan-500 flex items-center justify-center text-slate-950 font-black">
              <Cpu className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wider text-white font-mono">
                TAKEOVER-SIM
              </div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-slate-400">
                Crisis Situation Room · v{schema?.version ?? '0.1'}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <nav className="flex items-center gap-1 bg-slate-900/90 p-1 rounded-xl border border-slate-800">
              {(
                [
                  ['wargame', 'Situation Room', ShieldAlert],
                  ['sandbox', 'Sandbox Lab', Sliders],
                  ['sweep', 'Sweep Studio', Grid3X3],
                  ['archive', 'Run Archive', Archive],
                ] as const
              ).map(([id, label, Icon]) => (
                <button
                  key={id}
                  onClick={() => setTab(id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    tab === id
                      ? id === 'wargame'
                        ? 'bg-amber-500 text-slate-950 shadow'
                        : 'bg-cyan-500 text-slate-950 shadow'
                      : 'text-slate-300 hover:text-white hover:bg-slate-800'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {label}
                </button>
              ))}
            </nav>

            <button
              onClick={() => setTourOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-medium text-cyan-300 cursor-pointer"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              Guided Tour
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-[1520px] w-full mx-auto px-4 py-5">
        {err ? (
          <div className="panel p-6 max-w-xl mx-auto text-center space-y-2 border-rose-500/40">
            <div className="text-rose-400 font-mono text-sm">API Connection Failed</div>
            <p className="text-xs text-slate-400">{err}</p>
            <p className="text-xs text-slate-500 font-mono">
              Start the FastAPI backend with: takeover-sim serve
            </p>
          </div>
        ) : !schema ? (
          <div className="text-center py-20 text-sm font-mono text-slate-400 animate-pulse">
            CONNECTING TO SIMULATION KERNEL...
          </div>
        ) : (
          <>
            {tab === 'wargame' && (
              <SituationRoom
                schema={schema}
                initialOverrides={handoffOverrides}
                initialScenarioId={handoffScenarioId}
                onClearInitial={() => {
                  setHandoffOverrides([]);
                  setHandoffScenarioId(null);
                }}
              />
            )}
            {tab === 'sandbox' && (
              <SandboxLab
                schema={schema}
                onPlayScenario={(scId, ov) => {
                  setHandoffScenarioId(scId);
                  setHandoffOverrides(ov);
                  setTab('wargame');
                }}
              />
            )}
            {tab === 'sweep' && (
              <SweepStudio
                schema={schema}
                onLaunchWargame={(ov) => {
                  setHandoffScenarioId('baseline');
                  setHandoffOverrides(ov);
                  setTab('wargame');
                }}
              />
            )}
            {tab === 'archive' && <RunArchive />}
          </>
        )}
      </main>
    </div>
  );
}
