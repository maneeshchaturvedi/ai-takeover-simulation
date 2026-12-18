import { useEffect, useState } from 'react';
import {
  Archive,
  Compass,
  Cpu,
  Grid3X3,
  HelpCircle,
  Sliders,
  Terminal,
  User,
  Users,
} from 'lucide-react';
import { api } from './api';
import { CrisisConsole } from './components/CrisisConsole';
import { GuidedTour } from './components/GuidedTour';
import { MultiplayerConsole } from './components/MultiplayerConsole';
import { RunArchive } from './components/RunArchive';
import { SandboxLab } from './components/SandboxLab';
import { SweepStudio } from './components/SweepStudio';
import type { SchemaPayload } from './types';

type TopMode = 'crisis' | 'recon';
type CrisisSub = 'solo' | 'multiplayer';
type ReconSub = 'sandbox' | 'sweep' | 'archive';

const TOUR_STORAGE_KEY = 'takeover_sim_tour_seen_v2';

export default function App() {
  const initialRoomParam =
    typeof window !== 'undefined'
      ? new URLSearchParams(window.location.search).get('room') || ''
      : '';

  const [schema, setSchema] = useState<SchemaPayload | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [topMode, setTopMode] = useState<TopMode>('crisis');
  const [crisisSub, setCrisisSub] = useState<CrisisSub>(
    initialRoomParam ? 'multiplayer' : 'solo',
  );
  const [reconSub, setReconSub] = useState<ReconSub>('sandbox');
  const [handoffOverrides, setHandoffOverrides] = useState<string[]>([]);
  const [handoffScenarioId, setHandoffScenarioId] = useState<string | null>(null);
  const [tourOpen, setTourOpen] = useState<boolean>(() => {
    if (initialRoomParam) return false;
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
      // ignore storage errors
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

      {/* PRIMARY COMMAND HEADER: CRISIS CONTROL FIRST, RECON / RESEARCH SEPARATE */}
      <header className="sticky top-0 z-30 backdrop-blur-md bg-[#06090e]/92 border-b border-slate-800/80">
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
                Crisis Control Console · v{schema?.version ?? '0.3'}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Primary 2-mode switch */}
            <nav className="flex items-center gap-1 bg-slate-900/90 p-1 rounded-xl border border-slate-800">
              <button
                onClick={() => setTopMode('crisis')}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-bold tracking-wide transition cursor-pointer ${
                  topMode === 'crisis'
                    ? 'bg-amber-500 text-slate-950 shadow'
                    : 'text-slate-300 hover:text-white hover:bg-slate-800'
                }`}
              >
                <Terminal className="w-3.5 h-3.5" />
                Crisis Control
              </button>
              <button
                onClick={() => setTopMode('recon')}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                  topMode === 'recon'
                    ? 'bg-cyan-500 text-slate-950 shadow'
                    : 'text-slate-300 hover:text-white hover:bg-slate-800'
                }`}
              >
                <Compass className="w-3.5 h-3.5" />
                Recon / Research
              </button>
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

        {/* Sub-navigation bar */}
        <div className="border-t border-slate-800/70 bg-[#080c13]/90">
          <div className="max-w-[1520px] mx-auto px-4 py-1.5 flex items-center justify-between gap-2">
            {topMode === 'crisis' ? (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setCrisisSub('solo')}
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-mono transition cursor-pointer ${
                    crisisSub === 'solo'
                      ? 'bg-amber-500/15 text-amber-300 border border-amber-500/40 font-bold'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <User className="w-3.5 h-3.5" />
                  Solo Console (Learn &amp; Practice)
                </button>
                <button
                  onClick={() => setCrisisSub('multiplayer')}
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-mono transition cursor-pointer ${
                    crisisSub === 'multiplayer'
                      ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/40 font-bold'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Users className="w-3.5 h-3.5" />
                  Multiplayer War Room (Live Channel)
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                {(
                  [
                    ['sandbox', 'Sandbox Recon', Sliders],
                    ['sweep', 'Phase-Transition Sweeps', Grid3X3],
                    ['archive', 'Run Archive', Archive],
                  ] as const
                ).map(([id, label, Icon]) => (
                  <button
                    key={id}
                    onClick={() => setReconSub(id)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-mono transition cursor-pointer ${
                      reconSub === id
                        ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/40 font-bold'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {label}
                  </button>
                ))}
              </div>
            )}

            <span className="hidden md:inline text-[11px] font-mono text-slate-500">
              {topMode === 'crisis'
                ? 'Sealed AI Brain · Zero Impact Spoilers · Dynamic AI Leverage Clock'
                : 'Analytical Recon Suite · Parameter Exploration & Sensitivity Sweeps'}
            </span>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-[1520px] w-full mx-auto px-4 py-4">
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
            ESTABLISHING ENCRYPTED LINK...
          </div>
        ) : topMode === 'crisis' ? (
          crisisSub === 'solo' ? (
            <CrisisConsole
              schema={schema}
              initialOverrides={handoffOverrides}
              initialScenarioId={handoffScenarioId}
              onClearInitial={() => {
                setHandoffOverrides([]);
                setHandoffScenarioId(null);
              }}
            />
          ) : (
            <MultiplayerConsole schema={schema} initialRoomCode={initialRoomParam} />
          )
        ) : (
          <>
            {reconSub === 'sandbox' && (
              <SandboxLab
                schema={schema}
                onPlayScenario={(scId, ov) => {
                  setHandoffScenarioId(scId);
                  setHandoffOverrides(ov);
                  setTopMode('crisis');
                  setCrisisSub('solo');
                }}
              />
            )}
            {reconSub === 'sweep' && (
              <SweepStudio
                schema={schema}
                onLaunchWargame={(ov) => {
                  setHandoffScenarioId('baseline');
                  setHandoffOverrides(ov);
                  setTopMode('crisis');
                  setCrisisSub('solo');
                }}
              />
            )}
            {reconSub === 'archive' && <RunArchive />}
          </>
        )}
      </main>
    </div>
  );
}
