import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Brain,
  Check,
  Clock,
  Copy,
  EyeOff,
  History,
  Lock,
  Map,
  MessageSquare,
  Play,
  Radio,
  RotateCcw,
  Send,
  Shield,
  Users,
  X,
} from 'lucide-react';
import { api } from '../api';
import type { RoomView, SchemaPayload } from '../types';
import {
  AICoreAndRadarSVG,
  EnclaveVsWorldBar,
  InfrastructureNetworkSVG,
} from './CrisisVisuals';
import { EndingModal } from './EndingModal';

interface Props {
  schema: SchemaPayload;
  initialRoomCode?: string;
  onBackToSolo: () => void;
}

const SEAT_COLORS: Record<string, string> = {
  governments: 'text-amber-300 border-amber-500/40 bg-amber-500/15',
  corporations: 'text-cyan-300 border-cyan-500/40 bg-cyan-500/15',
  resistance: 'text-rose-300 border-rose-500/40 bg-rose-500/15',
};

function fmtClock(sec: number): string {
  const s = Math.max(0, Math.ceil(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

export function MultiplayerConsole({ schema, initialRoomCode, onBackToSolo }: Props) {
  const [mode, setMode] = useState<'create' | 'join'>(initialRoomCode ? 'join' : 'create');
  const [playerName, setPlayerName] = useState('Director Vance');
  const [preferredSeat, setPreferredSeat] = useState('governments');
  const [joinCode, setJoinCode] = useState(initialRoomCode ?? '');
  const [scenarioId, setScenarioId] = useState('baseline');
  const [modelFamily, setModelFamily] = useState(schema.default_model_family || 'strategic_core');
  const [useLiveLlm, setUseLiveLlm] = useState(Boolean(schema.live_api_available));

  const [room, setRoom] = useState<RoomView | null>(null);
  const [playerId, setPlayerId] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [directiveText, setDirectiveText] = useState('');
  const [privateAiReply, setPrivateAiReply] = useState('');
  const [whisperBusy, setWhisperBusy] = useState(false);
  const [chatInput, setChatInput] = useState('');
  const [drawer, setDrawer] = useState<'none' | 'history' | 'recon'>('none');
  const [remainingSec, setRemainingSec] = useState<number>(600);
  const [endingPopupOpen, setEndingPopupOpen] = useState<boolean>(false);
  const seenEndingRef = useRef<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!room?.code || !playerId) return;
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const url = `${proto}//${window.location.host}/ws/rooms/${room.code}?player_id=${encodeURIComponent(playerId)}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data) as { type: string; room?: RoomView; detail?: string };
        if (msg.type === 'room_state' && msg.room) {
          setRoom(msg.room);
          setWhisperBusy(false);
        } else if (msg.type === 'error' && msg.detail) {
          setError(msg.detail);
          setWhisperBusy(false);
        }
      } catch {
        // ignore malformed frame
      }
    };
    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [room?.code, playerId]);

  useEffect(() => {
    if (!room || room.status !== 'playing' || !room.timed || !room.deadline_epoch) return;
    const skew = room.server_now - Date.now() / 1000;
    const tick = () => {
      const nowServer = Date.now() / 1000 + skew;
      const left = Math.max(0, (room.deadline_epoch ?? nowServer) - nowServer);
      setRemainingSec(left);
      if (left <= 0 && wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'check_timeout' }));
      }
    };
    tick();
    const id = window.setInterval(tick, 500);
    return () => window.clearInterval(id);
  }, [room?.status, room?.timed, room?.deadline_epoch, room?.server_now]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [room?.chat.length]);

  useEffect(() => {
    const key = room?.session.ending?.key ?? null;
    if (key && seenEndingRef.current !== key) {
      seenEndingRef.current = key;
      setEndingPopupOpen(true);
    }
  }, [room?.session.ending?.key]);

  const sendWs = useCallback((payload: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }, []);

  const handleCreate = async () => {
    setBusy(true);
    setError(null);
    try {
      const spec = schema.models.find((m) => m.id === modelFamily);
      const res = await api.createRoom({
        host_name: playerName,
        host_seat: preferredSeat,
        scenario_id: scenarioId,
        model_family: modelFamily,
        use_live_llm: Boolean(useLiveLlm && spec && spec.provider !== 'offline'),
        days: 180,
        seed: 1,
        fog_of_war: true,
        random_shocks: true,
        timed: true,
        overrides: [],
      });
      setPlayerId(res.player_id);
      setRoom(res.room);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleJoin = async () => {
    if (!joinCode.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.joinRoom(joinCode.trim(), playerName, preferredSeat);
      setPlayerId(res.player_id);
      setRoom(res.room);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleClaimSeat = async (seat: string) => {
    if (!room || !playerId) return;
    if (!sendWs({ type: 'claim_seat', seat })) {
      setRoom(await api.claimSeat(room.code, playerId, seat));
    }
  };

  const handleStart = async () => {
    if (!room || !playerId) return;
    if (!sendWs({ type: 'start' })) {
      setRoom(await api.startRoom(room.code, playerId));
    }
  };

  const handleInstantWhisper = async () => {
    if (!room || !playerId || !privateAiReply.trim() || whisperBusy) return;
    const text = privateAiReply.trim();
    setPrivateAiReply('');
    setWhisperBusy(true);
    setError(null);
    try {
      const sentViaWs = sendWs({ type: 'whisper_ai', message: text });
      if (!sentViaWs) {
        setRoom(await api.whisperRoomAi(room.code, playerId, text));
        setWhisperBusy(false);
      }
    } catch (e) {
      setPrivateAiReply(text);
      setError(e instanceof Error ? e.message : String(e));
      setWhisperBusy(false);
    }
  };

  const handleLockDirective = async () => {
    if (!room || !playerId || !directiveText.trim()) return;
    setError(null);
    const internalText = directiveText.trim();
    const aiReplyText = privateAiReply.trim();
    if (
      !sendWs({
        type: 'lock_order',
        action: '',
        internal_directive: internalText,
        ai_message: aiReplyText,
        deal_response: 'ignore',
      })
    ) {
      try {
        setRoom(
          await api.lockRoomOrder(room.code, {
            player_id: playerId,
            internal_directive: internalText,
            ai_message: aiReplyText,
            deal_response: 'ignore',
          }),
        );
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    }
    setDirectiveText('');
    setPrivateAiReply('');
  };

  const handleSendChat = async () => {
    if (!room || !playerId || !chatInput.trim()) return;
    const text = chatInput.trim();
    setChatInput('');
    if (!sendWs({ type: 'chat', text })) {
      setRoom(await api.postRoomChat(room.code, playerId, text));
    }
  };

  const copyInviteLink = () => {
    if (!room) return;
    void navigator.clipboard?.writeText(`${window.location.origin}/?room=${room.code}`);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  // ------------------------------------------------------------------ CLEAN CREATE / JOIN CARD
  if (!room) {
    const playableScenarios = schema.scenarios.filter(
      (s) => !['llm_example', 'steward', 'liberator'].includes(s.id),
    );
    return (
      <div className="max-w-xl mx-auto py-4 space-y-4">
        <div className="panel p-6 space-y-5 border-cyan-500/35">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-cyan-400 font-mono text-xs uppercase tracking-widest">
              <Users className="w-4 h-4" />
              Multiplayer War Room
            </div>
            <button
              onClick={onBackToSolo}
              className="text-xs font-mono text-slate-400 hover:text-white cursor-pointer"
            >
              ← Back to Solo
            </button>
          </div>

          <p className="text-sm text-slate-300 leading-relaxed">
            Three separate channels define the War Room: debate teammates in{' '}
            <code className="font-mono text-cyan-300">#WAR-ROOM</code> (hidden from the AI), trade
            secret <code className="font-mono text-violet-300">EYES ONLY</code> messages privately
            with the AI (hidden from teammates), and lock in your{' '}
            <code className="font-mono text-amber-300">Sealed Internal Order</code> (hidden from
            everyone).
          </p>

          <div className="flex gap-2">
            <button
              onClick={() => setMode('create')}
              className={`flex-1 py-2 rounded-lg text-xs font-bold uppercase cursor-pointer ${
                mode === 'create'
                  ? 'bg-cyan-500 text-slate-950'
                  : 'bg-slate-900 text-slate-300 border border-slate-800'
              }`}
            >
              Host Room
            </button>
            <button
              onClick={() => setMode('join')}
              className={`flex-1 py-2 rounded-lg text-xs font-bold uppercase cursor-pointer ${
                mode === 'join'
                  ? 'bg-amber-500 text-slate-950'
                  : 'bg-slate-900 text-slate-300 border border-slate-800'
              }`}
            >
              Join by Code
            </button>
          </div>

          {error && (
            <div className="px-3 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-400 block mb-1">Your Callsign</label>
              <input
                value={playerName}
                onChange={(e) => setPlayerName(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="text-xs text-slate-400 block mb-1">Persona Seat</label>
              <select
                value={preferredSeat}
                onChange={(e) => setPreferredSeat(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white"
              >
                <option value="governments">Senior Negotiator</option>
                <option value="corporations">Corporate Coalition CEO</option>
                <option value="resistance">Resistance Commander</option>
              </select>
            </div>
          </div>

          {mode === 'join' ? (
            <div className="space-y-3">
              <input
                value={joinCode}
                onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                placeholder="ROOM CODE (e.g. K7X92M)"
                className="w-full bg-slate-950 border border-amber-500/50 rounded-lg px-3 py-2.5 text-base font-mono tracking-widest text-amber-300 uppercase"
              />
              <button
                onClick={handleJoin}
                disabled={busy || !joinCode.trim()}
                className="w-full py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                {busy ? 'CONNECTING...' : 'JOIN WAR ROOM'}
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-slate-400 block mb-1">Scenario</label>
                  <select
                    value={scenarioId}
                    onChange={(e) => setScenarioId(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-white"
                  >
                    {playableScenarios.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs text-slate-400 block mb-1">Autonomous AI Opponent</label>
                  <select
                    value={modelFamily}
                    onChange={(e) => {
                      setModelFamily(e.target.value);
                      const spec = schema.models.find((m) => m.id === e.target.value);
                      setUseLiveLlm(Boolean(spec && spec.provider !== 'offline' && spec.key_configured));
                    }}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-white"
                  >
                    {schema.models.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.label} {m.key_configured && m.provider !== 'offline' ? '(API Ready)' : ''}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <button
                onClick={handleCreate}
                disabled={busy}
                className="w-full py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                {busy ? 'OPENING ROOM...' : 'CREATE WAR ROOM'}
              </button>
            </div>
          )}
        </div>
      </div>
    );
  }

  // ------------------------------------------------------------------ ACTIVE ROOM / LOBBY
  const sess = room.session;
  const currentAi = sess.current_communique;
  const myLocked = Boolean(room.my_order);
  const urgentClock = room.timed && room.status === 'playing' && remainingSec <= 90;

  return (
    <div className="max-w-6xl mx-auto space-y-4 pb-8">
      <EndingModal
        session={sess}
        open={endingPopupOpen}
        onCloseToMessage={() => setEndingPopupOpen(false)}
        onNewCampaign={() => {
          setEndingPopupOpen(false);
          wsRef.current?.close();
          setRoom(null);
          setPlayerId(null);
        }}
      />

      {/* CLEAN TOP BAR */}
      <div className="panel px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 bg-[#080d14]">
        <div className="flex flex-wrap items-center gap-3">
          <div className="font-mono">
            <div className="text-[10px] text-cyan-400 uppercase tracking-widest flex items-center gap-1.5">
              <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-400' : 'bg-amber-400'}`} />
              ROOM {room.code} · DAY {sess.day} / {sess.total_days}
            </div>
            <div className="text-xs font-bold text-white">AI: {sess.ai_doctrine.codename}</div>
          </div>

          <button
            onClick={copyInviteLink}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-cyan-300 cursor-pointer"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Copied!' : `Invite ${room.code}`}
          </button>

          {room.status === 'playing' && (
            <div
              className={`px-3 py-1 rounded-lg border font-mono flex items-center gap-1.5 ${
                urgentClock
                  ? 'bg-rose-500/20 border-rose-500 text-rose-200 animate-pulse'
                  : 'bg-cyan-500/10 border-cyan-500/35 text-cyan-200'
              }`}
            >
              <Clock className="w-3.5 h-3.5" />
              <span className="text-sm font-black tabular">{fmtClock(remainingSec)}</span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {(['governments', 'corporations', 'resistance'] as const).map((seat) => {
            const occupant = room.players.find((p) => p.seat === seat);
            const isLocked = room.locked_seats.includes(seat);
            return (
              <span
                key={seat}
                className={`px-2 py-1 rounded border text-[10px] font-mono ${
                  occupant ? SEAT_COLORS[seat] : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                {room.seats_meta[seat]?.bloc.toUpperCase()}:{' '}
                {occupant ? `${occupant.name} ${isLocked ? '[LOCKED]' : '[...]'}` : 'BOT'}
              </span>
            );
          })}

          {room.status !== 'lobby' && (
            <>
              <button
                onClick={() => setDrawer(drawer === 'history' ? 'none' : 'history')}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-slate-300 cursor-pointer"
              >
                <History className="w-3.5 h-3.5" />
                History
              </button>
              <button
                onClick={() => setDrawer(drawer === 'recon' ? 'none' : 'recon')}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-slate-300 cursor-pointer"
              >
                <Map className="w-3.5 h-3.5" />
                Recon
              </button>
            </>
          )}

          <button
            onClick={() => {
              wsRef.current?.close();
              setRoom(null);
              setPlayerId(null);
            }}
            className="p-1.5 rounded-lg bg-slate-900 border border-slate-700 text-slate-400 hover:text-white cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {room.status === 'lobby' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 panel p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono uppercase text-amber-300 flex items-center gap-2">
                <Shield className="w-4 h-4" />
                Claim Persona Seats
              </span>
              {room.is_host && (
                <button
                  onClick={handleStart}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs uppercase cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  Launch Crisis
                </button>
              )}
            </div>
            <div className="space-y-2.5">
              {(['governments', 'corporations', 'resistance'] as const).map((seat) => {
                const meta = room.seats_meta[seat];
                const occupant = room.players.find((p) => p.seat === seat);
                const isMine = room.my_seat === seat;
                return (
                  <div
                    key={seat}
                    className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 ${
                      isMine ? SEAT_COLORS[seat] : 'bg-slate-900/60 border-slate-800 text-slate-200'
                    }`}
                  >
                    <div>
                      <div className="font-bold text-sm">{meta.title}</div>
                      <div className="text-xs opacity-80">{meta.role}</div>
                    </div>
                    {occupant ? (
                      <span className="text-xs font-mono px-2.5 py-1 rounded bg-black/30">
                        {occupant.name} {isMine ? '(YOU)' : ''}
                      </span>
                    ) : (
                      <button
                        onClick={() => void handleClaimSeat(seat)}
                        className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-mono cursor-pointer"
                      >
                        Claim
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="text-xs font-mono text-slate-400 flex items-center gap-2 pt-2 border-t border-slate-800">
              <Brain className="w-4 h-4 text-cyan-400" />
              Autonomous Adversary: {sess.ai_doctrine.codename} ({sess.ai_doctrine.model_family})
            </div>
          </div>

          <div className="lg:col-span-5 panel flex flex-col h-[380px] overflow-hidden">
            <div className="panel-header bg-slate-950">
              <span className="text-xs font-mono text-cyan-300">#WAR-ROOM LOBBY</span>
            </div>
            <div className="flex-1 p-3 space-y-2 overflow-y-auto text-xs font-mono">
              {room.chat.map((m) => (
                <div key={m.id}>
                  <span className="text-cyan-400 font-bold">{m.sender_name}: </span>
                  <span className="text-slate-200">{m.text}</span>
                </div>
              ))}
              <div ref={chatEndRef} />
            </div>
            <div className="p-2.5 border-t border-slate-800 flex gap-2">
              <input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && void handleSendChat()}
                placeholder="Coordinate before launch..."
                className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs font-mono"
              />
              <button onClick={() => void handleSendChat()} className="px-3 py-1.5 rounded-lg bg-cyan-500 text-slate-950 font-bold text-xs cursor-pointer">
                Send
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          {/* LEFT (7 cols): CURRENT SITREP + CURRENT AI BROADCAST + EYES ONLY WHISPER + FREE-TEXT DIRECTIVE */}
          <div className="lg:col-span-7 space-y-4">
            {sess.last_fallout && (
              <div className="px-4 py-3 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-slate-200">
                <div className="text-[10px] font-mono uppercase text-amber-400 mb-0.5">
                  Last Cycle Fallout
                </div>
                {sess.last_fallout}
              </div>
            )}

            <div className="panel p-4 space-y-2 bg-[#090e16]">
              <div className="text-[10px] font-mono uppercase tracking-widest text-emerald-400">
                Plain-English Advisor Recon
              </div>
              {sess.sitrep.slice(0, 3).map((item) => (
                <div key={item.topic} className="text-xs leading-relaxed text-slate-200">
                  <span className="font-mono text-[10px] uppercase text-slate-400 mr-1.5">
                    {item.topic}:
                  </span>
                  {item.text}
                </div>
              ))}
              {sess.breakthroughs.length > 0 && (() => {
                const bt = sess.breakthroughs[sess.breakthroughs.length - 1];
                return (
                  <div className="pt-2 border-t border-slate-800">
                    <div className="p-2.5 rounded bg-slate-950 border border-cyan-500/35 space-y-1 text-[11px]">
                      <div className="flex items-center justify-between font-mono text-[10px]">
                        <span className="text-cyan-300 font-bold">{bt.headline}</span>
                        <span className="text-amber-300 uppercase">
                          {bt.status.replace('_', ' ')}
                        </span>
                      </div>
                      <p className="text-slate-200">{bt.summary}</p>
                    </div>
                  </div>
                );
              })()}
              {sess.warnings.length > 0 && room.status === 'playing' && (
                <div className="pt-2 border-t border-slate-800 space-y-1.5">
                  {sess.warnings.map((w, idx) => (
                    <div
                      key={idx}
                      className={`p-2 rounded border text-[11px] flex items-start gap-1.5 ${
                        w.level === 'critical'
                          ? 'bg-rose-950/35 border-rose-500/50 text-rose-100'
                          : w.level === 'opportunity'
                            ? 'bg-emerald-950/30 border-emerald-500/45 text-emerald-100'
                            : 'bg-amber-950/25 border-amber-500/40 text-amber-100'
                      }`}
                    >
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      <span>
                        <strong className="font-mono uppercase text-[10px] mr-1">{w.title}:</strong>
                        {w.text}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {currentAi && (
              <div className="panel p-5 bg-cyan-950/15 border-cyan-500/35 space-y-2">
                <div className="text-[11px] font-mono text-cyan-300 flex items-center gap-1.5 font-bold">
                  <Radio className="w-3.5 h-3.5 animate-pulse" />
                  PUBLIC AI BROADCAST // {currentAi.headline}
                </div>
                <p className="text-sm text-white leading-relaxed">{currentAi.body}</p>
              </div>
            )}

            {/* CHANNEL 2: PRIVATE EYES ONLY AI WHISPER + OPTIONAL PRIVATE REPLY TO AI */}
            {room.my_seat && (
              <div className="panel p-4 bg-violet-950/20 border-violet-500/45 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-violet-300 font-bold">
                  <span className="flex items-center gap-1.5">
                    <EyeOff className="w-3.5 h-3.5" />
                    {room.my_whisper
                      ? room.my_whisper.headline
                      : `EYES ONLY // PRIVATE BACK-CHANNEL WITH ${sess.ai_doctrine.codename}`}
                  </span>
                  <span className="text-[9px] px-2 py-0.5 rounded bg-violet-500/20 border border-violet-500/40 text-violet-200">
                    PRIVATE · HIDDEN FROM TEAMMATES
                  </span>
                </div>

                {room.my_whisper && (
                  <p className="text-xs text-violet-50 leading-relaxed">{room.my_whisper.body}</p>
                )}

                {room.my_ai_thread && room.my_ai_thread.length > 0 && (
                  <div className="space-y-1.5 pt-2 border-t border-violet-500/25">
                    <div className="text-[9px] font-mono uppercase tracking-wider text-violet-400">
                      Your Private Back-Channel Log (Last {Math.min(4, room.my_ai_thread.length)})
                    </div>
                    {room.my_ai_thread.slice(-4).map((msg, idx) => (
                      <div
                        key={idx}
                        className={`text-[11px] px-2.5 py-1.5 rounded border ${
                          msg.role === 'user'
                            ? 'bg-slate-950/75 border-violet-500/30 text-violet-100'
                            : 'bg-violet-950/40 border-violet-500/25 text-slate-100'
                        }`}
                      >
                        <span className="font-mono text-[9px] uppercase text-violet-300 mr-1.5">
                          {msg.role === 'user' ? 'You → AI:' : `${sess.ai_doctrine.codename}:`}
                        </span>
                        {msg.content}
                      </div>
                    ))}
                  </div>
                )}

                {room.status === 'playing' && (
                  <div className="pt-2 border-t border-violet-500/25 space-y-1.5">
                    <div className="flex items-center justify-between text-[10px] font-mono">
                      <span className="text-violet-200 uppercase">
                        Private Reply to {sess.ai_doctrine.codename}
                      </span>
                      <span className="text-violet-400">INSTANT REPLY · AI READS THIS</span>
                    </div>
                    <div className="flex gap-2 items-end">
                      <textarea
                        rows={2}
                        value={privateAiReply}
                        disabled={whisperBusy}
                        onChange={(e) => setPrivateAiReply(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' && !e.shiftKey) {
                            e.preventDefault();
                            void handleInstantWhisper();
                          }
                        }}
                        placeholder={`Whisper privately to ${sess.ai_doctrine.codename} behind your teammates' backs... (Enter sends immediately)`}
                        className="flex-1 bg-slate-950/90 border border-violet-500/35 focus:border-violet-400 rounded-xl p-2.5 text-xs text-violet-50 placeholder:text-slate-500 focus:outline-none resize-none leading-relaxed"
                      />
                      <button
                        onClick={() => void handleInstantWhisper()}
                        disabled={whisperBusy || !privateAiReply.trim()}
                        className="px-3 py-2.5 rounded-xl bg-violet-500 hover:bg-violet-400 text-slate-950 font-bold text-[11px] font-mono uppercase cursor-pointer disabled:opacity-40 shrink-0"
                      >
                        {whisperBusy ? '...' : 'WHISPER'}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* CHANNEL 3 (REQUIRED): SEALED INTERNAL ORDER — HIDDEN FROM AI & TEAMMATES */}
            <div className="panel p-4 bg-[#080b10] border-amber-500/40 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
                <span className="text-amber-300 flex items-center gap-1.5 uppercase font-bold">
                  <Lock className="w-3.5 h-3.5" />
                  Sealed Internal Order ({room.my_seat ? room.seats_meta[room.my_seat]?.title : 'Observer'})
                </span>
                {myLocked ? (
                  <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/20 border border-emerald-500/40 text-emerald-200">
                    LOCKED IN · WAITING FOR OTHER SEATS
                  </span>
                ) : (
                  <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/35 text-amber-200">
                    REQUIRED · HIDDEN FROM AI &amp; TEAMMATES
                  </span>
                )}
              </div>
              <textarea
                rows={3}
                disabled={room.status !== 'playing' || !room.my_seat}
                value={directiveText}
                onChange={(e) => setDirectiveText(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
                    e.preventDefault();
                    void handleLockDirective();
                  }
                }}
                placeholder="What do you ACTUALLY order your bloc to execute this week? Neither the AI nor your teammates see this text..."
                className="w-full bg-slate-950 border border-amber-500/35 focus:border-amber-400 rounded-xl p-3 text-sm text-white placeholder:text-slate-500 focus:outline-none resize-none"
              />
              <button
                onClick={() => void handleLockDirective()}
                disabled={room.status !== 'playing' || !room.my_seat || !directiveText.trim()}
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs font-mono uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                {myLocked
                  ? 'UPDATE LOCKED ORDER'
                  : privateAiReply.trim()
                    ? 'LOCK ORDER & SEND PRIVATE AI REPLY'
                    : 'LOCK IN SEALED ORDER'}
              </button>
            </div>
          </div>

          {/* RIGHT (5 cols): CHANNEL 1 — LIVE #WAR-ROOM SHARED HUMAN CHANNEL */}
          <div className="lg:col-span-5 panel flex flex-col h-[640px] overflow-hidden bg-[#05080e]">
            <div className="panel-header bg-slate-950">
              <span className="text-xs font-mono text-cyan-300 flex items-center gap-1.5">
                <MessageSquare className="w-3.5 h-3.5" />
                #WAR-ROOM · HUMAN DELEGATES ONLY
              </span>
              <span className="text-[10px] font-mono text-emerald-400">AI CANNOT READ THIS</span>
            </div>
            <div className="flex-1 p-3 space-y-2 overflow-y-auto text-xs font-mono">
              {room.chat.map((m) => (
                <div
                  key={m.id}
                  className={`p-2.5 rounded-lg border ${
                    m.kind === 'consequence'
                      ? 'bg-rose-950/25 border-rose-500/35 text-rose-100'
                      : m.kind === 'system'
                        ? 'bg-slate-900/60 border-slate-800 text-slate-400'
                        : 'bg-slate-900/90 border-slate-700 text-slate-100'
                  }`}
                >
                  <div className="flex items-center justify-between text-[10px] opacity-80 mb-0.5">
                    <span className="font-bold text-cyan-300">
                      {m.sender_name}
                      {m.seat ? ` [${m.seat.toUpperCase()}]` : ''}
                    </span>
                    <span>d{m.day}</span>
                  </div>
                  <div className="font-sans text-xs leading-snug">{m.text}</div>
                </div>
              ))}
              <div ref={chatEndRef} />
            </div>
            <div className="p-2.5 border-t border-slate-800 bg-slate-950 flex gap-2">
              <input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && void handleSendChat()}
                placeholder="Message other human personas..."
                className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs font-mono text-white"
              />
              <button
                onClick={() => void handleSendChat()}
                className="px-3 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs cursor-pointer"
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* SLIDE-OVER HISTORY / RECON DRAWER */}
      {drawer !== 'none' && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/65 backdrop-blur-xs">
          <div className="w-full max-w-xl bg-[#090e16] border-l border-slate-800 h-full flex flex-col">
            <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-slate-950">
              <span className="text-xs font-mono uppercase text-cyan-300 font-bold">
                {drawer === 'history' ? 'Cycle History & Analysis' : 'Deep Recon Map'}
              </span>
              <button onClick={() => setDrawer('none')} className="p-1 text-slate-400 hover:text-white cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {drawer === 'history' ? (
                [...sess.timeline].reverse().map((t) => (
                  <div key={t.turn} className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800 space-y-1.5 text-xs">
                    <div className="font-mono text-amber-300 font-bold">WEEK {t.turn} · DAY {t.end_day}</div>
                    <p className="text-slate-200">{t.fallout}</p>
                  </div>
                ))
              ) : (
                <>
                  <EnclaveVsWorldBar session={sess} />
                  <InfrastructureNetworkSVG session={sess} />
                  <AICoreAndRadarSVG session={sess} />
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
