"""Signal extraction for the deterministic risk engine (SRS Section 9).

Each `*_subscore` function returns (subscore in [0, 100], missing: bool).
`missing=True` means the input could not be derived from available data; the
caller substitutes a neutral default (50) and records it in `missing_inputs`
rather than silently treating it as safe or risky (SRS Section 18).
"""

import re
from typing import Any

# Reasonable defaults for a scaffold/demo -- not specified by the SRS, kept as
# named, tunable constants so they're easy to adjust once real data is observed.
SENSITIVE_PATH_PATTERNS = [
    re.compile(r"auth", re.IGNORECASE),
    re.compile(r"payment", re.IGNORECASE),
    re.compile(r"billing", re.IGNORECASE),
    re.compile(r"(^|/)deploy", re.IGNORECASE),
    re.compile(r"migrat", re.IGNORECASE),
    re.compile(r"\.github/workflows", re.IGNORECASE),
    re.compile(r"(^|/)(config|settings)\.", re.IGNORECASE),
    re.compile(r"docker-compose|Dockerfile", re.IGNORECASE),
]

DEPENDENCY_FILE_PATTERNS = [
    re.compile(r"requirements.*\.txt$"),
    re.compile(r"pyproject\.toml$"),
    re.compile(r"uv\.lock$"),
    re.compile(r"package\.json$"),
    re.compile(r"package-lock\.json$"),
    re.compile(r"Gemfile(\.lock)?$"),
    re.compile(r"go\.(mod|sum)$"),
]

TEST_FILE_PATTERNS = [
    re.compile(r"(^|/)tests?/"),
    re.compile(r"_test\.\w+$"),
    re.compile(r"\.test\.\w+$"),
    re.compile(r"(^|/)test_.*\.\w+$"),
]

CHANGE_SIZE_SMALL_THRESHOLD = 5
CHANGE_SIZE_LARGE_THRESHOLD = 30


def ci_status_subscore(ci_status: str | None) -> tuple[float, bool]:
    if ci_status is None:
        return 50.0, True
    mapping = {"failure": 100.0, "pending": 60.0, "unstable": 80.0, "success": 0.0}
    return mapping.get(ci_status.lower(), 50.0), False


def change_size_subscore(changed_file_count: int | None) -> tuple[float, bool]:
    if changed_file_count is None:
        return 50.0, True
    if changed_file_count <= CHANGE_SIZE_SMALL_THRESHOLD:
        return 10.0, False
    if changed_file_count <= CHANGE_SIZE_LARGE_THRESHOLD:
        return 50.0, False
    return 100.0, False


def sensitive_paths_subscore(changed_file_paths: list[str] | None) -> tuple[float, bool]:
    if changed_file_paths is None:
        return 50.0, True
    hits = sum(
        1 for path in changed_file_paths if any(p.search(path) for p in SENSITIVE_PATH_PATTERNS)
    )
    if hits == 0:
        return 0.0, False
    if hits == 1:
        return 60.0, False
    return 100.0, False


def recent_history_subscore(recent_failure_rate: float | None) -> tuple[float, bool]:
    if recent_failure_rate is None:
        return 50.0, True
    return max(0.0, min(100.0, recent_failure_rate * 100)), False


def dependency_changes_subscore(changed_file_paths: list[str] | None) -> tuple[float, bool]:
    if changed_file_paths is None:
        return 50.0, True
    changed = any(any(p.search(path) for p in DEPENDENCY_FILE_PATTERNS) for path in changed_file_paths)
    return (80.0, False) if changed else (0.0, False)


def test_coverage_subscore(changed_file_paths: list[str] | None) -> tuple[float, bool]:
    if changed_file_paths is None:
        return 50.0, True
    code_files = [p for p in changed_file_paths if not any(t.search(p) for t in TEST_FILE_PATTERNS)]
    test_files = [p for p in changed_file_paths if any(t.search(p) for t in TEST_FILE_PATTERNS)]
    if not code_files:
        return 0.0, False  # test-only or no-code change: no coverage risk
    ratio = len(test_files) / len(code_files)
    if ratio >= 0.5:
        return 10.0, False
    if ratio > 0:
        return 50.0, False
    return 90.0, False


def extract_inputs_from_evidence(
    *,
    ci_status: str | None,
    changed_files: list[dict[str, Any]] | None,
    recent_failure_rate: float | None,
) -> dict[str, Any]:
    """Normalizes raw connector/evidence data into the flat signal inputs the
    scoring functions expect."""
    paths = [f["filename"] for f in changed_files] if changed_files is not None else None
    return {
        "ci_status": ci_status,
        "changed_file_count": len(changed_files) if changed_files is not None else None,
        "changed_file_paths": paths,
        "recent_failure_rate": recent_failure_rate,
    }
