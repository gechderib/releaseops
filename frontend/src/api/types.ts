export type UserRole = "developer" | "devops_sre" | "eng_lead" | "administrator";

export interface User {
  id: string;
  workspace_id: string;
  email: string;
  role: UserRole;
}

export type IncidentStatus =
  | "open"
  | "investigating"
  | "awaiting_approval"
  | "resolved"
  | "closed";

export type IncidentSeverity = "low" | "medium" | "high" | "critical";

export interface Incident {
  id: string;
  workspace_id: string;
  repository_id: string;
  external_run_id: string;
  title: string;
  status: IncidentStatus;
  severity: IncidentSeverity;
  first_seen_at: string;
  resolved_at: string | null;
  created_at: string;
}

export interface EvidenceRef {
  source_type: string;
  source_id: string;
  excerpt: string;
  timestamp?: string | null;
}

export interface ProbableCause {
  description: string;
  confidence: number;
  rationale: string;
}

export interface RelatedChange {
  commit_sha: string;
  file_path: string;
  description: string;
}

export interface KnowledgeRef {
  document_id: string;
  chunk_id: string;
  title: string;
  excerpt: string;
  relevance_score: number;
}

export interface RecommendedAction {
  action_type: string;
  risk_level: string;
  requires_approval: boolean;
}

export interface IncidentReport {
  incident_id: string;
  investigation_id: string;
  summary: string;
  observed_symptoms: string[];
  failure_category: string;
  probable_causes: ProbableCause[];
  evidence: EvidenceRef[];
  related_changes: RelatedChange[];
  retrieved_knowledge: KnowledgeRef[];
  impact_assessment: string;
  uncertainty_notes: string[];
  recommended_actions: RecommendedAction[];
}

export interface EvidenceRow {
  id: string;
  source_type: string;
  source_reference: string;
  excerpt: string;
  metadata_json: Record<string, unknown>;
  collected_at: string;
}

export interface IncidentDetail extends Incident {
  evidence: EvidenceRow[];
  report: IncidentReport | null;
  feedback_useful: boolean | null;
  feedback_confirmed_root_cause: string | null;
}

export interface IncidentListResponse {
  items: Incident[];
  total: number;
}

export interface TimelineEntry {
  timestamp: string;
  event_type: string;
  description: string;
  metadata: Record<string, unknown>;
}

export interface IncidentTimeline {
  incident_id: string;
  entries: TimelineEntry[];
}

export type AgentStepStatus = "running" | "completed" | "failed";

export interface AgentStep {
  id: string;
  node_name: string;
  status: AgentStepStatus;
  output_json: Record<string, unknown> | null;
  duration_ms: number | null;
  created_at: string;
}

export type InvestigationStatus = "running" | "awaiting_approval" | "completed" | "failed";

export interface InvestigationRun {
  id: string;
  incident_id: string;
  status: InvestigationStatus;
  started_at: string | null;
  completed_at: string | null;
  error_summary: string | null;
  report_json: IncidentReport | null;
  steps: AgentStep[];
}

export type RiskLevel = "low" | "medium" | "high";

export interface RiskAssessment {
  id: string;
  repository_id: string;
  pull_request_ref: string;
  score: number;
  level: RiskLevel;
  factors_json: {
    weights: Record<string, number>;
    subscores: Record<string, number>;
    contributions: Record<string, number>;
    missing_inputs: string[];
  };
  ai_rationale: string | null;
  created_at: string;
}

export type ActionStatus = "proposed" | "approved" | "rejected" | "executed" | "failed";

export interface ProposedAction {
  id: string;
  incident_id: string;
  action_type: string;
  parameters_json: Record<string, unknown>;
  risk_level: RiskLevel;
  status: ActionStatus;
  created_by_agent: string;
  rationale: string | null;
  created_at: string;
}

export interface Repository {
  id: string;
  workspace_id: string;
  provider: string;
  external_repo_id: string;
  name: string;
  configuration: Record<string, unknown>;
  enabled: boolean;
}

export type KnowledgeSourceType = "runbook" | "resolved_incident" | "documentation";
export type IngestionStatus = "pending" | "processing" | "completed" | "failed";

export interface KnowledgeSource {
  id: string;
  workspace_id: string;
  source_type: KnowledgeSourceType;
  title: string;
  version: number;
  ingestion_status: IngestionStatus;
}

export interface ReliabilityAnalytics {
  incident_count: number;
  open_incident_count: number;
  failure_categories: { category: string; count: number }[];
  mtta_minutes: number | null;
  mttr_minutes: number | null;
  workflow_failure_rate: number | null;
  range_start: string;
  range_end: string;
}

export interface AuditEvent {
  id: string;
  actor_type: string;
  actor_id: string | null;
  event_type: string;
  target_reference: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface AuditEventList {
  items: AuditEvent[];
  total: number;
}

export interface WorkspaceSettings {
  telegram_chat_id: string | null;
}
