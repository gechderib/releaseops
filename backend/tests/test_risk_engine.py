from app.models.risk import RiskLevel
from app.risk_engine.factors import extract_inputs_from_evidence
from app.risk_engine.scoring import compute_score


def test_all_missing_inputs_defaults_to_neutral_medium():
    inputs = extract_inputs_from_evidence(ci_status=None, changed_files=None, recent_failure_rate=None)
    result = compute_score(inputs)
    assert result["score"] == 50
    assert result["level"] == RiskLevel.MEDIUM
    assert set(result["factors_json"]["missing_inputs"]) == {
        "ci_status",
        "change_size",
        "sensitive_paths",
        "recent_history",
        "dependency_changes",
        "test_coverage",
    }


def test_clean_small_passing_change_is_low_risk():
    inputs = extract_inputs_from_evidence(
        ci_status="success",
        changed_files=[{"filename": "tests/test_widgets.py", "additions": 2, "deletions": 1}],
        recent_failure_rate=0.0,
    )
    result = compute_score(inputs)
    assert result["level"] == RiskLevel.LOW
    assert result["factors_json"]["missing_inputs"] == []


def test_sensitive_path_and_failing_ci_push_score_up():
    inputs = extract_inputs_from_evidence(
        ci_status="failure",
        changed_files=[{"filename": "app/auth/login.py"}, {"filename": "migrations/0001_init.py"}],
        recent_failure_rate=0.5,
    )
    result = compute_score(inputs)
    assert result["level"] in (RiskLevel.MEDIUM, RiskLevel.HIGH)
    assert result["factors_json"]["subscores"]["sensitive_paths"] == 100.0
    assert result["factors_json"]["subscores"]["ci_status"] == 100.0


def test_score_never_exceeds_bounds():
    inputs = extract_inputs_from_evidence(
        ci_status="failure",
        changed_files=[{"filename": f"app/auth/f{i}.py"} for i in range(50)],
        recent_failure_rate=1.0,
    )
    result = compute_score(inputs)
    assert 0 <= result["score"] <= 100


def test_weights_sum_to_one():
    from app.risk_engine.scoring import WEIGHTS

    assert round(sum(WEIGHTS.values()), 6) == 1.0
