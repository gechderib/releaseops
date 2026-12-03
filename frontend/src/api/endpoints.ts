import { apiRequest } from "./client";
import type {
  AuditEventList,
  Incident,
  IncidentDetail,
  IncidentListResponse,
  IncidentTimeline,
  InvestigationRun,
  KnowledgeSource,
  ProposedAction,
  ReliabilityAnalytics,
  Repository,
  RiskAssessment,
  User,
  WorkspaceSettings,
} from "./types";

export const auth = {
  login: (email: string, password: string) =>
    apiRequest<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      body: { email, password },
    }),
  me: () => apiRequest<User>("/auth/me"),
};

export const incidents = {
  list: (params: { status?: string; severity?: string; page?: number; page_size?: number } = {}) =>
    apiRequest<IncidentListResponse>("/incidents", { params }),
  get: (id: string) => apiRequest<IncidentDetail>(`/incidents/${id}`),
  timeline: (id: string) => apiRequest<IncidentTimeline>(`/incidents/${id}/timeline`),
  investigate: (id: string, forceRerun = false) =>
    apiRequest<InvestigationRun>(`/incidents/${id}/investigate`, {
      method: "POST",
      body: { force_rerun: forceRerun },
    }),
  feedback: (id: string, useful: boolean, confirmedRootCause?: string) =>
    apiRequest<IncidentDetail>(`/incidents/${id}/feedback`, {
      method: "POST",
      body: { useful, confirmed_root_cause: confirmedRootCause },
    }),
};

export const investigations = {
  get: (runId: string) => apiRequest<InvestigationRun>(`/investigations/${runId}`),
};

export const repositories = {
  list: () => apiRequest<Repository[]>("/repositories"),
  create: (data: { provider: string; external_repo_id: string; name: string }) =>
    apiRequest<Repository>("/repositories", { method: "POST", body: data }),
};

export const risk = {
  assess: (repositoryId: string, number: number, pullRequestRef?: string) =>
    apiRequest<RiskAssessment>(`/pull-requests/${repositoryId}/${number}/risk-assessment`, {
      method: "POST",
      body: pullRequestRef ? { pull_request_ref: pullRequestRef } : {},
    }),
};

export const actions = {
  list: (params: { status?: string; incident_id?: string } = {}) =>
    apiRequest<ProposedAction[]>("/actions", { params }),
  approve: (id: string, comment?: string) =>
    apiRequest<ProposedAction>(`/actions/${id}/approve`, { method: "POST", body: { comment } }),
  reject: (id: string, comment?: string) =>
    apiRequest<ProposedAction>(`/actions/${id}/reject`, { method: "POST", body: { comment } }),
};

export const analytics = {
  reliability: (days = 30) => apiRequest<ReliabilityAnalytics>("/analytics/reliability", { params: { days } }),
};

export const knowledge = {
  list: () => apiRequest<KnowledgeSource[]>("/knowledge/sources"),
  create: (data: { source_type: string; title: string; raw_text: string }) =>
    apiRequest<KnowledgeSource>("/knowledge/sources", { method: "POST", body: data }),
};

export const workspace = {
  getSettings: () => apiRequest<WorkspaceSettings>("/workspace/settings"),
  updateSettings: (data: Partial<WorkspaceSettings>) =>
    apiRequest<WorkspaceSettings>("/workspace/settings", { method: "PATCH", body: data }),
};

export const audit = {
  list: (page = 1, pageSize = 50) =>
    apiRequest<AuditEventList>("/audit-events", { params: { page, page_size: pageSize } }),
};

export type { Incident };
