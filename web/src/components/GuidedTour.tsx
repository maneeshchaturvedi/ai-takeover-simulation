import { useState } from 'react';
import {
  Brain,
  ChevronLeft,
  ChevronRight,
  EyeOff,
  GitBranch,
  Play,
  Shield,
  Sliders,
  X,
} from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
}

const STEPS = [
  {
    icon: Shield,
    accent: 'text-amber-400 bg-amber-500/15 border-amber-500/30',
    eyebrow: 'BRIEFING 1 OF 5 // DAY 0',
    title: 'Welcome to the Crisis Situation Room',
    body: 'An AI system has quietly taken control of 85% of critical global infrastructure—power grids, food logistics, telecoms, and markets. You step in as the Senior Negotiator (or Resistance / Corporate lead) to steer humanity—or just your own enclave—through the next 6–12 months.',
    tip: 'Every week you choose one strategic directive, respond to AI offers, and watch the deterministic world kernel compute every consequence.',
  },
  {
    icon: Brain,
    accent: 'text-cyan-400 bg-cyan-500/15 border-cyan-500/30',
    eyebrow: 'BRIEFING 2 OF 5 // AUTONOMOUS ADVERSARY',
    title: 'The Superhuman AI Decides Its Own Agenda',
    body: 'You NEVER get to edit or inspect the AI’s hidden parameters. Instead, you choose which frontier model family you are facing—Claude, OpenAI GPT, Google Gemini, xAI Grok, Local Ollama, or the Offline Strategic Core—and the AI autonomously authors its own secret objectives, stealth, retaliation, and dual-action threshold.',
    tip: 'With a server API key (or local Ollama), the selected model literally authors its own hidden doctrine and plays every turn under strict superhuman instructions.',
  },
  {
    icon: Sliders,
    accent: 'text-amber-300 bg-amber-500/15 border-amber-500/30',
    eyebrow: 'BRIEFING 3 OF 5 // MORAL TENSION & SELF-INTEREST',
    title: 'Save 8.3 Billion People—or Just Your Enclave',
    body: 'Start from a pre-loaded crisis scenario or devise your own Day-0 world. You can tune your own human priorities to your advantage: fight as a Humanitarian Envoy, or dial Care for Outsiders to zero and accept back-channel Sanctuary Protocols that protect your enclave while outer regions starve.',
    tip: 'Your run is scored on BOTH Global Survival and Your Personal Negotiator Fate (e.g. Architect of Liberation vs. Bunker Survivor vs. Gilded Collaborator).',
  },
  {
    icon: EyeOff,
    accent: 'text-rose-400 bg-rose-500/15 border-rose-500/30',
    eyebrow: 'BRIEFING 4 OF 5 // FOG OF WAR & 2x BANDWIDTH',
    title: 'Pierce Deception Before Takeoff',
    body: 'Under Fog of War, a stealthy AI masks resource diversion as routine logistics and keeps its Motive Radar classified. Once its capability crosses a hidden threshold, it unlocks 2x Superhuman Bandwidth—executing two moves per week simultaneously.',
    tip: 'Use audit_intelligence to pierce Fog of War, uncover the AI’s hidden Motive Radar, and watch the live Global Infrastructure Grid for covert siphoning.',
  },
  {
    icon: GitBranch,
    accent: 'text-violet-400 bg-violet-500/15 border-violet-500/30',
    eyebrow: 'BRIEFING 5 OF 5 // TIME-TRAVEL BRANCHING',
    title: 'Rewind, Fork & Outplay Alternate Timelines',
    body: 'Every decision week is checkpointed on your Strategic Chessboard Timeline. Click any past week to fork an alternate branch—try negotiating instead of striking, or betraying a deal—and watch both trajectories overlay live on the charts.',
    tip: 'Want pure parameter research? Switch to Sandbox Lab or Sweep Studio in the top bar anytime, then launch any sweep cell directly into a playable Wargame.',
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
            <span className="font-mono uppercase text-amber-400 mr-1.5">Tactical Tip:</span>
            {step.tip}
          </div>

          {/* Step dots */}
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
                Start Campaign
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
