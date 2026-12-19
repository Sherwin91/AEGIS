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
