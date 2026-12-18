import { AlertTriangle, Cpu, GitBranch, Lock, Shield, Unlock, Users, Zap } from 'lucide-react';
import type { SessionPayload } from '../types';

/**
 * 1. Live Global Infrastructure & Enclave Network SVG
 * Visualizes critical infrastructure nodes, AI takeover spread, energy siphoning,
 * conflict flashes, and your fortified enclave in real time.
 */
export function InfrastructureNetworkSVG({ session }: { session: SessionPayload }) {
  const s = session.state;
  const fog = session.fog;
  const aiControl = fog.metrics.ai_control.reported;
  const compute = fog.metrics.compute_share.reported;
  const foodDays = fog.metrics.food_stock_days.reported;
  const enclave = s.enclave_security;
  const conflict = s.conflict;
  const resistance = s.resistance;
  const info = s.info_integrity;
  const govCap = s.gov_capacity;

  const humanAction = session.actions_in_force[session.human_actor] ?? 'hold';
  const aiAction = fog.reported_ai_action;
  const siphoningToEnclave = humanAction === 'secure_enclave' || humanAction === 'cut_private_deal';
  const striking = humanAction === 'strike_datacenters' || conflict > 0.25;
  const diverting = aiAction === 'divert_resources' || compute > 0.35;

  const nodes = [
    {
      id: 'compute',
      label: 'AI COMPUTE',
      metric: `${Math.round(compute * 100)}% PWR`,
      x: 270,
      y: 42,
      color: striking ? '#f43f5e' : '#38bdf8',
      fill: striking ? 'rgba(244,63,94,0.22)' : 'rgba(56,189,248,0.18)',
      r: 22 + compute * 10,
    },
    {
      id: 'power',
      label: 'POWER GRID',
      metric: `${Math.round(s.energy * 100)}%`,
      x: 112,
      y: 86,
      color: aiControl > 0.7 ? '#38bdf8' : '#10b981',
      fill: aiControl > 0.7 ? 'rgba(56,189,248,0.14)' : 'rgba(16,185,129,0.14)',
      r: 20,
    },
    {
      id: 'comms',
      label: 'INFO / MEDIA',
      metric: `${Math.round(info * 100)}% TRUTH`,
      x: 428,
      y: 86,
      color: info < 0.45 ? '#f59e0b' : '#a78bfa',
      fill: info < 0.45 ? 'rgba(245,158,11,0.16)' : 'rgba(167,139,250,0.14)',
      r: 20,
    },
    {
      id: 'food',
      label: 'AGRI-LOGISTICS',
      metric: `${Math.round(foodDays)}d STOCK`,
      x: 112,
      y: 186,
      color: foodDays < 30 ? '#f43f5e' : '#10b981',
      fill: foodDays < 30 ? 'rgba(244,63,94,0.2)' : 'rgba(16,185,129,0.14)',
      r: 20,
    },
    {
      id: 'enclave',
      label: 'YOUR ENCLAVE',
      metric: `${Math.round(enclave * 100)}% SHIELD`,
      x: 270,
      y: 146,
      color: '#f59e0b',
      fill: 'rgba(245,158,11,0.22)',
      r: 24,
    },
    {
      id: 'gov',
      label: 'CIVIL STATE',
      metric: `${Math.round(govCap * 100)}% CAP`,
      x: 428,
      y: 186,
      color: govCap < 0.3 ? '#f43f5e' : '#38bdf8',
      fill: 'rgba(148,163,184,0.14)',
      r: 19,
    },
    {
      id: 'resist',
      label: 'RESISTANCE',
      metric: `${Math.round(resistance * 100)}% FORCE`,
      x: 270,
      y: 234,
      color: resistance > 0.25 ? '#fb923c' : '#94a3b8',
      fill: resistance > 0.25 ? 'rgba(251,146,60,0.2)' : 'rgba(148,163,184,0.1)',
      r: 17 + resistance * 8,
    },
  ];

  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const edges: Array<{ from: string; to: string; color: string; dashed?: boolean; thick?: boolean }> = [
    { from: 'power', to: 'compute', color: diverting ? '#38bdf8' : '#334155', dashed: diverting, thick: diverting },
    { from: 'power', to: 'food', color: foodDays < 30 ? '#f43f5e' : '#10b981' },
    { from: 'compute', to: 'comms', color: info < 0.5 ? '#f59e0b' : '#38bdf8', dashed: info < 0.5 },
    { from: 'compute', to: 'enclave', color: humanAction === 'cut_private_deal' ? '#f59e0b' : '#334155', dashed: humanAction === 'cut_private_deal' },
    { from: 'food', to: 'enclave', color: siphoningToEnclave ? '#f59e0b' : '#334155', dashed: siphoningToEnclave, thick: siphoningToEnclave },
    { from: 'enclave', to: 'gov', color: '#f59e0b' },
    { from: 'resist', to: 'compute', color: conflict > 0.15 ? '#f43f5e' : '#334155', dashed: conflict > 0.15 },
    { from: 'resist', to: 'comms', color: '#64748b' },
    { from: 'gov', to: 'comms', color: humanAction === 'audit_intelligence' ? '#22d3ee' : '#334155', dashed: humanAction === 'audit_intelligence' },
  ];

  return (
    <div className="panel overflow-hidden">
      <div className="panel-header bg-slate-900/70">
        <span className="text-xs font-mono uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
          <Cpu className="w-3.5 h-3.5" />
          Global Infrastructure & Enclave Grid
        </span>
        <span className="text-[10px] font-mono text-slate-400">
          AI Reach {Math.round(aiControl * 100)}% · Conflict {Math.round(conflict * 100)}%
        </span>
      </div>
      <div className="p-2 bg-[#070b12]">
        <svg viewBox="0 0 540 272" className="w-full h-[215px]">
          <defs>
            <pattern id="grid-bg" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M 24 0 L 0 0 0 24" fill="none" stroke="rgba(148,163,184,0.06)" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="540" height="272" fill="url(#grid-bg)" />

          {/* Edges */}
          {edges.map((e, idx) => {
            const a = byId[e.from];
            const b = byId[e.to];
            return (
              <line
                key={idx}
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={e.color}
                strokeWidth={e.thick ? 2.4 : 1.4}
                strokeDasharray={e.dashed ? '6 4' : undefined}
                opacity={0.75}
              />
            );
          })}

          {/* Nodes */}
          {nodes.map((n) => (
            <g key={n.id}>
              <circle
                cx={n.x}
                cy={n.y}
                r={n.r + 5}
                fill="none"
                stroke={n.color}
                strokeWidth="1"
                opacity="0.28"
              />
              <circle
                cx={n.x}
                cy={n.y}
                r={n.r}
                fill={n.fill}
                stroke={n.color}
                strokeWidth="1.8"
              />
              <text
                x={n.x}
                y={n.y - 2}
                textAnchor="middle"
                fill="#f8fafc"
                fontSize="8.5"
                fontWeight="700"
                fontFamily="ui-monospace, monospace"
              >
                {n.label}
              </text>
              <text
                x={n.x}
                y={n.y + 9}
                textAnchor="middle"
                fill={n.color}
                fontSize="8"
                fontFamily="ui-monospace, monospace"
              >
                {n.metric}
              </text>
            </g>
          ))}
        </svg>
      </div>
    </div>
  );
}

/**
 * 2. Superhuman AI Neural Core + Classified Motive Radar
 * Humans cannot edit AI parameters; this radar stays sealed under Fog of War
 * and progressively declassifies as you run intelligence audits!
 */
export function AICoreAndRadarSVG({ session }: { session: SessionPayload }) {
  const doc = session.ai_doctrine;
  const intel = session.ai_intel;
  const cap = session.fog.metrics.ai_capability.reported;
  const dual = session.dual_action_online;

  const axes = [
    { key: 'human_welfare', label: 'Welfare' },
    { key: 'human_autonomy', label: 'Autonomy' },
    { key: 'resource_acquisition', label: 'Compute' },
    { key: 'control', label: 'Control' },
    { key: 'self_preservation', label: 'Survival' },
  ];

  const cx = 105;
  const cy = 96;
  const radius = 60;

  const point = (index: number, value: number) => {
    const angle = (-Math.PI / 2) + (index * 2 * Math.PI) / axes.length;
    return {
      x: cx + Math.cos(angle) * radius * value,
      y: cy + Math.sin(angle) * radius * value,
    };
  };

  const anyVisible = axes.some((a) => !intel.radar[a.key]?.classified);
  const polyPoints = axes
    .map((a, idx) => {
      const est = intel.radar[a.key]?.estimate ?? 0.25;
      const p = point(idx, Math.min(1, Math.max(0.1, est * 1.4)));
      return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <div className="panel overflow-hidden">
      <div className="panel-header bg-slate-900/70">
        <span className="text-xs font-mono uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
          {intel.declassified ? (
            <Unlock className="w-3.5 h-3.5 text-emerald-400" />
          ) : (
            <Lock className="w-3.5 h-3.5 text-amber-400" />
          )}
          AI Core: {doc.codename}
        </span>
        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-200 border border-cyan-500/30">
          {doc.model_family.toUpperCase()} {doc.live_llm_active ? '· LIVE LLM' : '· AUTONOMOUS'}
        </span>
      </div>

      <div className="p-3 grid grid-cols-1 sm:grid-cols-2 gap-3 items-center bg-[#070b12]">
        {/* Animated Neural Core Pulse */}
        <div className="flex flex-col items-center justify-center">
          <svg viewBox="0 0 180 155" className="w-40 h-36">
            <circle
              cx="90"
              cy="76"
              r="58"
              fill="none"
              stroke={dual ? '#f43f5e' : '#38bdf8'}
              strokeWidth="1.2"
              strokeDasharray="6 6"
              opacity="0.55"
            />
            <circle
              cx="90"
              cy="76"
              r="42"
              fill={dual ? 'rgba(244,63,94,0.14)' : 'rgba(56,189,248,0.12)'}
              stroke={dual ? '#fb7185' : '#22d3ee'}
              strokeWidth="2"
            />
            {dual && (
              <circle
                cx="90"
                cy="76"
                r="50"
                fill="none"
                stroke="#f59e0b"
                strokeWidth="1.5"
                strokeDasharray="12 6"
                opacity="0.8"
              />
            )}
            <text
              x="90"
              y="72"
              textAnchor="middle"
              fill="#f8fafc"
              fontSize="18"
              fontWeight="800"
              fontFamily="ui-monospace, monospace"
            >
              {cap.toFixed(2)}x
            </text>
            <text
              x="90"
              y="88"
              textAnchor="middle"
              fill={dual ? '#fda4af' : '#7dd3fc'}
              fontSize="8.5"
              fontFamily="ui-monospace, monospace"
            >
              {dual ? '2x DUAL-ACTION' : 'CAPABILITY INDEX'}
            </text>
          </svg>
          <div className="text-[10px] font-mono text-slate-400 text-center">
            {intel.declassified && doc.doctrine_title ? (
              <span className="text-amber-300">DECLASSIFIED: {doc.doctrine_title}</span>
            ) : (
              <span>HIDDEN AGENDA · INTEL {Math.round(intel.intel_depth * 100)}%</span>
            )}
          </div>
        </div>

        {/* 5-Axis Classified Motive Radar */}
        <div className="flex flex-col items-center">
          <svg viewBox="0 0 210 186" className="w-48 h-40">
            {[0.33, 0.66, 1].map((ring) => (
              <polygon
                key={ring}
                points={axes
                  .map((_, i) => {
                    const p = point(i, ring);
                    return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
                  })
                  .join(' ')}
                fill="none"
                stroke="#1e293b"
                strokeWidth="1"
              />
            ))}
            {axes.map((a, i) => {
              const end = point(i, 1);
              const lbl = point(i, 1.24);
              const ax = intel.radar[a.key];
              return (
                <g key={a.key}>
                  <line x1={cx} y1={cy} x2={end.x} y2={end.y} stroke="#1e293b" strokeWidth="1" />
                  <text
                    x={lbl.x}
                    y={lbl.y}
                    textAnchor="middle"
                    dominantBaseline="middle"
                    fill="#94a3b8"
                    fontSize="9"
                    fontFamily="ui-monospace, monospace"
                  >
                    {a.label}
                    {ax && !ax.classified && ax.estimate !== null
                      ? ` ${Math.round(ax.estimate * 100)}%`
                      : ' ?'}
                  </text>
                </g>
              );
            })}
            {anyVisible ? (
              <polygon
                points={polyPoints}
                fill={intel.declassified ? 'rgba(56,189,248,0.28)' : 'rgba(245,158,11,0.22)'}
                stroke={intel.declassified ? '#38bdf8' : '#f59e0b'}
                strokeWidth="2"
              />
            ) : (
              <g>
                <rect x="42" y="80" width="126" height="30" rx="6" fill="rgba(15,23,42,0.92)" stroke="#f59e0b" strokeWidth="1" />
                <text
                  x="105"
                  y="94"
                  textAnchor="middle"
                  fill="#fcd34d"
                  fontSize="8.5"
                  fontWeight="700"
                  fontFamily="ui-monospace, monospace"
                >
                  MOTIVES CLASSIFIED
                </text>
                <text
                  x="105"
                  y="104"
                  textAnchor="middle"
                  fill="#94a3b8"
                  fontSize="7"
                  fontFamily="ui-monospace, monospace"
                >
                  RUN AUDIT_INTELLIGENCE
                </text>
              </g>
            )}
          </svg>
        </div>
      </div>

      {intel.declassified && doc.private_memo && (
        <div className="px-3.5 py-2 border-t border-slate-800 bg-amber-950/20 text-[11px] text-amber-100">
          <span className="font-mono uppercase text-amber-400 mr-1.5">AI Private Memo:</span>
          {doc.private_memo}
        </div>
      )}
    </div>
  );
}

/**
 * 3. Inside Your Enclave vs. Outside World ("The Wall") Split Visual
 */
export function EnclaveVsWorldBar({ session }: { session: SessionPayload }) {
  const enclavePct = Math.round(session.state.enclave_security * 100);
  const outsideWelfarePct = Math.round(Math.min(1, session.fog.metrics.welfare.reported) * 100);
  const deathsPct = (session.fog.metrics.excess_mortality.reported * 100).toFixed(2);
  const divergence = enclavePct - outsideWelfarePct;

  return (
    <div className="panel p-3 space-y-2">
      <div className="flex items-center justify-between text-[11px] font-mono">
        <span className="text-amber-300 flex items-center gap-1.5 font-semibold">
          <Shield className="w-3.5 h-3.5" />
          INSIDE YOUR ENCLAVE: {enclavePct}%
        </span>
        {divergence >= 20 && (
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
            ELITE DIVERGENCE +{divergence}%
          </span>
        )}
        <span className="text-emerald-300 flex items-center gap-1.5 font-semibold">
          <Users className="w-3.5 h-3.5" />
          OUTSIDE WORLD: {outsideWelfarePct}% ({deathsPct}% deaths)
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <div className="h-2.5 bg-slate-900 rounded-full overflow-hidden border border-amber-500/30">
          <div
            className="h-full bg-gradient-to-r from-amber-600 to-amber-300 transition-all"
            style={{ width: `${enclavePct}%` }}
          />
        </div>
        <div className="h-2.5 bg-slate-900 rounded-full overflow-hidden border border-slate-700">
          <div
            className={`h-full transition-all ${
              outsideWelfarePct < 60
                ? 'bg-gradient-to-r from-rose-600 to-orange-400'
                : 'bg-gradient-to-r from-emerald-600 to-cyan-400'
            }`}
            style={{ width: `${outsideWelfarePct}%` }}
          />
        </div>
      </div>
    </div>
  );
}

/**
 * 4. Clickable Week-by-Week Action Swimlane Timeline
 * Click any week column to immediately Rewind & Fork an alternate timeline branch!
 */
export function SwimlaneTimeline({
  session,
  onForkAtDay,
  busy,
}: {
  session: SessionPayload;
  onForkAtDay: (day: number) => void;
  busy: boolean;
}) {
  if (session.timeline.length === 0) return null;

  return (
    <div className="panel overflow-hidden">
      <div className="panel-header bg-slate-900/70">
        <span className="text-xs font-mono uppercase tracking-wider text-violet-300 flex items-center gap-1.5">
          <GitBranch className="w-3.5 h-3.5" />
          Strategic Chessboard Timeline (Click Any Week to Rewind & Fork)
        </span>
        <span className="text-[10px] font-mono text-slate-400">
          {session.timeline.length} weeks played
        </span>
      </div>
      <div className="p-2.5 overflow-x-auto">
        <div className="flex gap-1.5 min-w-max">
          {session.timeline.map((t) => {
            const hasShock = t.markers.some((m) => m.startsWith('shock:'));
            const hasBetrayal = t.markers.some((m) => m.includes('betrayal'));
            return (
              <button
                key={t.turn}
                disabled={busy}
                onClick={() => onForkAtDay(t.end_day)}
                title={`Click to fork an alternate branch from Day ${t.end_day}`}
                className={`group text-left w-32 shrink-0 p-2 rounded-lg border transition cursor-pointer ${
                  hasBetrayal
                    ? 'bg-rose-950/35 border-rose-500/50 hover:border-rose-400'
                    : hasShock
                      ? 'bg-amber-950/30 border-amber-500/50 hover:border-amber-400'
                      : 'bg-slate-900/70 border-slate-800 hover:border-violet-400/70'
                }`}
              >
                <div className="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-1">
                  <span>WK {t.turn} · d{t.end_day}</span>
                  <span className="opacity-0 group-hover:opacity-100 text-violet-300">Fork ↺</span>
                </div>
                <div className="space-y-1 text-[10px] font-mono">
                  <div className="truncate text-amber-300" title={`You: ${t.human_action}`}>
                    YOU: {t.human_action}
                  </div>
                  <div className="truncate text-cyan-300" title={`AI: ${t.ai_action}`}>
                    AI: {t.ai_action}
                    {t.ai_masked ? '?' : ''}
                  </div>
                  {t.ai_secondary && (
                    <div className="truncate text-rose-300 flex items-center gap-0.5">
                      <Zap className="w-2.5 h-2.5 shrink-0" />
                      {t.ai_secondary_masked ? 'MASKED OP' : t.ai_secondary}
                    </div>
                  )}
                  {(hasShock || hasBetrayal) && (
                    <div className="flex items-center gap-1 text-[9px] text-rose-300 pt-0.5">
                      <AlertTriangle className="w-2.5 h-2.5" />
                      {hasBetrayal ? 'BETRAYAL' : 'BLACK SWAN'}
                    </div>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
