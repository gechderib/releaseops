"""Mock Gemini client: rule-based heuristics over the (mocked) evidence, not
static fixtures. Produces schema-valid output that varies with its input so a
demo walking through several incidents looks real, while staying reproducible
for the same incident (the heuristics are pure functions of `context`).
"""

import re
from typing import Any, TypeVar

from pydantic import BaseModel

from app.llm.base import LLMClient
from app.schemas.agent_outputs import (
    ActionPlanOutput,
    ChangeAnalysisOutput,
    EvidenceRef,
    IncidentReport,
    LogAnalysisOutput,
    NotificationOutput,
    ProbableCause,
    ProposedActionOutput,
    RecommendedAction,
    RelatedChange,
    RiskRationaleOutput,
)

T = TypeVar("T", bound=BaseModel)

_CATEGORY_CAUSES = {
    "test_failure": [
        "A recent code change altered behavior that an existing test asserts on",
        "Test expectations are stale relative to intended business logic",
    ],
    "build_failure": [
        "A type or interface change was not propagated to all call sites",
        "A compile-time contract between modules was broken by a recent edit",
    ],
    "timeout": [
        "A dependent service did not become healthy within the configured window",
        "Infrastructure/resource contention slowed startup beyond the timeout",
    ],
    "dependency_resolution_failure": [
        "A dependency bump introduced an incompatible transitive version constraint",
        "Lockfile is out of sync with the manifest after a manual edit",
    ],
    "flaky_test": [
        "The test relies on timing/ordering assumptions that do not always hold",
        "Shared state between test runs is not fully isolated",
    ],
    "unknown": [
        "Insufficient log signal to identify a specific cause",
    ],
}

_CATEGORY_PATTERNS = [
    # More specific patterns first: a flaky-test log still contains "FAILED"/
    # "pytest", so it must be checked before the generic test_failure pattern.
    ("flaky_test", re.compile(r"intermittently|flaky", re.IGNORECASE)),
    ("dependency_resolution_failure", re.compile(r"conflicting dependencies|ERESOLVE", re.IGNORECASE)),
    ("timeout", re.compile(r"timed out|timeout", re.IGNORECASE)),
    ("build_failure", re.compile(r"error TS\d+|Process completed with exit code 2", re.IGNORECASE)),
    ("test_failure", re.compile(r"AssertionError|FAILED|pytest", re.IGNORECASE)),
]


def _classify_logs(logs: str) -> str:
    for category, pattern in _CATEGORY_PATTERNS:
        if pattern.search(logs):
            return category
    return "unknown"


def _error_lines(logs: str, limit: int = 5) -> list[str]:
    keywords = ("error", "failed", "exception", "timeout", "timed out")
    lines = [
        line.strip()
        for line in logs.splitlines()
        if line.strip() and any(k in line.lower() for k in keywords)
    ]
    return lines[:limit] or logs.strip().splitlines()[-limit:]


