export type Turn = {
  turn: number;
  speaker: string;
  text: string;
  risk: number;
  actions: string[];
  delivered: boolean;
};
export type Signal = {
  id: string;
  category: string;
  message: number;
  speaker: string;
  severity: number;
  explanation: string;
  verification: string;
  confidence: number;
  language: "en" | "hi" | "hinglish";
};
export type Session = {
  id: string;
  caller: string;
  order: string;
  consent: string;
  turn: number;
  risk: number;
  peak: number;
  hint: string | null;
  state: string;
  history: Turn[];
  evidence: Record<string, Signal>;
  semantic_consent: boolean;
  semantic_status: string;
  semantic_assessment: {
    intent: string;
    requested_action: string;
    requested_information: string[];
    risk_category: string;
    supporting_turn_ids: number[];
    counterevidence_turn_ids: number[];
    uncertainty: string;
    recommended_intervention: string;
  } | null;
  semantic_shadow: {
    mode: string;
    baseline_action: string;
    suggested_action: string;
    effective_action: string;
    supporting_turn_ids: number[];
    counterevidence_turn_ids: number[];
    safety_note: string;
  } | null;
  rsi_room: string | null;
  rsi_stage: "rapport" | "authority" | "fear" | "isolation" | "extraction" | "payment";
  rsi_tactics: string[];
  rsi_reason: string;
  rsi_confidence: "low" | "medium" | "high" | "uncertain";
  rsi_action: "CONTINUE_MONITORING" | "SOFT_WARNING" | "URGENT_ALERT" | "DEFER_TO_HUMAN";
  rsi_takeover_status: string;
  rsi_transcript: Array<{ kind: string; answer?: string; status?: string; turn: number }>;
};
export type SemanticProviderStatus = {
  status: string;
  provider: string;
  model: string | null;
  enabled: boolean;
  mode: "shadow";
  requests: number;
  failures: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number | null;
};
export type AdvisoryCard = {
  advisory_id: string;
  source_id: string;
  source_name: string;
  source_url: string;
  category: string;
  title: string;
  guidance: string;
  retrieved_at: string;
  valid_until: string;
  review_status: "curated_seed" | "owner_approved";
  reviewed_at: string | null;
};
export type IntelligenceSnapshot = {
  provider_status: string;
  last_refresh_at: string | null;
  request_count: number;
  estimated_credits: number;
  observed_credit_use: number | null;
  credit_balance: number | null;
  pending_count: number;
  published_count: number;
  error_code: string | null;
  refresh_owner_controlled: true;
  advisories: AdvisoryCard[];
};
export type Step =
  | { new_caller: true }
  | { consent: string }
  | { speaker: string; text: string };
export type Scenario = {
  name: string;
  steps: Step[];
  expected_behavior: string;
};
export type RecordData = {
  incident_id: string;
  explanation: string;
  [key: string]: unknown;
};
