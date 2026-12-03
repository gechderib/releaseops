"""Structured output contracts for every LLM-backed LangGraph node (SRS Section 8).

These are the schemas every LLM call is validated against (see app/agents/retry.py).
Retrieved logs, diffs, commit messages, and documentation are untrusted DATA passed
into prompts -- never treated as instructions -- and the model's own output must
conform to these shapes or be retried/marked failed, per the SRS grounding rules.
"""

from pydantic import BaseModel, Field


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
    action_type: str
    risk_level: str  # low|medium|high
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
    action_type: str
    parameters: dict = Field(default_factory=dict)
    risk_level: str
    requires_approval: bool = True
    rationale: str


class ActionPlanOutput(BaseModel):
    proposed_actions: list[ProposedActionOutput] = Field(default_factory=list)


class NotificationOutput(BaseModel):
    dashboard_summary_markdown: str
    telegram_text: str
