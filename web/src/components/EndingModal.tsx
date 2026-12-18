import {
  AlertTriangle,
  Award,
  Download,
  History,
  MessageSquare,
  RotateCcw,
  Shield,
  Unlock,
  X,
} from 'lucide-react';
import type { SessionPayload } from '../types';

interface Props {
  session: SessionPayload;
  open: boolean;
  onCloseToMessage: () => void;
  onOpenHistory?: () => void;
  onNewCampaign: () => void;
}

export function EndingModal({
  session,
  open,
  onCloseToMessage,
  onOpenHistory,
  onNewCampaign,
}: Props) {
  const ending = session.ending;
  if (!open || !ending) return null;

  const isVictory = ending.status === 'victory';
  const isPyrrhic = ending.status === 'pyrrhic';
  const isDefeat = ending.status === 'defeat';

  const borderClass = isVictory
    ? 'border-emerald-500/60 shadow-emerald-950/60'
    : isPyrrhic
      ? 'border-amber-500/60 shadow-amber-950/60'
      : isDefeat
        ? 'border-rose-500/60 shadow-rose-950/60'
        : 'border-cyan-500/50 shadow-cyan-950/60';

  const bannerClass = isVictory
    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
    : isPyrrhic
      ? 'bg-amber-500/15 text-amber-300 border-amber-500/40'
      : isDefeat
        ? 'bg-rose-500/15 text-rose-300 border-rose-500/40'
        : 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40';

  const Icon = isVictory ? Award : isPyrrhic ? Shield : AlertTriangle;
  const doc = session.ai_doctrine;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/82 backdrop-blur-sm">
      <div className={`panel max-w-2xl w-full overflow-hidden shadow-2xl border ${borderClass}`}>
        {/* Header Banner */}
        <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/90 flex items-center justify-between gap-3">
          <span
            className={`inline-flex items-center gap-2 px-3 py-1 rounded-md border text-xs font-mono font-bold tracking-widest uppercase ${bannerClass}`}
          >
            <Icon className="w-4 h-4" />
            {ending.banner}
          </span>
          <button
            onClick={onCloseToMessage}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
            aria-label="Close verdict popup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 space-y-5 max-h-[75vh] overflow-y-auto">
          <div className="space-y-1.5">
            <h2 className="text-2xl font-bold text-white tracking-tight">{ending.title}</h2>
            <p className="text-sm text-slate-200 leading-relaxed">{ending.trigger_reason}</p>
          </div>

          {/* Dual Score: Personal vs Global */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30">
              <div className="text-[10px] font-mono uppercase text-amber-300">
                Your Personal Fate · {session.negotiator_fate.personal_score}/100
              </div>
              <div className="text-base font-bold text-white mt-0.5">
                {session.negotiator_fate.title}
              </div>
              <p className="text-xs text-slate-300 mt-1 leading-snug">
                {session.negotiator_fate.verdict}
              </p>
            </div>
            <div className="p-3.5 rounded-xl bg-cyan-500/10 border border-cyan-500/30">
              <div className="text-[10px] font-mono uppercase text-cyan-300">
                Global Outcome · {session.negotiator_fate.global_score}/100
              </div>
              <div className="text-base font-bold text-white mt-0.5">
                {String(session.summary.outcome_label ?? 'Concluded')}
              </div>
              <p className="text-xs text-slate-300 mt-1 leading-snug">
                Ended on Day {ending.day} · Excess mortality{' '}
                {Number(session.summary.excess_mortality_pct ?? 0).toFixed(2)}% of humanity.
              </p>
            </div>
          </div>

          {/* Declassified AI Brain */}
          <div className="p-4 rounded-xl bg-slate-950/90 border border-slate-800 space-y-2.5">
            <div className="flex items-center justify-between gap-2 text-xs font-mono">
              <span className="text-emerald-300 flex items-center gap-1.5 font-bold uppercase">
                <Unlock className="w-3.5 h-3.5" />
                AI Brain Declassified: {doc.codename}
              </span>
              <span className="text-slate-400">{doc.doctrine_title || doc.model_family}</span>
            </div>
            {doc.private_memo && (
              <p className="text-xs text-slate-300 leading-relaxed italic">“{doc.private_memo}”</p>
            )}
            {doc.objectives && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {Object.entries(doc.objectives).map(([k, v]) => (
                  <span
                    key={k}
                    className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-cyan-200"
                  >
                    {k.replace(/_/g, ' ')}: {Math.round(v * 100)}%
                  </span>
                ))}
              </div>
            )}
            {session.breakthroughs.length > 0 && (
              <div className="pt-2 border-t border-slate-800 space-y-1">
                <div className="text-[10px] font-mono uppercase text-slate-400">
                  Declassified AI Breakthrough Claims
                </div>
                {session.breakthroughs.map((bt) => (
                  <div
                    key={`${bt.id}-${bt.day}`}
                    className="flex items-center justify-between text-[11px] font-mono"
                  >
                    <span className="text-slate-200 truncate">
                      Day {bt.day}: {bt.title} {bt.ai_authored ? '(AI R&D)' : ''}
                    </span>
                    <span
                      className={
                        bt.is_fake ? 'text-emerald-300 shrink-0 ml-2' : 'text-rose-300 shrink-0 ml-2'
                      }
                    >
                      {bt.is_fake ? 'FABRICATED BLUFF' : 'REAL BREAKTHROUGH'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 border-t border-slate-800 bg-slate-950/80 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={onCloseToMessage}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-xs uppercase tracking-wide cursor-pointer ${
                isVictory
                  ? 'bg-emerald-500 hover:bg-emerald-400 text-slate-950'
                  : 'bg-cyan-500 hover:bg-cyan-400 text-slate-950'
              }`}
            >
              <MessageSquare className="w-3.5 h-3.5" />
              {ending.ai_concedes ? 'Read AI Concession' : "Read AI's Final Message"}
            </button>

            {onOpenHistory && (
              <button
                onClick={onOpenHistory}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-violet-500/20 hover:bg-violet-500/30 border border-violet-500/40 text-violet-200 text-xs font-semibold cursor-pointer"
              >
                <History className="w-3.5 h-3.5" />
                Rewind &amp; Try Another Path
              </button>
            )}
          </div>

          <div className="flex items-center gap-2">
            <a
              href={`/api/sessions/${session.session_id}/export/report`}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-300"
            >
              <Download className="w-3.5 h-3.5" />
              Report
            </a>
            <button
              onClick={onNewCampaign}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-200 cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              New Campaign
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
