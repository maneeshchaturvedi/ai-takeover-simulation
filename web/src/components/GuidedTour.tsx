import { useState } from 'react';
import {
  Brain,
  ChevronLeft,
  ChevronRight,
  Clock,
  Play,
  Terminal,
  Users,
  X,
} from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
}

const STEPS = [
  {
    icon: Terminal,
    accent: 'text-amber-400 bg-amber-500/15 border-amber-500/30',
    eyebrow: 'BRIEFING 1 OF 4 // CRISIS CONSOLE',
    title: 'Judgment Under Fog — Zero Spoilers Beforehand',
    body: 'An autonomous AI now controls 85% of global infrastructure. In the Crisis Console, strategic directives do NOT reveal their numeric impacts beforehand. You read incoming AI dispatches, inspect partial recon, make a judgment call, and bear the consequences.',
    tip: 'Start in Solo Console to learn the mechanics and test counterfactuals with timeline branching—then step into a live Multiplayer War Room.',
  },
  {
    icon: Brain,
    accent: 'text-cyan-400 bg-cyan-500/15 border-cyan-500/30',
    eyebrow: 'BRIEFING 2 OF 4 // SEALED SUPERHUMAN AI',
    title: 'The AI Authors Its Own Hidden Agenda',
    body: 'You choose which model family you are facing (Claude, OpenAI GPT, Google Gemini, xAI Grok, Local Ollama, or Offline Strategic Core), and the AI autonomously decides its own secret objectives, stealth, retaliation, and dual-action threshold. You can never view or edit its brain.',
    tip: 'Run audit_intelligence to pierce Fog of War and progressively declassify the AI’s 5-axis Motive Radar in the Recon drawer [Tab].',
  },
  {
    icon: Clock,
    accent: 'text-rose-400 bg-rose-500/15 border-rose-500/30',
    eyebrow: 'BRIEFING 3 OF 4 // AI LEVERAGE CLOCK',
    title: 'The AI Controls How Much Time You Get',
    body: 'Every turn has a live countdown clock set by how much leverage the AI believes it holds. Early on you have ~60–90 seconds; as AI control and capability climb, it compresses your window down to 15–20 seconds. Freeze at 00:00 and your seat forfeits the cycle.',
    tip: 'Use keys 1–9 and Enter for rapid command entry—or pause the clock in Solo mode while learning.',
  },
  {
    icon: Users,
    accent: 'text-violet-400 bg-violet-500/15 border-violet-500/30',
    eyebrow: 'BRIEFING 4 OF 4 // MULTIPLAYER WAR ROOM',
    title: 'Collaborate in #WAR-ROOM — Watch Out for Private Whispers',
    body: 'In Multiplayer mode, up to 3 players take asymmetric seats (Senior Negotiator, Corporate Coalition CEO, Resistance Commander) and debate in #WAR-ROOM while the AI sends secret [EYES ONLY] offers to divide you. Recon / Research tools remain tucked cleanly in the top bar.',
    tip: 'You can tune your own self-interest—save 8.3 billion people, or zero out care for outsiders and cut private sanctuary deals for your enclave.',
  },
];

export function GuidedTour({ open, onClose }: Props) {
  const [idx, setIdx] = useState(0);
  if (!open) return null;
  const step = STEPS[idx];
  const Icon = step.icon;
  const isLast = idx === STEPS.length - 1;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="panel max-w-xl w-full overflow-hidden border-cyan-500/40 shadow-2xl shadow-cyan-950/60">
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-slate-900/90">
          <span className="text-[11px] font-mono uppercase tracking-widest text-cyan-300">
            {step.eyebrow}
          </span>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 cursor-pointer"
            aria-label="Close guided tour"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-6 space-y-4">
          <div className={`w-12 h-12 rounded-xl border flex items-center justify-center ${step.accent}`}>
            <Icon className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-bold text-white tracking-tight">{step.title}</h2>
          <p className="text-sm text-slate-300 leading-relaxed">{step.body}</p>
          <div className="p-3 rounded-lg bg-slate-900/90 border border-slate-800 text-xs text-slate-300">
            <span className="font-mono uppercase text-amber-400 mr-1.5">Tactical Note:</span>
            {step.tip}
          </div>

          <div className="flex items-center justify-center gap-2 pt-2">
            {STEPS.map((_, i) => (
              <button
                key={i}
                onClick={() => setIdx(i)}
                className={`h-1.5 rounded-full transition-all cursor-pointer ${
                  i === idx ? 'w-8 bg-amber-400' : 'w-2 bg-slate-700 hover:bg-slate-500'
                }`}
                aria-label={`Go to step ${i + 1}`}
              />
            ))}
          </div>
        </div>

        <div className="px-5 py-3.5 border-t border-slate-800 bg-slate-900/60 flex items-center justify-between">
          <button
            onClick={onClose}
            className="text-xs font-mono text-slate-400 hover:text-slate-200 cursor-pointer"
          >
            Skip Briefing
          </button>
          <div className="flex items-center gap-2">
            {idx > 0 && (
              <button
                onClick={() => setIdx((i) => i - 1)}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 cursor-pointer"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                Back
              </button>
            )}
            {isLast ? (
              <button
                onClick={onClose}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs uppercase tracking-wide cursor-pointer"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                Enter Crisis Control
              </button>
            ) : (
              <button
                onClick={() => setIdx((i) => i + 1)}
                className="inline-flex items-center gap-1 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs uppercase tracking-wide cursor-pointer"
              >
                Next
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
