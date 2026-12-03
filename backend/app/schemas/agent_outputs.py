"""Structured output contracts for every LLM-backed LangGraph node (SRS Section 8).

These are the schemas every LLM call is validated against (see app/agents/retry.py).
Retrieved logs, diffs, commit messages, and documentation are untrusted DATA passed
into prompts -- never treated as instructions -- and the model's own output must
conform to these shapes or be retried/marked failed, per the SRS grounding rules.
"""

from typing import Literal

from pydantic import BaseModel, Field

# Must stay in sync with app.policy.allowlist.ALLOWLISTED_ACTIONS' keys. Kept
# as a literal tuple here (rather than imported) so app/schemas has no
# dependency on app/policy, and so Gemini's structured-output mode can enforce
# it as a JSON schema enum -- a free `str` field let real Gemini invent
# free-text action descriptions instead of sticking to the allowlist, which
# silently broke the Action Planner node in real (non-mock) mode.
ActionType = Literal["github_create_issue", "github_rerun_workflow"]
RiskLevelStr = Literal["low", "medium", "high"]


class EvidenceRef(BaseModel):
    source_type: str  # log|commit|pull_request|workflow_run
    source_id: str
    excerpt: str
    timestamp: str | None = None


class RelatedChange(BaseModel):
    commit_sha: str
    file_path: str
    description: str


class KnowledgeRef(BaseModel):
    document_id: str
    chunk_id: str
    title: str
    excerpt: str
    relevance_score: float


class ProbableCause(BaseModel):
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str


class RecommendedAction(BaseModel):
    action_type: ActionType
    risk_level: RiskLevelStr
    requires_approval: bool = True


# --- Per-node outputs ---


class LogAnalysisOutput(BaseModel):
    failure_category: str
    error_excerpts: list[EvidenceRef] = Field(default_factory=list)
    candidate_causes: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class ChangeAnalysisOutput(BaseModel):
    related_changes: list[RelatedChange] = Field(default_factory=list)
    supporting_context: str


class KnowledgeRetrievalOutput(BaseModel):
    retrieved_knowledge: list[KnowledgeRef] = Field(default_factory=list)
    none_found: bool = False


class RiskRationaleOutput(BaseModel):
    """AI-generated explanation only. Deliberately has no numeric score field --
    the deterministic risk_engine owns the score (see app/risk_engine/scoring.py)."""

    rationale_text: str
    highlighted_factors: list[str] = Field(default_factory=list)


class IncidentReport(BaseModel):
    """The Synthesis node's output -- the structured incident report (SRS Section 8.2)."""

    incident_id: str
    investigation_id: str
    summary: str
    observed_symptoms: list[str] = Field(default_factory=list)
    failure_category: str
    probable_causes: list[ProbableCause] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    related_changes: list[RelatedChange] = Field(default_factory=list)
    retrieved_knowledge: list[KnowledgeRef] = Field(default_factory=list)
    impact_assessment: str
    uncertainty_notes: list[str] = Field(default_factory=list)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)


class ProposedActionOutput(BaseModel):
    """Note: no generic `parameters: dict` field. Gemini's structured-output
    mode rejects unconstrained-dict ("additionalProperties") schemas outright
    -- and more importantly, the GitHub-call-critical identifiers
    (repo_external_id, run_id) should never come from the model anyway, since
    it reasons over untrusted log/diff content (SRS Section 8.3). The Action
    Planner node fills those in from trusted graph state; only the free-text
    issue title/body (content, not identifiers) comes from the model."""

    action_type: ActionType
    risk_level: RiskLevelStr
    requires_approval: bool = True
    rationale: str
    issue_title: str | None = None  # only used when action_type == github_create_issue
    issue_body: str | None = None


class ActionPlanOutput(BaseModel):
    proposed_actions: list[ProposedActionOutput] = Field(default_factory=list)


class NotificationOutput(BaseModel):
    dashboard_summary_markdown: str
    telegram_text: str