class MockGeminiClient(LLMClient):
    def generate_structured(self, *, prompt: str, schema: type[T], context: dict[str, Any]) -> T:
        if schema is LogAnalysisOutput:
            return self._log_analysis(context)
        if schema is ChangeAnalysisOutput:
            return self._change_analysis(context)
        if schema is RiskRationaleOutput:
            return self._risk_rationale(context)
        if schema is IncidentReport:
            return self._synthesis(context)
        if schema is ActionPlanOutput:
            return self._action_plan(context)
        if schema is NotificationOutput:
            return self._notification(context)
        raise ValueError(f"MockGeminiClient has no heuristic for schema {schema!r}")

    def _log_analysis(self, context: dict[str, Any]) -> LogAnalysisOutput:
        logs: str = context.get("logs", "")
        category = _classify_logs(logs)
        excerpts = [
            EvidenceRef(source_type="log", source_id=context.get("evidence_source_id", "workflow_log"), excerpt=line)
            for line in _error_lines(logs)
        ]
        causes = _CATEGORY_CAUSES.get(category, _CATEGORY_CAUSES["unknown"])
        confidence = 0.75 if category != "unknown" else 0.3
        return LogAnalysisOutput(
            failure_category=category,
            error_excerpts=excerpts,
            candidate_causes=causes,
            confidence=confidence,
        )

    def _change_analysis(self, context: dict[str, Any]) -> ChangeAnalysisOutput:
        changed_files: list[dict[str, Any]] = context.get("changed_files", [])
        commit_sha: str = context.get("commit_sha", "unknown")
        related = [
            RelatedChange(
                commit_sha=commit_sha,
                file_path=f["filename"],
                description=(
                    f"Modified {f['filename']} "
                    f"(+{f.get('additions', 0)}/-{f.get('deletions', 0)} lines)"
                ),
            )
            for f in changed_files
        ]
        commit_message = context.get("commit_message", "")
        supporting_context = (
            f"Commit {commit_sha[:7]} ('{commit_message}') touched "
            f"{len(changed_files)} file(s) shortly before the failure; "
            "timing suggests a plausible but unconfirmed relationship."
        )
        return ChangeAnalysisOutput(related_changes=related, supporting_context=supporting_context)

    def _risk_rationale(self, context: dict[str, Any]) -> RiskRationaleOutput:
        factors: dict[str, Any] = context.get("factors", {})
        missing: list[str] = context.get("missing_inputs", [])
        contributions = factors.get("contributions", {})
        top = sorted(contributions.items(), key=lambda kv: kv[1], reverse=True)[:3]
        highlighted = [name for name, _ in top]
        parts = [f"{name.replace('_', ' ')} contributed {value:.0f} points" for name, value in top]
        if parts:
            rationale = "Primary drivers of this risk score: " + "; ".join(parts) + "."
        else:
            rationale = "No significant risk factors identified."
        if missing:
            rationale += f" Note: {', '.join(missing)} could not be evaluated and used a neutral default."
        return RiskRationaleOutput(rationale_text=rationale, highlighted_factors=highlighted)

    def _synthesis(self, context: dict[str, Any]) -> IncidentReport:
        log_analysis: dict = context["log_analysis"]
        change_analysis: dict = context["change_analysis"]
        knowledge: dict = context["knowledge_retrieval"]
        failed_steps: list[str] = context.get("failed_steps", [])

        category = log_analysis["failure_category"]
        top_cause = (log_analysis["candidate_causes"] or ["unknown"])[0]
        summary = f"{category.replace('_', ' ').title()} detected: {top_cause}."

        probable_causes = [
            ProbableCause(
                description=cause,
                confidence=log_analysis["confidence"],
                rationale=change_analysis["supporting_context"],
            )
            for cause in log_analysis["candidate_causes"]
        ]
        evidence = [EvidenceRef(**e) for e in log_analysis["error_excerpts"]]
        related_changes = [RelatedChange(**c) for c in change_analysis["related_changes"]]
        retrieved_knowledge = knowledge.get("retrieved_knowledge", [])

        uncertainty_notes = []
        if category == "unknown":
            uncertainty_notes.append("Log signal was insufficient to confidently classify this failure.")
        if knowledge.get("none_found"):
            uncertainty_notes.append("No relevant historical incidents or runbooks were found.")
        for step in failed_steps:
            uncertainty_notes.append(f"The '{step}' analysis step failed; this report is based on partial evidence.")

        recommended_actions = [
            RecommendedAction(action_type="github_create_issue", risk_level="low", requires_approval=True)
        ]
        if category in ("timeout", "dependency_resolution_failure"):
            recommended_actions.append(
                RecommendedAction(action_type="github_rerun_workflow", risk_level="medium", requires_approval=True)
            )

        return IncidentReport(
            incident_id=context["incident_id"],
            investigation_id=context["investigation_id"],
            summary=summary,
            observed_symptoms=[
                line.excerpt if isinstance(line, EvidenceRef) else line["excerpt"]
                for line in log_analysis["error_excerpts"]
            ],
            failure_category=category,
            probable_causes=probable_causes,
            evidence=evidence,
            related_changes=related_changes,
            retrieved_knowledge=retrieved_knowledge,
            impact_assessment=(
                f"Affects the '{context.get('workflow_name', 'CI')}' workflow on "
                f"{context.get('repo_external_id', 'the repository')}; no evidence of production impact beyond CI."
            ),
            uncertainty_notes=uncertainty_notes,
            recommended_actions=recommended_actions,
        )

    def _action_plan(self, context: dict[str, Any]) -> ActionPlanOutput:
        report: dict = context["incident_report"]
        repo_external_id = context["repo_external_id"]
        run_id = context["run_id"]
        actions: list[ProposedActionOutput] = []
        for rec in report["recommended_actions"]:
            if rec["action_type"] == "github_create_issue":
                actions.append(
                    ProposedActionOutput(
                        action_type="github_create_issue",
                        parameters={
                            "repo_external_id": repo_external_id,
                            "title": (
                                f"[ReleaseOps] {report['failure_category'].replace('_', ' ').title()} "
                                f"in {repo_external_id}"
                            ),
                            "body": report["summary"] + "\n\n" + report["impact_assessment"],
                        },
                        risk_level=rec["risk_level"],
                        requires_approval=rec["requires_approval"],
                        rationale=f"Creates a tracking issue for the detected {report['failure_category']}.",
                    )
                )
            elif rec["action_type"] == "github_rerun_workflow":
                actions.append(
                    ProposedActionOutput(
                        action_type="github_rerun_workflow",
                        parameters={"repo_external_id": repo_external_id, "run_id": run_id},
                        risk_level=rec["risk_level"],
                        requires_approval=rec["requires_approval"],
                        rationale="Re-runs the failed workflow; appropriate for transient/environmental failures.",
                    )
                )
        return ActionPlanOutput(proposed_actions=actions)

    def _notification(self, context: dict[str, Any]) -> NotificationOutput:
        report: dict = context["incident_report"]
        risk_level = context.get("risk_level")
        dashboard_md = (
            f"### {report['summary']}\n\n"
            f"- Failure category: `{report['failure_category']}`\n"
            f"- Probable causes: {len(report['probable_causes'])}\n"
            f"- Recommended actions: {len(report['recommended_actions'])} (pending approval)\n"
        )
        telegram_text = (
            f"🔎 ReleaseOps incident: {report['summary']}\n"
            f"Category: {report['failure_category']}\n"
            + (f"Risk: {risk_level}\n" if risk_level else "")
            + "Open the dashboard to review evidence and approve recommended actions."
        )
        return NotificationOutput(dashboard_summary_markdown=dashboard_md, telegram_text=telegram_text)
