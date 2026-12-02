"""Release policy refuses missing, stale, failed, and unfinished CI evidence."""
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("release_beta", Path(__file__).resolve().parents[1] / "scripts/release_beta.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
SHA = "a" * 40


def record(**changes):
    return dict(head_sha=SHA, head_branch="main", event="push", path=".github/workflows/ci.yml",
                run_number=1, run_attempt=1, status="completed", conclusion="success", html_url="https://github.com/example/run") | changes


def test_release_accepts_exact_success():
    assert release.successful_run({"workflow_runs": [record()]}, SHA).startswith("https://")


@pytest.mark.parametrize("changes", [dict(head_sha="b"*40), dict(head_branch="feature"),
    dict(event="pull_request"), dict(path="other.yml"), dict(status="in_progress"),
    dict(conclusion="failure"), dict(conclusion="cancelled"), dict(conclusion="skipped")])
def test_release_refuses_unproven_build(changes):
    with pytest.raises(RuntimeError):
        release.successful_run({"workflow_runs": [record(**changes)]}, SHA)


def test_release_refuses_failed_rerun_even_after_old_success():
    with pytest.raises(RuntimeError):
        release.successful_run({"workflow_runs": [record(), record(run_attempt=2, conclusion="failure")]}, SHA)


def test_release_refuses_missing_evidence():
    with pytest.raises(RuntimeError):
        release.successful_run({}, SHA)


def test_release_rejects_invalid_sha_without_network():
    with pytest.raises(ValueError):
        release.verify_ci("main")
