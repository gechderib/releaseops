"""Deterministic release risk scoring (SRS Section 9). No LLM involved -- the
AI layer only adds a separate rationale (app.schemas.agent_outputs.RiskRationaleOutput)
and must not be able to alter the numbers computed here.
"""

from typing import Any

from app.models.risk import RiskLevel
from app.risk_engine.factors import (
    change_size_subscore,
    ci_status_subscore,
    dependency_changes_subscore,
    recent_history_subscore,
    sensitive_paths_subscore,
    test_coverage_subscore,
)

# SRS Section 9 weights.
WEIGHTS: dict[str, float] = {
    "ci_status": 0.25,
    "change_size": 0.15,
    "sensitive_paths": 0.20,
    "recent_history": 0.15,
    "dependency_changes": 0.10,
    "test_coverage": 0.15,
}

LOW_MAX = 29
MEDIUM_MAX = 59


def _level_for(score: int) -> RiskLevel:
    if score <= LOW_MAX:
        return RiskLevel.LOW
    if score <= MEDIUM_MAX:
        return RiskLevel.MEDIUM
    return RiskLevel.HIGH


def compute_score(inputs: dict[str, Any]) -> dict[str, Any]:
    """inputs: output of app.risk_engine.factors.extract_inputs_from_evidence."""
    subscores: dict[str, float] = {}
    missing: list[str] = []

    ci_sub, ci_missing = ci_status_subscore(inputs.get("ci_status"))
    subscores["ci_status"] = ci_sub
    if ci_missing:
        missing.append("ci_status")

    size_sub, size_missing = change_size_subscore(inputs.get("changed_file_count"))
    subscores["change_size"] = size_sub
    if size_missing:
        missing.append("change_size")

    sens_sub, sens_missing = sensitive_paths_subscore(inputs.get("changed_file_paths"))
    subscores["sensitive_paths"] = sens_sub
    if sens_missing:
        missing.append("sensitive_paths")

    hist_sub, hist_missing = recent_history_subscore(inputs.get("recent_failure_rate"))
    subscores["recent_history"] = hist_sub
    if hist_missing:
        missing.append("recent_history")

    dep_sub, dep_missing = dependency_changes_subscore(inputs.get("changed_file_paths"))
    subscores["dependency_changes"] = dep_sub
    if dep_missing:
        missing.append("dependency_changes")

    test_sub, test_missing = test_coverage_subscore(inputs.get("changed_file_paths"))
    subscores["test_coverage"] = test_sub
    if test_missing:
        missing.append("test_coverage")

    contributions = {name: WEIGHTS[name] * subscores[name] for name in WEIGHTS}
    total = round(sum(contributions.values()))
    total = max(0, min(100, total))
    level = _level_for(total)

    return {
        "score": total,
        "level": level,
        "factors_json": {
            "weights": WEIGHTS,
            "subscores": subscores,
            "contributions": contributions,
            "missing_inputs": missing,
        },
        "missing_inputs": missing,
    }
