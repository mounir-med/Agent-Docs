import axios from "axios";
export const api = axios.create({ baseURL: "/api", timeout: 30000 });
export type Project = {
  id: string;
  name: string;
  created_at: string;
  analyses: number;
  documents: number;
  status?: string;
};
export type Doc = { id: string; path: string; title: string; content: string };
export const getProjects = async () =>
  (await api.get<Project[]>("/projects")).data;

export type AgentStatus = "ok" | "failed" | "skipped";
export type RunStatus = "completed" | "degraded" | "failed";
export type AgentInfo = {
  name: string;
  title: string;
  responsibility: string;
  consumes: string[];
  optional_inputs: string[];
  produces: string[];
  critical: boolean;
};
export type PipelineInfo = {
  orchestrator: { name: string; title: string; responsibility: string };
  agents: AgentInfo[];
  max_retries: number;
  backoff_seconds: number;
};
export type AgentResult = {
  agent: string;
  title: string;
  status: AgentStatus;
  attempts: number;
  duration_ms: number;
  summary: Record<string, unknown>;
  warnings: string[];
  error: string | null;
  error_type: string | null;
};
export type TraceEvent = {
  seq: number;
  at: string;
  agent: string;
  event: string;
  attempt?: number;
  to_agent?: string;
  duration_ms?: number;
  detail?: string;
};
export type VerificationCheck = {
  id: string;
  title: string;
  status: "pass" | "fail";
  severity: "error" | "warning";
  message: string;
  details: string[];
};
export type Verification = {
  passed: boolean;
  score: number;
  total: number;
  passed_count: number;
  error_count: number;
  warning_count: number;
  checks: VerificationCheck[];
};
export type AgentRunSummary = {
  id: string;
  project_id: string;
  status: RunStatus;
  duration_ms: number;
  created_at: string;
  summary: Record<string, number>;
  verification: { passed: boolean; score: number } | null;
};
export type AgentRunDetail = AgentRunSummary & {
  agents: AgentResult[];
  trace: TraceEvent[];
  verification: Verification | null;
  documents: { path: string; content: string }[];
};
