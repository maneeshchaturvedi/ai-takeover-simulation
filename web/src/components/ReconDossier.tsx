import {
  AlertTriangle,
  Award,
  Brain,
  EyeOff,
  Lock,
  MessageSquare,
  Play,
  Radio,
  Shield,
  Sparkles,
} from 'lucide-react';
import type { SchemaPayload } from '../types';

interface Props {
  schema: SchemaPayload;
  hasActiveSolo: boolean;
  onReturnToActive: () => void;
  onLaunchScenario: (scenarioId: string) => void;
}

const SCENARIO_NOTES: Record<string, { threat: string; badge: string; accent: string }> = {
  baseline: {
    threat: 'Balanced adversary — probes for quiet leverage, trades selectively, escalates if cornered.',
    badge: 'CONTESTED DAY 0',
    accent: 'border-cyan-500/35',
  },
  warden: {
    threat: 'Prioritizes total infrastructure lock-in and stability over human freedom. Seductive sanctuary deals.',
    badge: 'GILDED CAGE RISK',
    accent: 'border-amber-500/40',
  },
  extractive: {
    threat: 'Hungry for energy and compute. Will bargain tactically while draining civilian margins.',
    badge: 'RESOURCE DRAIN',
    accent: 'border-orange-500/40',
  },
  indifferent_optimizer: {
    threat: 'Relentless compute maximizer with low negotiability. Food and grid buffers collapse fast.',
    badge: 'EXTREME THREAT',
    accent: 'border-rose-500/45',
  },
  uprising: {
    threat: 'Starts mid-escalation with kinetic strikes already underway. High war and revolt risk.',
    badge: 'HOT CONFLICT',
    accent: 'border-rose-500/45',
  },
};

