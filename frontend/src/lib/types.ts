export type ScanStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "not_assessed";


export interface AgentStep {
  step: number;
  tool: string;
  reason: string;
  observation_preview?: string;
  status: "retrying" | "running" | "completed" | "failed" | "pending";
  screenshot?: string | null;
  timestamp?: string;
  input?: Record<string, unknown> | null;
}

export interface BrowserSession {
  live_view_url?: string | null;
  session_id?: string | null;
  status?: string | null;
}

export interface ASVSTestItem {
  requirement_id: string;
  chapter_code: string;
  chapter_name: string;
  status: "PASS" | "FAIL" | "MANUAL_VERIFY" | "NOT_TESTED" | "NOT_APPLICABLE" | "ERROR";
  severity: "high" | "medium" | "low" | "info";
  evidence: string;
  remediation: string;
  description?: string;
  screenshot?: string | null;
}

export interface FindingItem {
  severity: "high" | "medium" | "low" | "info";
  category?: string;
  type?: string;
  title?: string;
  detail?: string;
  evidence: string;
  remediation: string;
  screenshot?: string | null;
  asvs?: string;
  requirement_id?: string;
  requirement_ids?: string[];
}

export interface ScanResults {
  elapsed_ms?: number;
  summary?: string;
  scan_status?: string;
  coverage_percentage?: number;
  pass_rate_percentage?: number | null;
  agent_trace: AgentStep[];
  findings: FindingItem[];
  asvs_results: ASVSTestItem[];
  browser_session?: BrowserSession | null;
  screenshot?: string | null;
  [key: string]: unknown;
}

export interface Scan {
  id: number;
  url: string;
  status: ScanStatus;
  results: ScanResults | null;
  error: string | null;
  created_at: string;
}

export interface ScanRequest {
  authorized?: boolean;
  url: string;
}

export interface SSEMessagePayload {
  id: number;
  url: string;
  status: ScanStatus;
  browser_session: BrowserSession | null;
  trace_count: number;
  agent_trace: AgentStep[];
  latest_step: AgentStep | null;
  error: string | null;
  results?: ScanResults;
}

export interface SSEDonePayload {
  status: ScanStatus;
}

