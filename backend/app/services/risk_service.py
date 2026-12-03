from sqlalchemy.orm import Session

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.connectors.factory import get_github_connector
from app.llm.factory import get_llm_client
from app.models.repository import Repository
from app.models.risk import RiskAssessment
from app.risk_engine.factors import extract_inputs_from_evidence
from app.risk_engine.scoring import compute_score
from app.schemas.agent_outputs import RiskRationaleOutput
from app.services.evidence_service import recent_failure_rate


def assess_pull_request_risk(db: Session, *, repository: Repository, pull_request_ref: str) -> RiskAssessment:
    """SRS Section 6.2 / FR-10: explainable release risk for a pull request,
    independent of any failing CI run. Reuses the same deterministic
    risk_engine as the investigation graph's Risk Analyst node."""
    connector = get_github_connector()
    changed_files = connector.get_changed_files(repository.external_repo_id, pull_request_ref)
    inputs = extract_inputs_from_evidence(
        ci_status=None,  # not meaningfully known pre-merge in this MVP -- honestly reported as missing
        changed_files=changed_files,
        recent_failure_rate=recent_failure_rate(db, repository.id),
    )
    result = compute_score(inputs)

    try:
        rationale = generate_with_retry(
            get_llm_client(),
            prompt=(
                "You are the Risk Analyst. Explain, in plain language, which risk "
                "factors contributed most to this pull request's release risk "
                "score. Do not invent a different score -- only explain the "
                "given factors."
            ),
            schema=RiskRationaleOutput,
            context={"factors": result["factors_json"], "missing_inputs": result["missing_inputs"]},
        )
        ai_rationale = rationale.rationale_text
    except NodeExecutionError:
        ai_rationale = None

    assessment = RiskAssessment(
        repository_id=repository.id,
        pull_request_ref=pull_request_ref,
        score=result["score"],
        level=result["level"],
        factors_json=result["factors_json"],
        ai_rationale=ai_rationale,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment
