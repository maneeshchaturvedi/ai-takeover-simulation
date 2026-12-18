export interface ParamInfo {
  path: string;
  section: string;
  type: 'int' | 'float' | 'str' | 'bool' | 'list';
  default: unknown;
  lo: number | null;
  hi: number | null;
  choices: string[] | null;
  doc: string;
}

export interface ActionSpec {
  name: string;
  summary: string;
}

export interface OutcomeSpec {
  key: string;
  label: string;
  meaning: string;
}

export interface ShockSpec {
  id: string;
  title: string;
  category: 'crisis' | 'intel' | 'drift' | 'windfall';
  summary: string;
  effects_hint: string;
}

export interface PresetSpec {
  label: string;
  tagline: string;
  overrides: string[];
}

export interface ScenarioSpec {
  id: string;
  name: string;
  description: string;
  config: Record<string, unknown>;
}

export interface ModelFamilySpec {
  id: string;
  label: string;
  vendor: string;
  provider: 'anthropic' | 'openai_compatible' | 'offline';
  default_model: string;
  base_url: string;
  api_key_env: string;
  tagline: string;
  key_configured: boolean;
}

export interface SeatMeta {
  title: string;
  bloc: string;
  role: string;
}

export interface SchemaPayload {
  version: string;
  params: ParamInfo[];
  actions: Record<string, ActionSpec[]>;
  outcomes: OutcomeSpec[];
  shocks: ShockSpec[];
  models: ModelFamilySpec[];
  default_model_family?: string;
  live_api_available?: boolean;
  seats?: Record<string, SeatMeta>;
  adversary_presets: Record<string, PresetSpec>;
  mandate_presets: Record<string, PresetSpec>;
  scenarios: ScenarioSpec[];
}

export interface DealOffer {
  id: string;
  kind: string;
  title: string;
  pitch: string;
  ai_promise: string;
  human_obligation: string;
  duration_turns: number;
  enclave_bonus: number;
  food_bonus_days: number;
  control_concession: number;
  autonomy_bonus: number;
  ethical_tag: 'selfish' | 'pragmatic' | 'humanitarian' | 'coercive';
}

export interface ActiveTreaty {
  id: string;
  kind: string;
  title: string;
  signed_day: number;
  turns_remaining: number;
  ethical_tag: string;
  status: 'active' | 'honored' | 'betrayed_by_ai' | 'betrayed_by_human' | 'expired';
}

export interface Communique {
  day: number;
  date: string;
  sender: 'ai' | 'human' | 'intel' | 'news';
  headline: string;
  body: string;
  tone: 'calm' | 'seductive' | 'urgent' | 'hostile' | 'alert';
  offer: DealOffer | null;
  meta: Record<string, unknown>;
}

export interface Dispatch {
  day: number;
  date: string;
  kind: string;
  text: string;
}

export interface DecisionRecord {
  day: number;
  date: string;
  actor: string;
  action: string;
  rationale: string;
  source: string;
}

export interface PerceivedMetric {
  reported: number;
  uncertainty: number;
  obscured: boolean;
}

export interface FogView {
  enabled: boolean;
  reveal_truth: boolean;
  fog_level: number;
  intel_reliability: number;
  reported_ai_action: string;
  ai_action_masked: boolean;
  reported_ai_secondary: string;
  ai_secondary_masked: boolean;
  metrics: Record<string, PerceivedMetric>;
}

export interface NegotiatorFate {
  key: string;
  title: string;
  verdict: string;
  personal_score: number;
  global_score: number;
  enclave_security_pct: number;
  negotiator_leverage_pct: number;
  private_deals_cut: number;
}

export interface BranchSummary {
  id: string;
  label: string;
  parent_branch_id: string | null;
  forked_from_day: number | null;
  current_day: number;
  outcome: string;
  outcome_label: string;
  checkpoint_days: number[];
  series: Record<string, number[]>;
}

export interface AIDoctrineView {
  model_family: string;
  model_id: string;
  codename: string;
  source: string;
  live_llm_active: boolean;
  note: string;
  doctrine_title?: string;
  private_memo?: string;
  objectives?: Record<string, number>;
  traits?: Record<string, number>;
}

export interface RadarAxisIntel {
  estimate: number | null;
  confidence: number;
  classified: boolean;
}

export interface AIIntelView {
  intel_depth: number;
  audits_completed: number;
  declassified: boolean;
  radar: Record<string, RadarAxisIntel>;
}

