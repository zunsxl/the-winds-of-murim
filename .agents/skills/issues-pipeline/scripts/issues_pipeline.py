#!/usr/bin/env python3
"""Authoritative GitHub intake, issue leases and pre-publication checks for T3."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import re
import secrets
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[4]
WAKE_PROMPT = Path(__file__).resolve().parents[1] / "WAKE.md"
LEASE_SECONDS = 90 * 60
PROTECTED = (
    ".agents", ".claude", ".github", ".gitmodules", ".gitattributes", ".gitignore",
    "agents.md", "claude.md", "quality-gates", "docs/decisions.md", "docs/tech-debt.md",
    "docs/reviews", "docs/specs", "docs/references", "version",
)


def output(*args: str) -> str:
    result = subprocess.run(args, capture_output=True, timeout=90, check=True)
    return result.stdout.decode("utf-8").rstrip("\r\n")


def utc(stamp: int) -> str:
    return dt.datetime.fromtimestamp(stamp, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def eligible(issue: dict, repo: str, dispatch: dict) -> bool:
    user = issue.get("user") or {}
    n = issue.get("number")
    return (
        type(n) is int and n > 0 and "pull_request" not in issue
        and issue.get("html_url") == f"https://github.com/{repo}/issues/{n}"
        and issue.get("state") == "open" and not issue.get("locked")
        and user.get("type") == "User"
        and user.get("login", "").lower() in {login.lower() for login in dispatch["allowedAuthors"]}
        and issue.get("created_at", "") >= dispatch["createdSince"]
        and isinstance(issue.get("title"), str) and isinstance(issue.get("body") or "", str)
    )


def revision(issue: dict) -> str:
    """Public comments and reactions must never reset a lease or attempt budget."""
    fields = (issue["id"], issue["user"]["login"], issue["title"], issue["body"] or "")
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


def open_issues(repo: str, dispatch: dict) -> dict[int, str]:
    revisions = {}
    for author in dispatch["allowedAuthors"]:
        query = urlencode({"state": "open", "creator": author, "per_page": 100, "since": dispatch["createdSince"]})
        pages = json.loads(output("gh", "api", "--paginate", "--slurp", f"repos/{repo}/issues?{query}"))
        for page in pages:
            for issue in page:
                if eligible(issue, repo, dispatch):
                    revisions[issue["number"]] = revision(issue)
    return revisions


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS issues (
            number INTEGER PRIMARY KEY, revision TEXT NOT NULL, attempts INTEGER NOT NULL,
            status TEXT NOT NULL, token TEXT, deadline INTEGER, pr INTEGER
        );
        CREATE TABLE IF NOT EXISTS intake (id INTEGER PRIMARY KEY, failures INTEGER NOT NULL);
        INSERT OR IGNORE INTO intake VALUES (1, 0);
    """)
    return db


def wakeup(at: int, reason: str, *, exclusive: bool = False) -> dict:
    """Schedule a fresh dispatcher directly. Webhook tasks only accept HTTP deliveries."""
    prompt = WAKE_PROMPT.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("Missing Issues Pipeline wakeup prompt")
    run_at = utc(at + 5)
    # Only coalesce shared queue checks. Independently cancellable timers can have identical deadlines.
    request_id = f"issues-pipeline-{reason}-{at}"
    if exclusive:
        request_id += "-" + secrets.token_hex(16)
    return {"action": "wait", "reason": reason, "task": {
        "title": f"Issues Pipeline {reason} {run_at}",
        "clientRequestId": request_id,
        "schedule": {"type": "once", "runAt": run_at},
        "bindToCurrentThread": False, "freshSession": True, "sendMode": "queue",
        "prompt": prompt,
    }}


def branch(number: int, token: str) -> str:
    suffix = hashlib.sha256(token.encode()).hexdigest()[:10]
    return f"issues-pipeline/issue-{number}-{suffix}"


