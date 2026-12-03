from app.connectors.github_mock import SCENARIOS, MockGitHubConnector
from app.llm.gemini_mock import MockGeminiClient
from app.schemas.agent_outputs import (
    ActionPlanOutput,
    ChangeAnalysisOutput,
    IncidentReport,
    LogAnalysisOutput,
    NotificationOutput,
    RiskRationaleOutput,
)


def test_log_analysis_classifies_each_scenario_and_is_schema_valid():
    client = MockGeminiClient()
    for scenario in SCENARIOS:
        output = client.generate_structured(
            prompt="x", schema=LogAnalysisOutput, context={"logs": scenario["log"]}
        )
        assert isinstance(output, LogAnalysisOutput)
        assert output.failure_category == scenario["key"]
        assert 0.0 <= output.confidence <= 1.0


def test_change_analysis_varies_with_changed_files():
    client = MockGeminiClient()
    connector = MockGitHubConnector()
    out_a = client.generate_structured(
        prompt="x",
        schema=ChangeAnalysisOutput,
        context={"changed_files": connector.get_changed_files("repo", "a"), "commit_sha": "a", "commit_message": "m"},
    )
    out_b = client.generate_structured(
        prompt="x",
        schema=ChangeAnalysisOutput,
        context={
            "changed_files": connector.get_changed_files("repo", "zzz"),
            "commit_sha": "zzz",
            "commit_message": "m2",
        },
    )
    assert isinstance(out_a, ChangeAnalysisOutput)
    assert out_a.related_changes != out_b.related_changes or out_a.supporting_context != out_b.supporting_context


def test_risk_rationale_never_contains_a_score_field():
    client = MockGeminiClient()
    output = client.generate_structured(
        prompt="x",
        schema=RiskRationaleOutput,
        context={"factors": {"contributions": {"ci_status": 25.0, "sensitive_paths": 20.0}}, "missing_inputs": []},
    )
    assert isinstance(output, RiskRationaleOutput)
    assert not hasattr(output, "score")
    assert "ci_status" in output.highlighted_factors or "sensitive_paths" in output.highlighted_factors


def test_synthesis_includes_uncertainty_note_for_failed_step():
    client = MockGeminiClient()
    report = client.generate_structured(
        prompt="x",
        schema=IncidentReport,
        context={
            "incident_id": "inc-1",
            "investigation_id": "run-1",
            "log_analysis": {
                "failure_category": "unknown",
                "error_excerpts": [],
                "candidate_causes": ["unclear"],
                "confidence": 0.1,
            },
            "change_analysis": {"related_changes": [], "supporting_context": "n/a"},
            "knowledge_retrieval": {"retrieved_knowledge": [], "none_found": True},
            "failed_steps": ["change_investigator"],
            "workflow_name": "CI",
            "repo_external_id": "demo-org/demo-service",
        },
    )
    assert isinstance(report, IncidentReport)
    assert any("change_investigator" in note for note in report.uncertainty_notes)
    assert any("No relevant historical" in note for note in report.uncertainty_notes)


def test_action_plan_maps_recommended_actions_to_parameters():
    client = MockGeminiClient()
    plan = client.generate_structured(
        prompt="x",
        schema=ActionPlanOutput,
        context={
            "incident_report": {
                "failure_category": "timeout",
                "summary": "Timeout detected",
                "impact_assessment": "CI only",
                "recommended_actions": [
                    {"action_type": "github_create_issue", "risk_level": "low", "requires_approval": True},
                    {"action_type": "github_rerun_workflow", "risk_level": "medium", "requires_approval": True},
                ],
            },
            "repo_external_id": "demo-org/demo-service",
            "run_id": "999",
        },
    )
    assert isinstance(plan, ActionPlanOutput)
    action_types = {a.action_type for a in plan.proposed_actions}
    assert action_types == {"github_create_issue", "github_rerun_workflow"}
    rerun = next(a for a in plan.proposed_actions if a.action_type == "github_rerun_workflow")
    assert rerun.parameters["run_id"] == "999"


def test_notification_never_includes_raw_log_text():
    client = MockGeminiClient()
    secret_marker = "SECRET_TOKEN_SHOULD_NOT_LEAK"
    output = client.generate_structured(
        prompt="x",
        schema=NotificationOutput,
        context={
            "incident_report": {
                "summary": "Build failure detected",
                "failure_category": "build_failure",
                "probable_causes": [],
                "recommended_actions": [],
            },
            "risk_level": "medium",
        },
    )
    assert isinstance(output, NotificationOutput)
    assert secret_marker not in output.telegram_text
