from app.connectors.github_mock import SCENARIOS, MockGitHubConnector


def test_same_run_id_is_deterministic():
    """Timestamps are intentionally 'now'-based (a demo incident should look
    recent), so determinism is checked on the fields that must be stable for
    dedup/idempotency to behave sensibly, not the whole payload."""
    connector = MockGitHubConnector()
    first = connector.get_workflow_run("demo-org/demo-service", "1000")
    second = connector.get_workflow_run("demo-org/demo-service", "1000")
    for key in ("id", "head_sha", "conclusion", "_scenario"):
        assert first[key] == second[key]
    assert connector.get_workflow_logs("demo-org/demo-service", "1000") == connector.get_workflow_logs(
        "demo-org/demo-service", "1000"
    )


def test_different_run_ids_vary_across_scenarios():
    connector = MockGitHubConnector()
    scenarios_seen = {
        connector.get_workflow_run("demo-org/demo-service", str(i))["_scenario"] for i in range(50)
    }
    # With 5 scenarios and 50 samples, we should see more than just one.
    assert len(scenarios_seen) > 1
    assert scenarios_seen <= {s["key"] for s in SCENARIOS}


def test_create_issue_and_rerun_workflow_return_expected_shape():
    connector = MockGitHubConnector()
    issue = connector.create_issue("demo-org/demo-service", "Test issue", "Body text")
    assert issue["number"] > 0
    assert "demo-org/demo-service" in issue["html_url"]

    rerun = connector.rerun_workflow("demo-org/demo-service", "1234")
    assert rerun["run_id"] == "1234"
    assert rerun["status"] == "queued"