def select(db: sqlite3.Connection, issues: dict[int, str], policy: dict, claim: bool, now: int) -> dict:
    """One immediate transaction fences competing webhooks, watchdogs and queue drains."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE intake SET failures=0")
        current = db.execute("SELECT deadline FROM issues WHERE status='running' AND deadline>?", (now,)).fetchone()
        if current:
            return wakeup(current["deadline"], "lease")
        db.execute("""UPDATE issues SET status=CASE WHEN attempts>=? THEN 'blocked' ELSE 'retry' END,
                      token=NULL WHERE status='running'""", (policy["maxDispatchAttempts"],))
        deadlines = []
        for n, digest in sorted(issues.items()):
            row = db.execute("SELECT * FROM issues WHERE number=?", (n,)).fetchone()
            if row and row["status"] == "published":
                continue
            attempts = 0
            if row and row["revision"] == digest:
                attempts = row["attempts"]
                if row["status"] == "blocked" or attempts >= policy["maxDispatchAttempts"]:
                    continue
                if row["deadline"] > now:
                    deadlines.append(row["deadline"])
                    continue
            if not claim:
                return {"action": "dispatch", "number": n,
                        "guard": wakeup(now + LEASE_SECONDS + 120, "guard", exclusive=True)}
            token = secrets.token_hex(16)
            db.execute("INSERT OR REPLACE INTO issues VALUES (?,?,?,'running',?,?,NULL)",
                       (n, digest, attempts + 1, token, now + LEASE_SECONDS))
            return {"action": "claimed", "number": n, "leaseToken": token, "branch": branch(n, token),
                    "clientRequestId": branch(n, token).replace("/", "-"),
                    "watchdog": wakeup(now + LEASE_SECONDS, "lease", exclusive=True)}
        return wakeup(min(deadlines), "retry") if deadlines else {"action": "idle"}


def dispatch_next(db: sqlite3.Connection, config: dict, claim: bool) -> dict:
    policy = config["issuesPipeline"]["dispatch"]
    try:
        issues = open_issues(config["project"]["repository"], policy)
    except (subprocess.SubprocessError, OSError, ValueError):
        with db:
            db.execute("UPDATE intake SET failures=failures+1")
            failures = db.execute("SELECT failures FROM intake").fetchone()[0]
        if failures >= policy["maxDispatchAttempts"]:
            raise
        return wakeup(int(time.time()) + policy["retryCooldownSeconds"], "github-error")
    return select(db, issues, policy, claim, int(time.time()))


def owned(db: sqlite3.Connection, n: int, token: str) -> sqlite3.Row:
    row = db.execute("SELECT * FROM issues WHERE number=? AND status='running' AND token=? AND deadline>?",
                     (n, token, int(time.time()))).fetchone()
    if not row:
        raise ValueError("Lease lost or expired. Stop all work on this issue.")
    return row


def finish(db: sqlite3.Connection, policy: dict, n: int, token: str, status: str, pr: int | None) -> dict:
    if (status == "published") != (pr is not None) or (pr is not None and pr <= 0):
        raise ValueError("Only published issues require a positive PR number")
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = owned(db, n, token)
        if status == "retry" and row["attempts"] >= policy["maxDispatchAttempts"]:
            status = "blocked"
        deadline = int(time.time()) + policy["retryCooldownSeconds"] if status == "retry" else 0
        db.execute("UPDATE issues SET status=?, token=NULL, deadline=?, pr=? WHERE number=?",
                   (status, deadline, pr, n))
    return {"number": n, "status": status, "pr": pr, "drain": wakeup(int(time.time()) + 30, "drain")}


def inspect_issue(db: sqlite3.Connection, config: dict, n: int, token: str) -> dict:
    row = owned(db, n, token)
    repo = config["project"]["repository"]
    issue = json.loads(output("gh", "api", f"repos/{repo}/issues/{n}"))
    if not eligible(issue, repo, config["issuesPipeline"]["dispatch"]) or issue["number"] != n:
        raise ValueError("Issue closed, locked, transferred or ineligible")
    if revision(issue) != row["revision"]:
        raise ValueError("Issue changed. Re-evaluate the new report before working.")
    links = json.loads(output("gh", "issue", "view", str(n), "--repo", repo, "--json",
                              "closedByPullRequestsReferences"))
    if links["closedByPullRequestsReferences"]:
        raise ValueError("A PR already addresses this issue. Reconcile it before proceeding.")
    login = output("gh", "api", "user", "--jq", ".login").lower()
    allowed = config["releasePipeline"]["dispatch"]["allowedAuthors"]
    if not login or login not in {user.lower() for user in allowed}:
        raise ValueError("GitHub identity is ineligible for the release pipeline")
    with db:
        db.execute("BEGIN IMMEDIATE")
        owned(db, n, token)
        db.execute("UPDATE issues SET deadline=? WHERE number=?", (int(time.time()) + LEASE_SECONDS, n))
    return {"number": n, "url": issue["html_url"], "publisher": login,
            "report": {"title": issue["title"], "body": issue["body"] or ""}}


def checked_head(config: dict, base_sha: str, expected_branch: str) -> str:
    """Verify the isolated one-commit diff, including both sides of renames."""
    repo = config["project"]["repository"]
    if output("git", "remote", "get-url", "--push", "--all", "origin").removesuffix(".git") not in (
        f"https://github.com/{repo}", f"git@github.com:{repo}",
    ):
        raise ValueError("Unexpected push destination")
    if output("git", "branch", "--show-current") != expected_branch or output("git", "status", "--porcelain"):
        raise ValueError("Wrong issue branch or dirty worktree")
    head, *parents = output("git", "rev-list", "--parents", "-1", "HEAD").split()
    if parents != [base_sha]:
        raise ValueError("Expected one fix commit based on the trusted main revision")
    paths = output("git", "diff", "--name-only", "--no-renames", "-z", base_sha, head, "--").split("\0")
    if not paths[0]:
        raise ValueError("Empty fix")
    for path in paths:
        safe = path.lower().replace("\\", "/")
        if any(safe == name or safe.startswith(name + "/") for name in PROTECTED):
            raise ValueError("Issue fix touches protected policy, automation or evidence")
    message = output("git", "log", "-1", "--format=%B", head)
    if re.search(r"(?im)^\s*(?:release-pipeline|audit-pipeline)\s*:", message):
        raise ValueError("Issue commits may not suppress release review")
    return head


def verify(db: sqlite3.Connection, config: dict, n: int, token: str) -> dict:
    if config["project"]["defaultBase"] != config["releasePipeline"]["dispatch"]["targetBase"]:
        raise ValueError("Issue PR base would miss release review")
    manifest = json.loads((ROOT / ".trusted-manifest.json").read_text(encoding="utf-8"))
    base = manifest["trustedSha"]
    if not re.fullmatch("[a-f0-9]{40}", base):
        raise ValueError("Invalid trusted revision")
    name = branch(n, token)
    head = checked_head(config, base, name)
    inspect_issue(db, config, n, token)
    subprocess.run([
        sys.executable, "-I", "-B", str(ROOT / "quality-gates/run_gates.py"), "--preset", "unified-pr",
        "--repo", ".", "--base", base, "--head", head, "--jobs", "auto",
        "--decisions", str(ROOT / "docs/decisions.md"),
    ], check=True, stdout=sys.stderr)
    if checked_head(config, base, name) != head:
        raise ValueError("Candidate changed during verification")
    report = inspect_issue(db, config, n, token)
    return {"head": name, "headSha": head, "base": config["project"]["defaultBase"], "draft": False,
            "publisher": report["publisher"], "closingLine": f"Closes #{n}"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "claim", "inspect", "verify", "finish"):
        sub = commands.add_parser(name)
        if name in ("inspect", "verify", "finish"):
            sub.add_argument("--issue", type=int, required=True)
            sub.add_argument("--lease-token", required=True)
        if name == "finish":
            sub.add_argument("--status", choices=("published", "blocked", "retry"), required=True)
            sub.add_argument("--pr", type=int)
    args = parser.parse_args()
    config = json.loads((ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
    policy = config["issuesPipeline"]["dispatch"]
    state = Path(policy["stateFile"]).expanduser()
    if not state.is_absolute() or state.resolve().is_relative_to(ROOT):
        raise ValueError("Issue state must live outside the trusted snapshot")
    with contextlib.closing(connect(state)) as db:
        if args.command in ("plan", "claim"):
            result = dispatch_next(db, config, args.command == "claim")
        elif args.command == "finish":
            result = finish(db, policy, args.issue, args.lease_token, args.status, args.pr)
        else:
            action = inspect_issue if args.command == "inspect" else verify
            result = action(db, config, args.issue, args.lease_token)
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, sqlite3.Error, subprocess.SubprocessError) as exc:
        sys.exit(f"Issues Pipeline stopped: {exc}")
