export type ChatRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
}

export interface ChatRequest {
  session_id: string;
  message: string;
}

export interface ChatResponse {
  session_id: string;
  answer: string;
  trace: TraceEvent[];
}

export interface SessionResponse {
  session_id: string;
  messages: SessionMessage[];
  traces: TraceEvent[];
  todos?: Record<string, unknown>[];
  tasks?: Record<string, unknown>[];
  updated_at?: string;
}

export interface SessionMessage {
  role: "system" | "user" | "assistant" | "tool";
  content: string;
  name?: string | null;
}

export interface TraceEvent {
  event: string;
  session_id?: string;
  step?: number;
  payload?: TracePayload;
  created_at?: string;
}

export interface TracePayload {
  raw_action?: string;
  tool?: string;
  args?: Record<string, unknown>;
  result?: ToolResult;
  answer?: string;
  error?: string;
  error_type?: string;
  [key: string]: unknown;
}

export interface ToolResult {
  name?: string;
  ok?: boolean;
  content?: string;
  data?: Record<string, unknown>;
  error?: string | null;
}
