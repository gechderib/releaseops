from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.agents.graph import NODE_ORDER, run_investigation
from app.agents.state import InvestigationState
from app.connectors.factory import get_github_connector
from app.models.action import ProposedAction
from app.models.evidence import Evidence
from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.models.investigation import (
    AgentStep,
    AgentStepStatus,
    InvestigationRun,
    InvestigationStatus,
)
from app.models.repository import Repository
from app.models.risk import RiskLevel
from app.services.evidence_service import collect_evidence, recent_failure_rate
from app.services.notification_service import notify_workspace

_NODE_OUTPUT_FIELD = {
    "coordinator": None,
    "log_investigator": "log_analysis",
    "change_investigator": "change_analysis",
    "knowledge_retriever": "knowledge_retrieval",
    "risk_analyst": "risk_assessment",
    "synthesis": "synthesis_report",
    "action_planner": "action_plan",
    "notification": "notification_payload",
}


def _find_or_create_incident(db: Session, repository: Repository, external_run_id: str) -> Incident:
    incident = (
        db.query(Incident)
        .filter_by(repository_id=repository.id, external_run_id=external_run_id)
        .first()
    )
    if incident is None:
        incident = Incident(
            workspace_id=repository.workspace_id,
            repository_id=repository.id,
            external_run_id=external_run_id,
            title=f"Workflow failure in {repository.name} (run {external_run_id})",
            status=IncidentStatus.INVESTIGATING,
            severity=IncidentSeverity.MEDIUM,
            first_seen_at=datetime.now(UTC),
        )
        db.add(incident)
        db.flush()
    else:
        incident.status = IncidentStatus.INVESTIGATING
    return incident


def investigate_workflow_failure(db: Session, *, repository: Repository, external_run_id: str) -> Incident:
    """The end-to-end P0 vertical slice (SRS Section 6.1): evidence collection
    -> LangGraph investigation -> persistence -> notification. Called both
    from the webhook's immediate background task and the scheduler's polling
    fallback/retry sweep (app/scheduler/jobs.py)."""
    incident = _find_or_create_incident(db, repository, external_run_id)

    run_row = InvestigationRun(
        incident_id=incident.id,
        status=InvestigationStatus.RUNNING,
        started_at=datetime.now(UTC),
    )
    db.add(run_row)
    db.flush()

    connector = get_github_connector()
    evidence = collect_evidence(
        connector, repo_external_id=repository.external_repo_id, run_id=external_run_id
    )

    db.add(
        Evidence(
            incident_id=incident.id,
            source_type="workflow_log",
            source_reference=f"run:{external_run_id}",
            excerpt=evidence["logs"][:4000],
            metadata_json={"workflow_name": evidence["workflow_name"]},
        )
    )
    if evidence["commit_sha"]:
        db.add(
            Evidence(
                incident_id=incident.id,
                source_type="commit",
                source_reference=evidence["commit_sha"],
                excerpt=evidence["commit_message"],
                metadata_json={"changed_files": evidence["changed_files"]},
            )
        )
    db.flush()

    state = InvestigationState(
        incident_id=str(incident.id),
        investigation_run_id=str(run_row.id),
        workspace_id=str(incident.workspace_id),
        repository_id=str(repository.id),
        repo_external_id=repository.external_repo_id,
        run_id=external_run_id,
        workflow_name=evidence["workflow_name"],
        logs=evidence["logs"],
        commit_sha=evidence["commit_sha"],
        commit_message=evidence["commit_message"],
        changed_files=evidence["changed_files"],
        ci_status=evidence["ci_status"],
        recent_failure_rate=recent_failure_rate(db, repository.id),
    )
    result = run_investigation(db, state)

    for node_name in NODE_ORDER:
        if node_name not in result.step_status:
            continue  # graph short-circuited before reaching this node
        field = _NODE_OUTPUT_FIELD[node_name]
        output = getattr(result, field) if field else None
        db.add(
            AgentStep(
                investigation_run_id=run_row.id,
                node_name=node_name,
                input_reference={},
                output_json=output,
                status=AgentStepStatus(result.step_status[node_name]),
                duration_ms=result.step_durations_ms.get(node_name),
            )
        )

    coordinator_failed = result.step_status.get("coordinator") == "failed"
    synthesis_failed = result.step_status.get("synthesis") == "failed"
    if coordinator_failed or synthesis_failed or not result.synthesis_report:
        run_row.status = InvestigationStatus.FAILED
        run_row.error_summary = "; ".join(result.step_errors.values()) or "Investigation failed"
        incident.status = IncidentStatus.OPEN
    else:
        run_row.report_json = result.synthesis_report
        proposed_actions = (result.action_plan or {}).get("proposed_actions", [])
        for action in proposed_actions:
            db.add(
                ProposedAction(
                    incident_id=incident.id,
                    action_type=action["action_type"],
                    parameters_json=action["parameters"],
                    risk_level=RiskLevel(action["risk_level"]),
                    rationale=action.get("rationale"),
                )
            )
        run_row.status = (
            InvestigationStatus.AWAITING_APPROVAL if proposed_actions else InvestigationStatus.COMPLETED
        )
        incident.status = (
            IncidentStatus.AWAITING_APPROVAL if proposed_actions else IncidentStatus.OPEN
        )
    run_row.completed_at = datetime.now(UTC)

    db.commit()
    db.refresh(incident)

    if result.notification_payload:
        notify_workspace(db, incident, result.notification_payload["telegram_text"])

    return incident
