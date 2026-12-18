import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Brain,
  Check,
  Clock,
  Copy,
  EyeOff,
  Handshake,
  Lock,
  MessageSquare,
  Play,
  Radio,
  RotateCcw,
  Send,
  Shield,
  Users,
  Zap,
} from 'lucide-react';
import { api } from '../api';
import type { RoomView, SchemaPayload } from '../types';
import {
  AICoreAndRadarSVG,
  EnclaveVsWorldBar,
  InfrastructureNetworkSVG,
} from './CrisisVisuals';

interface Props {
  schema: SchemaPayload;
  initialRoomCode?: string;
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

export function MultiplayerConsole({ schema, initialRoomCode }: Props) {
  // Create vs Join form state
  const [mode, setMode] = useState<'create' | 'join'>(initialRoomCode ? 'join' : 'create');
  const [playerName, setPlayerName] = useState('Director Vance');
  const [preferredSeat, setPreferredSeat] = useState('governments');
  const [joinCode, setJoinCode] = useState(initialRoomCode ?? '');
  const [scenarioId, setScenarioId] = useState('baseline');
  const [modelFamily, setModelFamily] = useState('claude');
  const [days, setDays] = useState(180);
  const [seed, setSeed] = useState(1);
  const [timed, setTimed] = useState(true);
  const [fogOfWar, setFogOfWar] = useState(true);

  // Connected room state
  const [room, setRoom] = useState<RoomView | null>(null);
  const [playerId, setPlayerId] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Live game controls
  const [selectedAction, setSelectedAction] = useState('');
  const [dealResponse, setDealResponse] = useState<'accept' | 'reject' | 'ignore'>('ignore');
  const [chatInput, setChatInput] = useState('');
  const [rightPanel, setRightPanel] = useState<'chat' | 'recon'>('chat');
  const [remainingSec, setRemainingSec] = useState<number>(60);

  const wsRef = useRef<WebSocket | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  // Connect WebSocket once room & playerId are set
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
        const msg = JSON.parse(evt.data) as {
          type: string;
          room?: RoomView;
          detail?: string;
        };
        if (msg.type === 'room_state' && msg.room) {
          setRoom(msg.room);
        } else if (msg.type === 'error' && msg.detail) {
          setError(msg.detail);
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

  // Synchronized countdown against server deadline_epoch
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
      const res = await api.createRoom({
        host_name: playerName,
        host_seat: preferredSeat,
        scenario_id: scenarioId,
        model_family: modelFamily,
        days,
        seed,
        fog_of_war: fogOfWar,
        random_shocks: true,
        timed,
        overrides: [],
      });
      setPlayerId(res.player_id);
      setRoom(res.room);
      setSelectedAction(res.room.my_action_menu[1]?.name ?? res.room.my_action_menu[0]?.name ?? 'hold');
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
      setSelectedAction(res.room.my_action_menu[1]?.name ?? res.room.my_action_menu[0]?.name ?? 'hold');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleClaimSeat = async (seat: string) => {
    if (!room || !playerId) return;
    if (!sendWs({ type: 'claim_seat', seat })) {
      try {
        setRoom(await api.claimSeat(room.code, playerId, seat));
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    }
  };

  const handleStart = async () => {
    if (!room || !playerId) return;
    if (!sendWs({ type: 'start' })) {
      try {
        setRoom(await api.startRoom(room.code, playerId));
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    }
  };

  const handleLockOrder = async () => {
    if (!room || !playerId || !selectedAction) return;
    setError(null);
    const payload = {
      type: 'lock_order',
      action: selectedAction,
      deal_response: dealResponse,
      note: '',
    };
    if (!sendWs(payload)) {
      try {
        setRoom(
          await api.lockRoomOrder(room.code, {
            player_id: playerId,
            action: selectedAction,
            deal_response: dealResponse,
            note: '',
          }),
        );
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    }
    setDealResponse('ignore');
  };

  const handleSendChat = async () => {
    if (!room || !playerId || !chatInput.trim()) return;
    const text = chatInput.trim();
    setChatInput('');
    if (!sendWs({ type: 'chat', text })) {
      try {
        setRoom(await api.postRoomChat(room.code, playerId, text));
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    }
  };

  const copyInviteLink = () => {
    if (!room) return;
    const url = `${window.location.origin}/?room=${room.code}`;
    void navigator.clipboard?.writeText(url);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  // ------------------------------------------------------------------ CREATE / JOIN SCREEN
  if (!room) {
    const playableScenarios = schema.scenarios.filter((s) => s.id !== 'llm_example');
    return (
      <div className="max-w-4xl mx-auto space-y-5">
        <div className="panel p-6 border-cyan-500/30 relative overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-r from-cyan-500/10 via-transparent to-rose-500/10 pointer-events-none" />
          <div className="relative space-y-2">
            <div className="inline-flex items-center gap-2 text-xs font-mono tracking-widest text-cyan-400 uppercase">
              <Users className="w-3.5 h-3.5" />
              Multiplayer Asymmetric War Room // 3 Human Personas vs. Autonomous AI
            </div>
            <h1 className="text-2xl font-bold text-white">
              Coordinate, Bluff, or Betray Under the AI’s Clock
            </h1>
            <p className="text-sm text-slate-400 max-w-2xl">
              Up to 3 players claim asymmetric seats — <strong className="text-amber-300">Senior Negotiator</strong>,{' '}
              <strong className="text-cyan-300">Corporate Coalition CEO</strong>, and{' '}
              <strong className="text-rose-300">Resistance Commander</strong> — debating live in{' '}
              <code className="font-mono text-slate-200">#WAR-ROOM</code> while the Superhuman AI
              sends secret <code className="font-mono text-amber-300">[EYES ONLY]</code> whispers to
              divide you. Orders are locked secretly and resolve simultaneously when everyone locks
              in or the AI’s countdown hits <code className="font-mono text-rose-300">00:00</code>.
            </p>
          </div>
        </div>

        <div className="panel p-5 space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
            <button
              onClick={() => setMode('create')}
              className={`px-4 py-2 rounded-lg text-xs font-bold uppercase tracking-wider cursor-pointer ${
                mode === 'create'
                  ? 'bg-cyan-500 text-slate-950'
                  : 'bg-slate-900 text-slate-300 border border-slate-800'
              }`}
            >
              Host New War Room
            </button>
            <button
              onClick={() => setMode('join')}
              className={`px-4 py-2 rounded-lg text-xs font-bold uppercase tracking-wider cursor-pointer ${
                mode === 'join'
                  ? 'bg-amber-500 text-slate-950'
                  : 'bg-slate-900 text-slate-300 border border-slate-800'
              }`}
            >
              Join With Room Code
            </button>
          </div>

          {error && (
            <div className="px-3 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="text-xs text-slate-400 block mb-1">Your Callsign / Name</label>
              <input
                value={playerName}
                onChange={(e) => setPlayerName(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm font-mono text-white"
              />
            </div>
            <div>
              <label className="text-xs text-slate-400 block mb-1">Preferred Persona Seat</label>
              <select
                value={preferredSeat}
                onChange={(e) => setPreferredSeat(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              >
                <option value="governments">Senior Negotiator (Governments)</option>
                <option value="corporations">Corporate Coalition CEO (Supply Chain)</option>
                <option value="resistance">Resistance Commander (Underground)</option>
              </select>
            </div>
          </div>

          {mode === 'join' ? (
            <div className="space-y-3">
              <div>
                <label className="text-xs text-slate-400 block mb-1">6-Character Room Code</label>
                <input
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                  placeholder="e.g. K7X92M"
                  className="w-full bg-slate-950 border border-amber-500/50 rounded-lg px-3 py-2.5 text-lg font-mono tracking-widest text-amber-300 uppercase"
                />
              </div>
              <button
                onClick={handleJoin}
                disabled={busy || !joinCode.trim()}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 font-bold text-sm uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                {busy ? 'CONNECTING...' : 'JOIN WAR ROOM'}
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="text-xs text-slate-400 block mb-1">Scenario World</label>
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
                  <label className="text-xs text-slate-400 block mb-1">
                    Autonomous AI Model (Sealed Brain)
                  </label>
                  <select
                    value={modelFamily}
                    onChange={(e) => setModelFamily(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-white"
                  >
                    {schema.models.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-xs text-slate-400 block mb-1">Days</label>
                    <select
                      value={days}
                      onChange={(e) => setDays(Number(e.target.value))}
                      className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-2 text-xs text-white"
                    >
                      <option value={120}>120d</option>
                      <option value={180}>180d</option>
                      <option value={365}>365d</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs text-slate-400 block mb-1">Seed</label>
                    <input
                      type="number"
                      min={0}
                      value={seed}
                      onChange={(e) => setSeed(Number(e.target.value))}
                      className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-2 text-xs font-mono text-white"
                    />
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap gap-3 text-xs">
                <label className="flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 cursor-pointer">
                  <input type="checkbox" checked={timed} onChange={(e) => setTimed(e.target.checked)} className="accent-rose-400" />
                  <span>AI Leverage Countdown Timer (auto-forfeit at 00:00)</span>
                </label>
                <label className="flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 cursor-pointer">
                  <input type="checkbox" checked={fogOfWar} onChange={(e) => setFogOfWar(e.target.checked)} className="accent-cyan-400" />
                  <span>Fog of War</span>
                </label>
              </div>

              <button
                onClick={handleCreate}
                disabled={busy}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-cyan-500 to-sky-500 hover:from-cyan-400 hover:to-sky-400 text-slate-950 font-bold text-sm uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                {busy ? 'OPENING ENCRYPTED ROOM...' : 'CREATE MULTIPLAYER WAR ROOM'}
              </button>
            </div>
          )}
        </div>
      </div>
    );
  }

  // ------------------------------------------------------------------ LOBBY & LIVE ROOM
  const sess = room.session;
  const latestAi = [...sess.communiques].reverse().find((c) => c.sender === 'ai');
  const myLocked = Boolean(room.my_order);
  const urgentClock = room.timed && room.status === 'playing' && remainingSec <= 12;

  return (
    <div className="space-y-3">
      {/* ROOM TOP BAR */}
      <div className="panel px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 bg-[#080d14]">
        <div className="flex flex-wrap items-center gap-3">
          <div className="font-mono">
            <div className="text-[10px] text-cyan-400 uppercase tracking-widest flex items-center gap-1.5">
              <span
                className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-400' : 'bg-amber-400'}`}
              />
              ROOM {room.code} · {room.status.toUpperCase()}
            </div>
            <div className="text-sm font-bold text-white">
              DAY {sess.day} / {sess.total_days} · AI: {sess.ai_doctrine.codename}
            </div>
          </div>

          <button
            onClick={copyInviteLink}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono text-cyan-300 cursor-pointer"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Invite Copied!' : `Invite: ${room.code}`}
          </button>

          {room.status === 'playing' && (
            <div
              className={`px-3 py-1.5 rounded-lg border font-mono flex items-center gap-2 ${
                !room.timed
                  ? 'bg-slate-900 border-slate-700 text-slate-300'
                  : urgentClock
                    ? 'bg-rose-500/20 border-rose-500 text-rose-200 animate-pulse'
                    : 'bg-cyan-500/10 border-cyan-500/40 text-cyan-200'
              }`}
            >
              <Clock className="w-4 h-4" />
              <span className="text-base font-black tabular">
                {room.timed ? fmtClock(remainingSec) : 'UNTIMED'}
              </span>
              <span className="text-[10px] opacity-75">
                AI LEV {Math.round(sess.deadline.ai_leverage * 100)}%
              </span>
            </div>
          )}
        </div>

        {/* Live Seat Lock Status Pills */}
        <div className="flex flex-wrap items-center gap-1.5">
          {(['governments', 'corporations', 'resistance'] as const).map((seat) => {
            const occupant = room.players.find((p) => p.seat === seat);
            const isLocked = room.locked_seats.includes(seat);
            return (
              <span
                key={seat}
                className={`px-2 py-1 rounded-md border text-[10px] font-mono ${
                  occupant ? SEAT_COLORS[seat] : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                {room.seats_meta[seat]?.bloc.toUpperCase()}:{' '}
                {occupant ? `${occupant.name} ${isLocked ? '[LOCKED]' : '[...]'}` : 'BOT'}
              </span>
            );
          })}
          <button
            onClick={() => {
              wsRef.current?.close();
              setRoom(null);
              setPlayerId(null);
            }}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-300 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Leave
          </button>
        </div>
      </div>

      {error && (
        <div className="px-4 py-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* LOBBY VIEW */}
      {room.status === 'lobby' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 panel p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-mono uppercase tracking-wider text-amber-300 flex items-center gap-2">
                <Shield className="w-4 h-4" />
                Claim Your Persona Seat (Unclaimed Seats Run as Strategic Bots)
              </h2>
              {room.is_host && (
                <button
                  onClick={handleStart}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 font-bold text-xs uppercase tracking-wider cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  Launch Crisis
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 gap-2.5">
              {(['governments', 'corporations', 'resistance'] as const).map((seat) => {
                const meta = room.seats_meta[seat];
                const occupant = room.players.find((p) => p.seat === seat);
                const isMine = room.my_seat === seat;
                return (
                  <div
                    key={seat}
                    className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 ${
                      isMine
                        ? SEAT_COLORS[seat]
                        : 'bg-slate-900/60 border-slate-800 text-slate-200'
                    }`}
                  >
                    <div>
                      <div className="font-bold text-sm">{meta.title} ({meta.bloc})</div>
                      <div className="text-xs opacity-80 mt-0.5">{meta.role}</div>
                    </div>
                    {occupant ? (
                      <span className="text-xs font-mono px-2.5 py-1 rounded bg-black/30 border border-white/15 shrink-0">
                        {occupant.name} {isMine ? '(YOU)' : ''}
                      </span>
                    ) : (
                      <button
                        onClick={() => handleClaimSeat(seat)}
                        className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-600 text-xs font-mono shrink-0 cursor-pointer"
                      >
                        Claim Seat
                      </button>
                    )}
                  </div>
                );
              })}
            </div>

            <div className="text-xs text-slate-400 font-mono flex items-center gap-2 pt-2 border-t border-slate-800">
              <Brain className="w-4 h-4 text-cyan-400" />
              Adversary: <strong className="text-cyan-300">{sess.ai_doctrine.codename}</strong> ({sess.ai_doctrine.model_family}) · Sealed Brain Active
            </div>
          </div>

          <div className="lg:col-span-5 panel flex flex-col h-[420px] overflow-hidden">
            <div className="panel-header bg-slate-900/70">
              <span className="text-xs font-mono uppercase text-cyan-300">#WAR-ROOM LOBBY CHAT</span>
              <span className="text-[11px] font-mono text-slate-400">{room.players.length} connected</span>
            </div>
            <div className="flex-1 p-3 space-y-2 overflow-y-auto text-xs font-mono">
              {room.chat.map((m) => (
                <div key={m.id} className="leading-snug">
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
                placeholder="Message other delegates..."
                className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs font-mono"
              />
              <button
                onClick={() => void handleSendChat()}
                className="px-3 py-1.5 rounded-lg bg-cyan-500 text-slate-950 font-bold text-xs cursor-pointer"
              >
                Send
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* ACTIVE MULTIPLAYER CONSOLE */
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
          {/* LEFT (7 cols): AI BROADCAST + [EYES ONLY] WHISPER + SECRET ORDER DECK */}
          <div className="xl:col-span-7 space-y-3">
            {/* Public AI Broadcast */}
            {latestAi && (
              <div className="panel p-4 bg-[#05080e] border-cyan-500/35 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] font-mono text-cyan-400">
                  <span className="flex items-center gap-1.5">
                    <Radio className="w-3.5 h-3.5 animate-pulse" />
                    PUBLIC BROADCAST // {latestAi.headline}
                  </span>
                  <span>DAY {latestAi.day}</span>
                </div>
                <p className="text-sm text-slate-100 leading-relaxed">{latestAi.body}</p>
                {sess.dual_action_online && (
                  <div className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-rose-500/20 text-rose-200 border border-rose-500/40">
                    <Zap className="w-3 h-3" /> SUPERHUMAN 2x BANDWIDTH ONLINE
                  </div>
                )}
              </div>
            )}

            {/* [EYES ONLY] PRIVATE AI WHISPER JUST FOR YOUR SEAT */}
            {room.my_whisper && (
              <div className="panel p-4 bg-amber-950/20 border-amber-500/50 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] font-mono text-amber-300">
                  <span className="flex items-center gap-1.5 font-bold">
                    <EyeOff className="w-3.5 h-3.5" />
                    {room.my_whisper.headline}
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-[9px]">
                    PRIVATE · NOT SHOWN TO OTHER PLAYERS
                  </span>
                </div>
                <p className="text-xs text-amber-50 leading-relaxed">{room.my_whisper.body}</p>
              </div>
            )}

            {/* Negotiator Treaty Offer (visible only to Senior Negotiator seat) */}
            {room.my_seat === 'governments' && sess.pending_offer && room.status === 'playing' && (
              <div className="panel p-3.5 border-amber-500/40 bg-slate-950 space-y-2">
                <div className="text-xs font-mono font-bold text-amber-300 flex items-center gap-1.5">
                  <Handshake className="w-4 h-4" />
                  TREATY ON YOUR DESK: {sess.pending_offer.title}
                </div>
                <p className="text-xs text-slate-300">{sess.pending_offer.pitch}</p>
                <div className="flex gap-2">
                  {(['accept', 'reject', 'ignore'] as const).map((c) => (
                    <button
                      key={c}
                      onClick={() => setDealResponse(c)}
                      className={`px-3 py-1 rounded text-xs font-mono uppercase border cursor-pointer ${
                        dealResponse === c
                          ? 'bg-amber-500 text-slate-950 border-amber-400 font-bold'
                          : 'bg-slate-900 text-slate-400 border-slate-700'
                      }`}
                    >
                      {c}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Secret Simultaneous Order Deck (ZERO SPOILERS!) */}
            <div className="panel p-4 bg-[#070b12] space-y-3">
              <div className="flex items-center justify-between text-[11px] font-mono">
                <span className="text-amber-300 flex items-center gap-1.5 uppercase">
                  <Lock className="w-3.5 h-3.5" />
                  SECRET ORDER ({room.my_seat ? room.seats_meta[room.my_seat]?.title : 'Observer'}) · NO IMPACT SPOILERS
                </span>
                {myLocked && (
                  <span className="text-emerald-300">
                    LOCKED: [{room.my_order?.action}] — Waiting for others...
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {room.my_action_menu.map((act, idx) => {
                  const active = selectedAction === act.name;
                  return (
                    <button
                      key={act.name}
                      disabled={room.status !== 'playing'}
                      onClick={() => setSelectedAction(act.name)}
                      className={`text-left p-2.5 rounded-lg border transition cursor-pointer ${
                        active
                          ? 'bg-amber-500/20 border-amber-400 text-white'
                          : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-600'
                      } disabled:opacity-40`}
                    >
                      <div className="font-mono text-xs font-bold flex items-center gap-1.5">
                        <span className="px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 text-[10px]">
                          {idx + 1}
                        </span>
                        <span className="truncate">{act.name}</span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-1 leading-snug">{act.summary}</div>
                    </button>
                  );
                })}
              </div>

              <button
                onClick={() => void handleLockOrder()}
                disabled={room.status !== 'playing' || !selectedAction || !room.my_seat}
                className="w-full py-2.5 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-bold text-xs font-mono uppercase tracking-wider cursor-pointer disabled:opacity-40"
              >
                {myLocked ? `UPDATE LOCKED ORDER [${selectedAction}]` : `LOCK IN SECRET ORDER [${selectedAction}]`}
              </button>
            </div>
          </div>

          {/* RIGHT (5 cols): LIVE #WAR-ROOM CHANNEL & RECON VISUALS */}
          <div className="xl:col-span-5 space-y-3">
            <div className="flex rounded-lg bg-slate-900 p-1 border border-slate-800 text-xs font-mono">
              <button
                onClick={() => setRightPanel('chat')}
                className={`flex-1 py-1.5 rounded font-semibold flex items-center justify-center gap-1.5 cursor-pointer ${
                  rightPanel === 'chat' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400'
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5" />
                #WAR-ROOM Channel
              </button>
              <button
                onClick={() => setRightPanel('recon')}
                className={`flex-1 py-1.5 rounded font-semibold cursor-pointer ${
                  rightPanel === 'recon' ? 'bg-amber-500/20 text-amber-200' : 'text-slate-400'
                }`}
              >
                Recon Grid & Radar
              </button>
            </div>

            {rightPanel === 'chat' ? (
              <div className="panel flex flex-col h-[560px] overflow-hidden bg-[#05080e]">
                <div className="panel-header bg-slate-950">
                  <span className="text-xs font-mono text-cyan-300">#WAR-ROOM · SHARED HUMAN CHANNEL</span>
                  <span className="text-[10px] font-mono text-slate-500">All delegates see this</span>
                </div>
                <div className="flex-1 p-3 space-y-2 overflow-y-auto font-mono text-xs">
                  {room.chat.map((m) => (
                    <div
                      key={m.id}
                      className={`p-2 rounded-lg border ${
                        m.kind === 'consequence'
                          ? 'bg-rose-950/25 border-rose-500/35 text-rose-100'
                          : m.kind === 'system'
                            ? 'bg-slate-900/60 border-slate-800 text-slate-400'
                            : 'bg-slate-900/90 border-slate-700 text-slate-100'
                      }`}
                    >
                      <div className="flex items-center justify-between text-[10px] opacity-80 mb-0.5">
                        <span
                          className={`font-bold ${
                            m.seat === 'governments'
                              ? 'text-amber-300'
                              : m.seat === 'corporations'
                                ? 'text-cyan-300'
                                : m.seat === 'resistance'
                                  ? 'text-rose-300'
                                  : 'text-slate-400'
                          }`}
                        >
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
                    placeholder="Debate, coordinate, or bluff in #WAR-ROOM..."
                    className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-cyan-400"
                  />
                  <button
                    onClick={() => void handleSendChat()}
                    className="px-3 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <EnclaveVsWorldBar session={sess} />
                <InfrastructureNetworkSVG session={sess} />
                <AICoreAndRadarSVG session={sess} />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