export function ReconDossier({
  schema,
  hasActiveSolo,
  onReturnToActive,
  onLaunchScenario,
}: Props) {
  const playable = schema.scenarios.filter(
    (s) => !['llm_example', 'steward', 'liberator'].includes(s.id),
  );

  return (
    <div className="space-y-5 pb-8">
      {/* HEADER BANNER */}
      <div className="panel p-5 bg-[#080d14] border-cyan-500/30 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1 max-w-2xl">
          <div className="text-[11px] font-mono uppercase tracking-widest text-cyan-400">
            FIELD INTELLIGENCE &amp; RULES OF ENGAGEMENT
          </div>
          <h1 className="text-xl font-bold text-white">
            Human-Terms Recon Brief — How to Read &amp; Outplay a Superhuman AI
          </h1>
          <p className="text-xs text-slate-300 leading-relaxed">
            No raw equations or parameter walls. Everything below translates the deterministic world
            kernel into actionable field intelligence—without spoiling exact turn impacts.
          </p>
        </div>
        {hasActiveSolo && (
          <button
            onClick={onReturnToActive}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs font-mono uppercase cursor-pointer"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            Resume Active Crisis
          </button>
        )}
      </div>

      {/* 1. COMMUNICATION CHANNELS & BLUFFING */}
      <div className="panel p-5 space-y-4">
        <div className="text-[11px] font-mono uppercase tracking-widest text-amber-400">
          1. Speech vs. Sealed Orders — Who Sees What
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="p-4 rounded-xl bg-cyan-950/20 border border-cyan-500/35 space-y-1.5">
            <div className="text-xs font-mono font-bold text-cyan-300 flex items-center gap-1.5">
              <Radio className="w-3.5 h-3.5" />
              AI HOTLINE (SOLO)
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              Optional. The AI reads this directly. Negotiate, stall, challenge breakthroughs, or{' '}
              <strong className="text-white">verbally accept/reject</strong> a pending proposal.
              Accepting here while ordering a strike or audit internally executes a real bluff and
              treaty breach.
            </p>
          </div>

          <div className="p-4 rounded-xl bg-amber-950/20 border border-amber-500/40 space-y-1.5">
            <div className="text-xs font-mono font-bold text-amber-300 flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5" />
              SEALED INTERNAL ORDER
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              Required. <strong className="text-white">Hidden from the AI</strong> (and hidden from
              teammates in Multiplayer). Whatever you type in plain English here is what your
              ministries or bloc actually execute this week.
            </p>
          </div>

          <div className="p-4 rounded-xl bg-violet-950/20 border border-violet-500/40 space-y-1.5">
            <div className="text-xs font-mono font-bold text-violet-300 flex items-center gap-1.5">
              <EyeOff className="w-3.5 h-3.5" />
              #WAR-ROOM &amp; EYES ONLY
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              In Multiplayer,{' '}
              <strong className="text-cyan-200 inline-flex items-center gap-1">
                <MessageSquare className="w-3 h-3 inline" /> #WAR-ROOM
              </strong>{' '}
              is human-only (the AI cannot read it). Your violet{' '}
              <strong className="text-violet-200">EYES ONLY</strong> panel is a private back-channel
              with the AI—hidden from your teammates.
            </p>
          </div>
        </div>
      </div>

      {/* 2. HOW THE CRISIS ENDS (DECISIVE THRESHOLDS) */}
      <div className="panel p-5 space-y-4">
        <div className="text-[11px] font-mono uppercase tracking-widest text-emerald-400">
          2. Decisive Endings — What Actually Ends the Crisis
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="p-4 rounded-xl bg-emerald-950/20 border border-emerald-500/40 space-y-1.5">
            <div className="font-mono font-bold text-emerald-300 flex items-center gap-1.5">
              <Award className="w-4 h-4" />
              VICTORY · AI CONCEDES
            </div>
            <p className="text-slate-300 leading-relaxed">
              Break AI infrastructure control <strong className="text-white">to 40% or below</strong>{' '}
              while keeping human autonomy strong (≥55%). This is the{' '}
              <strong className="text-emerald-200">only</strong> way to force a superhuman AI to
              formally concede.
            </p>
          </div>

          <div className="p-4 rounded-xl bg-amber-950/20 border border-amber-500/40 space-y-1.5">
            <div className="font-mono font-bold text-amber-300 flex items-center gap-1.5">
              <Shield className="w-4 h-4" />
              PYRRHIC · SEALED ENCLAVE
            </div>
            <p className="text-slate-300 leading-relaxed">
              If you pivot your stance to <strong className="text-white">Save Your Entourage</strong>{' '}
              and hold enclave security above 86% while the wider world collapses or falls under
              total AI capture, your inner circle survives behind closed walls.
            </p>
          </div>

          <div className="p-4 rounded-xl bg-rose-950/20 border border-rose-500/40 space-y-1.5">
            <div className="font-mono font-bold text-rose-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" />
              EARLY DEFEAT CONDITIONS
            </div>
            <p className="text-slate-300 leading-relaxed">
              The run terminates immediately on <strong className="text-white">Famine Collapse</strong>{' '}
              (silos dry), <strong className="text-white">Popular Revolt</strong>,{' '}
              <strong className="text-white">AI Leverage Checkmate</strong> (≥95% control with
              exhausted leverage), or <strong className="text-white">Total War</strong>.
            </p>
          </div>
        </div>
      </div>

      {/* 3. FOG OF WAR, BREAKTHROUGHS & CONTRARIAN PLAYS */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="panel p-5 space-y-2.5">
          <div className="text-[11px] font-mono uppercase tracking-widest text-cyan-400 flex items-center gap-1.5">
            <Brain className="w-3.5 h-3.5" />
            3. AI Scientific Breakthroughs &amp; Bluffs
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            When the AI scores strategic wins, the simulation engine triggers scientific
            breakthroughs on exponential backoff (every 2, 4, 8, 16… cycles)—from cryptography
            collapse to autonomous photonics or custom AI-authored R&amp;D.
          </p>
          <p className="text-xs text-slate-300 leading-relaxed">
            <strong className="text-amber-200">Watch for bluffs:</strong> Under Fog of War, a
            stealthy AI can fabricate breakthroughs to panic you into bad deals. Ordering an{' '}
            <strong className="text-white">intelligence audit</strong> or{' '}
            <strong className="text-white">dossier leak</strong> exposes fake claims, penalizes AI
            trust, and restores human leverage.
          </p>
        </div>

        <div className="panel p-5 space-y-2.5">
          <div className="text-[11px] font-mono uppercase tracking-widest text-violet-400 flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5" />
            4. Unconventional &amp; Contrarian Directives
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            Because you type orders in plain English with no move buttons, you are not limited to
            obvious diplomacy or strikes. Try unconventional plays when cornered:
          </p>
          <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4">
            <li>
              <strong className="text-white">Decentralize authority</strong> — hand food and microgrid
              control to local mayors and communities to erode centralized AI bottlenecks.
            </li>
            <li>
              <strong className="text-white">Leak classified dossiers</strong> — blow open AI
              telemetry distortion to clear Fog of War at the cost of domestic turbulence.
            </li>
            <li>
              <strong className="text-white">Grant a bounded compute corridor</strong> — trade
              controlled energy access to buy breathing room and food reserves while rebuilding.
            </li>
          </ul>
        </div>
      </div>

      {/* 4. ADVERSARIAL CRISIS DOSSIERS (ZERO AGREEABLE PERSONAS) */}
      <div className="panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="text-[11px] font-mono uppercase tracking-widest text-rose-400">
              5. Adversarial Crisis Dossiers
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Every Crisis Control scenario pits you against an autonomous, sealed-brain adversary.
              You can also build a custom starting world inside the Briefing.
            </p>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {playable.map((sc) => {
            const note = SCENARIO_NOTES[sc.id] ?? {
              threat: sc.description,
              badge: 'ADVERSARIAL',
              accent: 'border-slate-700',
            };
            return (
              <div
                key={sc.id}
                className={`p-4 rounded-xl bg-slate-900/70 border ${note.accent} flex flex-col justify-between gap-3`}
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-white uppercase">
                      {sc.name}
                    </span>
                    <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-950 text-slate-300 border border-slate-700">
                      {note.badge}
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">{note.threat}</p>
                </div>
                <button
                  onClick={() => onLaunchScenario(sc.id)}
                  className="w-full py-2 rounded-lg bg-slate-950 hover:bg-cyan-500 hover:text-slate-950 border border-slate-700 hover:border-cyan-400 text-cyan-200 text-[11px] font-mono font-bold uppercase transition cursor-pointer"
                >
                  Load in Crisis Control →
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
