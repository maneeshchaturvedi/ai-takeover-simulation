import type {
  RoomView,
  SandboxRunResponse,
  SavedRunItem,
  SchemaPayload,
  SessionPayload,
  SweepReportData,
} from './types';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (data.detail) msg = data.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const api = {
  schema: () => request<SchemaPayload>('/api/schema'),

  runSandbox: (body: {
    scenario?: string | null;
    overrides?: string[];
    raw_config?: Record<string, unknown> | null;
    save?: boolean;
  }) =>
    request<SandboxRunResponse>('/api/run', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  startSweep: (body: {
    scenario?: string | null;
    overrides?: string[];
    vary: string[];
    seeds: number;
  }) =>
    request<{ job_id: string; total: number }>('/api/sweep', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  streamSweep: (
    jobId: string,
    onProgress: (completed: number, total: number) => void,
    onDone: (data: SweepReportData) => void,
    onError: (message: string) => void,
  ) => {
    const es = new EventSource(`/api/jobs/${jobId}/stream`);
    es.onmessage = (evt) => {
      const payload = JSON.parse(evt.data) as {
        status: string;
        completed: number;
        total: number;
        error?: string | null;
        result?: SweepReportData | null;
      };
      onProgress(payload.completed, payload.total);
      if (payload.status === 'done' && payload.result) {
        es.close();
        onDone(payload.result);
      } else if (payload.status === 'error') {
        es.close();
        onError(payload.error || 'Sweep failed');
      }
    };
    es.onerror = () => {
      es.close();
      onError('Lost connection to sweep stream');
    };
    return () => es.close();
  },

  createSession: (body: {
    human_actor: string;
    scenario_id?: string | null;
    model_family: string;
    model_id?: string;
    base_url?: string;
    use_live_llm?: boolean;
    mandate_preset: string;
    days: number;
    seed: number;
    fog_of_war: boolean;
    random_shocks: boolean;
    overrides: string[];
  }) =>
    request<SessionPayload>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  stepSession: (
    sid: string,
    body: {
      human_action?: string | null;
      internal_directive?: string;
      ai_message?: string;
      free_text?: string;
      deal_response?: 'accept' | 'reject' | 'ignore';
      diplomatic_message?: string;
      inject_shock_id?: string | null;
    },
  ) =>
    request<SessionPayload>(`/api/sessions/${sid}/step`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  sendHotlineMessage: (sid: string, message: string) =>
    request<SessionPayload>(`/api/sessions/${sid}/message`, {
      method: 'POST',
      body: JSON.stringify({ message }),
    }),

  setStance: (sid: string, stance: string) =>
    request<SessionPayload>(`/api/sessions/${sid}/stance`, {
      method: 'POST',
      body: JSON.stringify({ stance }),
    }),

  injectShock: (sid: string, shockId: string) =>
    request<SessionPayload>(`/api/sessions/${sid}/shock`, {
      method: 'POST',
      body: JSON.stringify({ shock_id: shockId }),
    }),

  tuneSession: (sid: string, overrides: string[], revealTruth?: boolean) =>
    request<SessionPayload>(`/api/sessions/${sid}/tune`, {
      method: 'POST',
      body: JSON.stringify({
        overrides,
        reveal_truth: revealTruth === undefined ? null : revealTruth,
      }),
    }),

  branchSession: (sid: string, targetDay: number, label = '') =>
    request<SessionPayload>(`/api/sessions/${sid}/branch`, {
      method: 'POST',
      body: JSON.stringify({ target_day: targetDay, label }),
    }),

  switchBranch: (sid: string, branchId: string) =>
    request<SessionPayload>(`/api/sessions/${sid}/switch-branch`, {
      method: 'POST',
      body: JSON.stringify({ branch_id: branchId }),
    }),

  autoplaySession: (sid: string, turns: number) =>
    request<SessionPayload>(`/api/sessions/${sid}/autoplay`, {
      method: 'POST',
      body: JSON.stringify({ turns }),
    }),

  listRuns: () => request<SavedRunItem[]>('/api/runs'),

  createRoom: (body: {
    host_name: string;
    host_seat: string;
    scenario_id?: string | null;
    model_family: string;
    model_id?: string;
    base_url?: string;
    use_live_llm?: boolean;
    days: number;
    seed: number;
    fog_of_war: boolean;
    random_shocks: boolean;
    timed: boolean;
    overrides: string[];
  }) =>
    request<{ code: string; player_id: string; room: RoomView }>('/api/rooms', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  joinRoom: (code: string, player_name: string, seat?: string | null) =>
    request<{ code: string; player_id: string; room: RoomView }>(
      `/api/rooms/${encodeURIComponent(code)}/join`,
      {
        method: 'POST',
        body: JSON.stringify({ player_name, seat: seat ?? null }),
      },
    ),

  claimSeat: (code: string, player_id: string, seat: string | null) =>
    request<RoomView>(`/api/rooms/${encodeURIComponent(code)}/seat`, {
      method: 'POST',
      body: JSON.stringify({ player_id, seat }),
    }),

  startRoom: (code: string, player_id: string) =>
    request<RoomView>(`/api/rooms/${encodeURIComponent(code)}/start`, {
      method: 'POST',
      body: JSON.stringify({ player_id }),
    }),

  lockRoomOrder: (
    code: string,
    body: {
      player_id: string;
      action?: string;
      internal_directive?: string;
      ai_message?: string;
      free_text?: string;
      deal_response?: string;
      note?: string;
    },
  ) =>
    request<RoomView>(`/api/rooms/${encodeURIComponent(code)}/order`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  whisperRoomAi: (code: string, player_id: string, message: string) =>
    request<RoomView>(`/api/rooms/${encodeURIComponent(code)}/whisper`, {
      method: 'POST',
      body: JSON.stringify({ player_id, message }),
    }),

  postRoomChat: (code: string, player_id: string, text: string) =>
    request<RoomView>(`/api/rooms/${encodeURIComponent(code)}/chat`, {
      method: 'POST',
      body: JSON.stringify({ player_id, text }),
    }),
};
