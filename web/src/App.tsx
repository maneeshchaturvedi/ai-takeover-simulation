import { useEffect, useState } from 'react';
import { Archive, Compass, Cpu, Grid3X3, Sliders, Terminal } from 'lucide-react';
import { api } from './api';
import { CrisisConsole } from './components/CrisisConsole';
import { MultiplayerConsole } from './components/MultiplayerConsole';
import { RunArchive } from './components/RunArchive';
import { SandboxLab } from './components/SandboxLab';
import { SweepStudio } from './components/SweepStudio';
import type { SchemaPayload } from './types';

type TopMode = 'crisis' | 'recon';
type CrisisSub = 'solo' | 'multiplayer';
type ReconSub = 'sandbox' | 'sweep' | 'archive';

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

  useEffect(() => {
    api
      .schema()
      .then(setSchema)
      .catch((e) => setErr(e instanceof Error ? e.message : String(e)));
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      {/* SINGLE MINIMALIST TOP HEADER */}
      <header className="sticky top-0 z-30 backdrop-blur-md bg-[#06090e]/92 border-b border-slate-800/80">
        <div className="max-w-6xl mx-auto px-4 py-2.5 flex items-center justify-between gap-3">
          <button
            onClick={() => {
              setTopMode('crisis');
              setCrisisSub('solo');
            }}
            className="flex items-center gap-2.5 text-left cursor-pointer"
          >
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-amber-500 to-cyan-500 flex items-center justify-center text-slate-950 font-black">
              <Cpu className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wider text-white font-mono">
                TAKEOVER-SIM
              </div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-slate-500">
                Crisis Console · v{schema?.version ?? '0.4'}
              </div>
            </div>
          </button>

          <div className="flex items-center gap-2">
            {topMode === 'crisis' ? (
              <>
                <button
                  onClick={() =>
                    setCrisisSub(crisisSub === 'solo' ? 'multiplayer' : 'solo')
                  }
                  className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono text-cyan-300 cursor-pointer"
                >
                  {crisisSub === 'solo' ? 'Multiplayer Room' : 'Solo Console'}
                </button>
                <button
                  onClick={() => setTopMode('recon')}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono text-slate-400 hover:text-white hover:bg-slate-900 cursor-pointer"
                >
                  <Compass className="w-3.5 h-3.5" />
                  Research Recon
                </button>
              </>
            ) : (
              <button
                onClick={() => setTopMode('crisis')}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs cursor-pointer"
              >
                <Terminal className="w-3.5 h-3.5" />
                Back to Crisis Control
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-5">
        {err ? (
          <div className="panel p-6 max-w-xl mx-auto text-center space-y-2 border-rose-500/40">
            <div className="text-rose-400 font-mono text-sm">API Connection Failed</div>
            <p className="text-xs text-slate-400">{err}</p>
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
              onSwitchToMultiplayer={() => setCrisisSub('multiplayer')}
            />
          ) : (
            <MultiplayerConsole
              schema={schema}
              initialRoomCode={initialRoomParam}
              onBackToSolo={() => setCrisisSub('solo')}
            />
          )
        ) : (
          <div className="space-y-4">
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
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono cursor-pointer ${
                    reconSub === id
                      ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-500/40 font-bold'
                      : 'bg-slate-900 text-slate-400 border border-slate-800 hover:text-white'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {label}
                </button>
              ))}
            </div>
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
          </div>
        )}
      </main>
    </div>
  );
}
