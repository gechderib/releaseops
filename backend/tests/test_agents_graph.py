import os
import uuid

import pytest

from app.agents.graph import run_investigation
from app.agents.state import InvestigationState
from app.schemas.agent_outputs import IncidentReport

requires_gemini = pytest.mark.skipif(
    not os.environ.get("GEMINI_API_KEY"),
    reason="Full graph run needs a real GEMINI_API_KEY (real-integrations-only build, no mock LLM).",
)


def _build_state(run_id: str) -> InvestigationState:
    """Inline fixture evidence (no connector involved) -- this build has no
    mock GitHub connector; the graph's own LLM/embedding calls are real."""
    return InvestigationState(
        incident_id=str(uuid.uuid4()),
        investigation_run_id=str(uuid.uuid4()),
        workspace_id=str(uuid.uuid4()),
        repository_id=str(uuid.uuid4()),
        repo_external_id="demo-org/demo-service",
        run_id=run_id,
        logs=(
            "Run pytest tests/\n"
            "=========================== FAILURES ===========================\n"
            "___________________ test_checkout_calculates_total ___________________\n"
            "    def test_checkout_calculates_total():\n"
            ">       assert total == Decimal('42.00')\n"
            "E       AssertionError: assert Decimal('41.50') == Decimal('42.00')\n"
            "tests/test_checkout.py:88: AssertionError\n"
            "=========================== 1 failed, 142 passed in 38.21s ==========\n"
            "Error: Process completed with exit code 1.\n"
        ),
        commit_sha="a" * 40,
        commit_message="Adjust bulk discount rounding for checkout totals",
        changed_files=[
            {"filename": "app/pricing/discounts.py", "status": "modified", "additions": 18, "deletions": 4},
            {"filename": "tests/test_checkout.py", "status": "modified", "additions": 3, "deletions": 0},
        ],
        ci_status="failure",
        recent_failure_rate=0.1,
    )


@requires_gemini
def test_full_graph_produces_valid_incident_report(db):
    state = _build_state("424242")
    result = run_investigation(db, state)

    assert all(status == "completed" for status in result.step_status.values())
    assert result.synthesis_report is not None
    # Round-trips through the exact SRS Section 8 structured-output contract.
    report = IncidentReport.model_validate(result.synthesis_report)
    assert report.failure_category != ""
    assert len(report.probable_causes) > 0
    assert len(report.recommended_actions) > 0

    assert result.action_plan is not None
    assert len(result.action_plan["proposed_actions"]) > 0
    for action in result.action_plan["proposed_actions"]:
        # The GitHub-call identifiers must come from trusted graph state, not
        # from the model -- see app.agents.nodes.action_planner._build_parameters.
        assert action["parameters"]["repo_external_id"] == state.repo_external_id
        if action["action_type"] == "github_rerun_workflow":
            assert action["parameters"]["run_id"] == state.run_id
    assert result.notification_payload is not None
    assert result.notification_payload["telegram_text"]


def test_coordinator_failure_short_circuits_the_graph(db):
    """No API key needed: coordinator fails on empty logs before any LLM or
    GitHub call is made, so this exercises the graph without hitting Gemini."""
    state = InvestigationState(
        incident_id=str(uuid.uuid4()),
        investigation_run_id=str(uuid.uuid4()),
        workspace_id=str(uuid.uuid4()),
        repository_id=str(uuid.uuid4()),
        repo_external_id="demo-org/demo-service",
        run_id="no-logs",
        logs="",
    )
    result = run_investigation(db, state)

    assert result.step_status == {"coordinator": "failed"}
    assert result.synthesis_report is None
    assert result.action_plan is None
