"""CI-gated, code-only upgrade of the existing Lightsail installation.

Run on the existing host as root after checking that the account still uses
authorized free credits. No resources, plans, ports or credentials are created.
Schema/dependency changes are deliberately refused by this narrow upgrade tool.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time
from urllib.request import Request, urlopen

REPO = "SamarthThakor/smart-campus-parking"
ROOT = Path("/opt/smart-campus-parking")
SERVICE = "smart-campus-parking"


def successful_run(payload, sha):
    runs = [r for r in payload.get("workflow_runs", [])
            if r.get("head_sha") == sha and r.get("head_branch") == "main"
            and r.get("event") == "push" and r.get("path") == ".github/workflows/ci.yml"]
    if not runs:
        raise RuntimeError("No main-branch CI run exists for this exact commit.")
    latest = max(runs, key=lambda r: (r["run_number"], r.get("run_attempt", 1)))
    if latest.get("status") != "completed" or latest.get("conclusion") != "success":
        raise RuntimeError("Latest CI run has not passed; release refused.")
    return latest["html_url"]


def verify_ci(sha):
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Provide a full lowercase commit SHA.")
    request = Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/ci.yml/runs?head_sha={sha}&event=push&branch=main&per_page=100",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "SmartCampusParking-release"},
    )
    with urlopen(request, timeout=20) as response:
        return successful_run(json.load(response), sha)


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def health():
    for _ in range(20):
        try:
            # Host matches the existing production TRUSTED_HOSTS configuration.
            req = Request("http://127.0.0.1:8000/api/health",
                          headers={"Host": "smartcampusparking.34-233-200-219.sslip.io"})
            with urlopen(req, timeout=2) as response:
                if response.status == 200 and json.load(response) == {"status": "ok"}:
                    return True
        except (OSError, ValueError):
            pass
        time.sleep(1)
    return False


def deploy(sha):
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        raise RuntimeError("Run on the existing Linux host as root.")
    ci_url = verify_ci(sha)  # Network/API failures stop before any service change.
    if run("git", "remote", "get-url", "origin") != f"https://github.com/{REPO}.git":
        raise RuntimeError("Unexpected repository remote.")
    if run("git", "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Tracked host files have local changes; preserve and inspect them.")
    previous = run("git", "rev-parse", "HEAD")
    run("git", "fetch", "origin", "main")
    run("git", "merge-base", "--is-ancestor", sha, "origin/main")
    if run("git", "diff", "--name-only", previous, sha, "migrations", "requirements.txt", "requirements-prod.txt"):
        raise RuntimeError("Schema/dependency changes require a separately reviewed migration plan.")
    backup_dir = Path("/var/backups/smart-campus-parking")
    backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(backup_dir, 0o700)
    backup = backup_dir / (time.strftime("%Y%m%dT%H%M%S") + "-" + previous[:12] + ".db")
    run("systemctl", "stop", SERVICE)
    try:
        with sqlite3.connect("file:/var/lib/smart-campus-parking/parking.db?mode=ro", uri=True) as source:
            with sqlite3.connect(backup) as target:
                source.backup(target)
        os.chmod(backup, 0o600)
        run("git", "checkout", "--detach", sha)
        run("systemctl", "start", SERVICE)
        if not health():
            raise RuntimeError("New release health check failed.")
    except Exception:
        run("git", "checkout", "--detach", previous)
        run("systemctl", "restart", SERVICE)
        if not health():
            raise RuntimeError("Rollback also failed; inspect the service immediately.")
        raise
    record = dict(release=sha, previous=previous, ci=ci_url, backup=str(backup), health="passed")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sha")
    parser.add_argument("--deploy", action="store_true", help="Update the existing Linux installation")
    args = parser.parse_args()
    if args.deploy:
        deploy(args.sha)
    else:
        print(verify_ci(args.sha))