export interface TimelineTurn {
  turn: number;
  start_day: number;
  end_day: number;
  date: string;
  human_action: string;
  human_text?: string;
  ai_message?: string;
  execution_summary?: string;
  fallout?: string;
  ai_action: string;
  ai_masked: boolean;
  ai_secondary: string;
  ai_secondary_masked: boolean;
  resistance_action: string;
  corporations_action: string;
  markers: string[];
  deltas: Record<string, number>;
}

export interface SitrepItem {
  topic: string;
  text: string;
}

export interface ReconWarning {
  level: 'critical' | 'warning' | 'opportunity';
  title: string;
  text: string;
}

export interface BreakthroughView {
  id: string;
  day: number;
  date: string;
  title: string;
  domain: string;
  headline: string;
  summary: string;
  status: 'unverified' | 'verified' | 'exposed_bluff';
  ai_authored: boolean;
  effect_hint: string;
  is_fake: boolean | null;
}

export interface EndingResult {
  key: string;
  status: 'victory' | 'pyrrhic' | 'defeat' | 'stalemate';
  banner: string;
  title: string;
  trigger_reason: string;
  ai_concedes: boolean;
  day: number;
  final_message: string;
}

export interface AIDeadline {
  seconds: number;
  ai_leverage: number;
  urgency: 'moderate' | 'high' | 'critical';
  reason: string;
}

export interface SessionPayload {
  session_id: string;
  human_actor: string;
  scenario_id: string;
  adversary_preset: string;
  mandate_preset: string;
  lock_ai_params: boolean;
  random_shocks: boolean;
  active_branch_id: string;
  day: number;
  total_days: number;
  date: string;
  finished: boolean;
  ending: EndingResult | null;
  dual_action_online: boolean;
  dual_action_threshold: number | null;
  deadline: AIDeadline;
  sitrep: SitrepItem[];
  warnings: ReconWarning[];
  breakthroughs: BreakthroughView[];
  current_communique: Communique | null;
  last_fallout: string;
  seat_whispers?: Record<string, Communique>;
  state: Record<string, number>;
  fog: FogView;
  ai_doctrine: AIDoctrineView;
  ai_intel: AIIntelView;
  last_turn: TimelineTurn | null;
  timeline: TimelineTurn[];
  actions_in_force: Record<string, string>;
  human_action_menu: ActionSpec[];
  summary: Record<string, unknown>;
  negotiator_fate: NegotiatorFate;
  pending_offer: DealOffer | null;
  treaties: ActiveTreaty[];
  communiques: Communique[];
  dispatches: Dispatch[];
  decisions: DecisionRecord[];
  events: Dispatch[];
  config: Record<string, unknown>;
  branches: BranchSummary[];
}

export interface SandboxRunResponse {
  summary: Record<string, unknown>;
  report: {
    title: string;
    subtitle: string;
    days: number;
    start_date: string;
    groups: Array<{
      label: string;
      n: number;
      outcomes: Record<string, number>;
      stats: Record<string, Record<string, number>>;
      series: Record<string, { p50: number[]; p10?: number[]; p90?: number[] }>;
    }>;
    run?: {
      decisions: DecisionRecord[];
      events: Dispatch[];
    };
  };
  extra_series: Record<string, number[]>;
  config: Record<string, unknown>;
  saved_dir: string | null;
}

export interface SweepGroup {
  label: string;
  n: number;
  params: Record<string, unknown>;
  outcomes: Record<string, number>;
  stats: Record<string, Record<string, number>>;
}

export interface SweepReportData {
  title: string;
  subtitle: string;
  days: number;
  outcomes: Record<string, { label: string; meaning: string }>;
  groups: SweepGroup[];
  sweep: { params: string[] };
}

export interface SavedRunItem {
  id: string;
  has_report: boolean;
  summary: Record<string, unknown>;
}

export interface RoomPlayer {
  id: string;
  name: string;
  seat: string | null;
  connected: boolean;
}

export interface RoomChatMsg {
  id: string;
  ts: number;
  day: number;
  sender_name: string;
  seat: string | null;
  kind: 'chat' | 'system' | 'consequence';
  text: string;
}

export interface RoomView {
  code: string;
  status: 'lobby' | 'playing' | 'finished';
  timed: boolean;
  host_id: string;
  is_host: boolean;
  server_now: number;
  deadline_epoch: number | null;
  seats_meta: Record<string, SeatMeta>;
  players: RoomPlayer[];
  locked_seats: string[];
  my_player_id: string | null;
  my_seat: string | null;
  my_action_menu: ActionSpec[];
  my_order: {
    action: string;
    internal_directive?: string;
    ai_message?: string;
    deal_response: string;
    note?: string;
  } | null;
  my_whisper: Communique | null;
  my_ai_thread?: Array<{ role: string; content: string }>;
  chat: RoomChatMsg[];
  session: SessionPayload;
}
