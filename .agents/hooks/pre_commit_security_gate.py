#!/usr/bin/env python3
"""Antigravity PreToolUse hook: runs security-privacy gate on staged files before git commit."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

GIT_COMMIT_RE = re.compile(r"(?:^|[;&|]\s*)git(?:\s+-C\s+\S+)?\s+commit\b")


def _allow() -> None:
    print(json.dumps({"decision": "allow"}))


def _deny(reason: str) -> None:
    print(json.dumps({"decision": "deny", "reason": reason}))


def _find_python(repo_root: Path) -> str:
    for candidate in (
        repo_root / ".venv" / "bin" / "python",
        repo_root / ".venv" / "Scripts" / "python.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return sys.executable or "python3"


def main() -> int:
    raw = sys.stdin.read()
    if not raw.strip():
        _allow()
        return 0

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        _allow()
        return 0

    tool_call = payload.get("toolCall") or {}
    args = tool_call.get("args") or {}
    cmd = str(args.get("CommandLine") or "")

    if not GIT_COMMIT_RE.search(cmd):
        _allow()
        return 0

    repo_root = Path(__file__).resolve().parents[2]
    cwd_str = payload.get("cwd")
    work_dir = Path(cwd_str) if cwd_str and Path(cwd_str).is_dir() else repo_root

    # Collect staged files in the active repository/worktree
    diff_proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    if diff_proc.returncode != 0:
        _allow()
        return 0

    staged = [line.strip() for line in diff_proc.stdout.splitlines() if line.strip()]
    if not staged:
        _allow()
        return 0

    run_gates = repo_root / "quality-gates" / "run_gates.py"
    if not run_gates.is_file():
        _allow()
        return 0

    python_bin = _find_python(repo_root)
    gate_proc = subprocess.run(
        [
            python_bin,
            str(run_gates),
            "security-privacy",
            "--repo",
            str(work_dir),
            "--paths",
            *staged,
            "--format",
            "json",
        ],
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        check=False,
    )

    if gate_proc.returncode == 1:
        summary = "Security & Privacy quality gate failed on staged files."
        try:
            data = json.loads(gate_proc.stdout)
            findings = data.get("gates", [{}])[0].get("findings", [])
            blocking = [
                f"{f['id']} ({f['severity']}) {f['location']}: {f['message']}"
                for f in findings
                if f.get("severity") in ("CRITICAL", "HIGH") and not f.get("waived")
            ]
            if blocking:
                summary = "Blocked git commit — Security & Privacy gate findings:\n" + "\n".join(blocking[:10])
        except (json.JSONDecodeError, IndexError, KeyError):
            pass
        _deny(summary)
        return 0

    _allow()
    return 0


if __name__ == "__main__":
    sys.exit(main())
