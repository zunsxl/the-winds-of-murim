#!/usr/bin/env python3
"""Headless Performance & Tech-Debt Profiling Harness for The Winds of Murim (PROC-006).

Collects runtime telemetry (UE5 CSV Profiler exports + packaged Playtest Measure JSONs)
and advisory deterministic quality-gate MEDIUM tech-debt clusters into a normalized
`Saved/Perf/<version>/profile-summary.json` artifact, and compares before/after
summaries for `vX.Y.Z-opt` optimization sprints.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]

TRACKED_METRICS: Tuple[str, ...] = (
    "p95FrameMs",
    "meanFrameMs",
    "meanGameMs",
    "meanRenderMs",
    "meanGpuMs",
    "peakDrawCalls",
    "assetVramMiB",
)

CSV_COLUMN_MAP: Dict[str, str] = {
    "FrameTime": "meanFrameMs",
    "GameThreadTime": "meanGameMs",
    "RenderThreadTime": "meanRenderMs",
    "GPUTime": "meanGpuMs",
    "RHI/DrawCalls": "peakDrawCalls",
    "DrawCalls": "peakDrawCalls",
}


def _git_head_sha(repo_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


def _resolve_version(repo_root: Path, explicit: Optional[str]) -> str:
    if explicit:
        return explicit if explicit.startswith("v") else f"v{explicit}"
    ver_file = repo_root / "VERSION"
    if ver_file.is_file():
        raw = ver_file.read_text(encoding="utf-8").strip()
        if raw:
            return raw if raw.startswith("v") else f"v{raw}"
    return "v0.0.0"


def _percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (pct / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(ordered[lo], 3)
    frac = idx - lo
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * frac, 3)


def parse_ue_csv_profile(csv_path: Path) -> Dict[str, float]:
    """Parse a UE5 CSV Profiler file into summary frame/thread/GPU/draw-call stats."""
    series: Dict[str, List[float]] = defaultdict(list)
    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return {}
        for row in reader:
            for col, target_key in CSV_COLUMN_MAP.items():
                raw = row.get(col)
                if raw is None or raw == "":
                    continue
                try:
                    val = float(raw)
                except ValueError:
                    continue
                if math.isfinite(val) and val >= 0.0:
                    series[target_key].append(val)

    summary: Dict[str, float] = {}
    if series.get("meanFrameMs"):
        frames = series["meanFrameMs"]
        summary["meanFrameMs"] = round(sum(frames) / len(frames), 3)
        summary["p95FrameMs"] = _percentile(frames, 95.0)
    for key in ("meanGameMs", "meanRenderMs", "meanGpuMs"):
        vals = series.get(key)
        if vals:
            summary[key] = round(sum(vals) / len(vals), 3)
    if series.get("peakDrawCalls"):
        summary["peakDrawCalls"] = round(max(series["peakDrawCalls"]), 1)
    return summary


def _extract_measure_entry(payload: Dict[str, Any], source_name: str) -> Optional[Tuple[str, Dict[str, float]]]:
    metrics_obj = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else payload
    extracted: Dict[str, float] = {}
    for key in TRACKED_METRICS:
        raw = metrics_obj.get(key)
        if isinstance(raw, (int, float)) and math.isfinite(float(raw)):
            extracted[key] = round(float(raw), 3)
    if not extracted:
        return None
    tier = str(
        payload.get("tier")
        or payload.get("scalabilityTier")
        or metrics_obj.get("tier")
        or "default"
    )
    label = str(payload.get("id") or payload.get("testId") or source_name)
    return f"{tier}:{label}", extracted


def collect_runtime_telemetry(search_dirs: Sequence[Path]) -> Dict[str, Dict[str, float]]:
    """Scan directories for packaged Measure JSON reports and UE5 CSV Profiler files."""
    collected: Dict[str, Dict[str, float]] = {}
    for root in search_dirs:
        if not root.exists():
            continue
        for json_path in sorted(root.rglob("*.json")):
            try:
                data = json.loads(json_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(data, dict):
                entry = _extract_measure_entry(data, json_path.stem)
                if entry:
                    collected[entry[0]] = entry[1]
        for csv_path in sorted(root.rglob("*.csv")):
            parsed = parse_ue_csv_profile(csv_path)
            if parsed:
                collected[f"csv:{csv_path.stem}"] = parsed
    return collected


def _gate_reports(payload: Any) -> List[Any]:
    """Return the per-gate reports from a gate-runner payload or a single-gate report."""
    if not isinstance(payload, dict):
        return []
    for key in ("gates", "reports"):
        if isinstance(payload.get(key), list):
            return payload[key]
    return [payload]


def _advisory_findings(report: Dict[str, Any]) -> Iterable[Tuple[str, str]]:
    """Yield (file, check ID) for each unwaived MEDIUM or LOW finding in a gate report."""
    for finding in report.get("findings") or []:
        if not isinstance(finding, dict) or finding.get("waived"):
            continue
        if str(finding.get("severity") or "").upper() not in ("MEDIUM", "LOW"):
            continue
        location = str(finding.get("location") or "")
        file_key = location.split(":", 1)[0] if location else "unknown"
        yield file_key, str(finding.get("check_id") or "UNKNOWN")


def collect_gate_tech_debt(
    repo_root: Path,
    python_bin: str,
    base_ref: Optional[str],
    head_ref: str,
    spec_path: Optional[str],
) -> Dict[str, Any]:
    """Run deterministic gates in JSON mode and summarize MEDIUM/LOW tech-debt clusters."""
    run_gates = repo_root / "quality-gates" / "run_gates.py"
    if not run_gates.is_file():
        return {"available": False, "gates": {}, "total_medium": 0, "total_low": 0, "top_files": []}

    cmd: List[str] = [
        python_bin,
        str(run_gates),
        "code-quality",
        "correctness-maintainability",
        "security-privacy",
        "--format",
        "json",
    ]
    if base_ref:
        cmd.extend(["--base", base_ref, "--head", head_ref])
    if spec_path:
        cmd.extend(["--spec", spec_path])

    # The gates print UTF-8. Windows would otherwise decode it with the local code page.
    proc = subprocess.run(
        cmd, cwd=str(repo_root), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {
            "available": False,
            "exit_code": proc.returncode,
            "error": (proc.stderr or proc.stdout).strip()[:400],
            "gates": {},
            "total_medium": 0,
            "total_low": 0,
            "top_files": [],
        }

    gates_summary: Dict[str, Any] = {}
    file_counts: Counter[str] = Counter()
    check_counts: Counter[str] = Counter()
    total_medium = 0
    total_low = 0

    for rep in _gate_reports(payload):
        if not isinstance(rep, dict):
            continue
        gate_name = str(rep.get("gate") or "unknown")
        counts = rep.get("counts") if isinstance(rep.get("counts"), dict) else {}
        med = int(counts.get("MEDIUM", 0) or 0)
        low = int(counts.get("LOW", 0) or 0)
        total_medium += med
        total_low += low
        gates_summary[gate_name] = {
            "decision": str(rep.get("decision") or "UNKNOWN"),
            "counts": counts,
        }
        for file_key, check_id in _advisory_findings(rep):
            file_counts[file_key] += 1
            check_counts[check_id] += 1

    return {
        "available": True,
        "exit_code": proc.returncode,
        "gates": gates_summary,
        "total_medium": total_medium,
        "total_low": total_low,
        "by_check": dict(check_counts.most_common()),
        "top_files": [{"path": p, "count": c} for p, c in file_counts.most_common(15)],
    }


def compare_summaries(
    before: Dict[str, Any],
    after: Dict[str, Any],
    tolerance_pct: float = 2.0,
    tolerance_ms: float = 0.25,
) -> Dict[str, Any]:
    """Compare before/after profile summaries and flag runtime or tech-debt regressions."""
    before_tel = before.get("telemetry") if isinstance(before.get("telemetry"), dict) else {}
    after_tel = after.get("telemetry") if isinstance(after.get("telemetry"), dict) else {}

    metric_deltas: Dict[str, Dict[str, Dict[str, Any]]] = {}
    regressions: List[str] = []
    improvements: List[str] = []

    shared_buckets = sorted(set(before_tel.keys()) & set(after_tel.keys()))
    for bucket in shared_buckets:
        b_map = before_tel[bucket]
        a_map = after_tel[bucket]
        bucket_out: Dict[str, Dict[str, Any]] = {}
        for metric in TRACKED_METRICS:
            if metric not in b_map or metric not in a_map:
                continue
            b_val = float(b_map[metric])
            a_val = float(a_map[metric])
            delta = round(a_val - b_val, 3)
            pct = round(((delta / b_val) * 100.0), 2) if b_val > 0 else 0.0
            is_ms = metric.endswith("Ms")
            regressed = (delta > (tolerance_ms if is_ms else 0.0)) and (pct > tolerance_pct)
            improved = (delta < -(tolerance_ms if is_ms else 0.0)) and (pct < -tolerance_pct)
            status = "REGRESSION" if regressed else ("IMPROVED" if improved else "NEUTRAL")
            bucket_out[metric] = {
                "before": b_val,
                "after": a_val,
                "delta": delta,
                "delta_pct": pct,
                "status": status,
            }
            if regressed:
                regressions.append(f"{bucket}.{metric}: {b_val} -> {a_val} (+{delta}, +{pct}%)")
            elif improved:
                improvements.append(f"{bucket}.{metric}: {b_val} -> {a_val} ({delta}, {pct}%)")
        if bucket_out:
            metric_deltas[bucket] = bucket_out

    b_med = int((before.get("tech_debt") or {}).get("total_medium", 0) or 0)
    a_med = int((after.get("tech_debt") or {}).get("total_medium", 0) or 0)
    return {
        "before_sha": before.get("git_sha", "unknown"),
        "after_sha": after.get("git_sha", "unknown"),
        "shared_buckets": shared_buckets,
        "metric_deltas": metric_deltas,
        "medium_debt_delta": {"before": b_med, "after": a_med, "delta": a_med - b_med},
        "improvements": improvements,
        "regressions": regressions,
        "passed": len(regressions) == 0,
    }


def render_markdown(summary: Dict[str, Any]) -> str:
    lines: List[str] = [
        f"# Performance & Tech-Debt Profile Summary ({summary.get('version', 'unknown')})",
        f"- **Git SHA:** `{summary.get('git_sha', 'unknown')}`",
        f"- **Timestamp (UTC):** `{summary.get('timestamp_utc', '')}`",
        "",
        "## Runtime Telemetry",
    ]
    telemetry = summary.get("telemetry") or {}
    if not telemetry:
        lines.append("_No packaged Playtest Measure JSON or UE5 CSV Profiler files found._")
    else:
        lines.append("| Bucket | p95FrameMs | meanGpuMs | meanGameMs | meanRenderMs | peakDrawCalls | assetVramMiB |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for bucket, vals in sorted(telemetry.items()):
            row = [
                bucket,
                str(vals.get("p95FrameMs", "-")),
                str(vals.get("meanGpuMs", "-")),
                str(vals.get("meanGameMs", "-")),
                str(vals.get("meanRenderMs", "-")),
                str(vals.get("peakDrawCalls", "-")),
                str(vals.get("assetVramMiB", "-")),
            ]
            lines.append("| " + " | ".join(row) + " |")

    td = summary.get("tech_debt") or {}
    lines.extend([
        "",
        "## Quality-Gate Tech-Debt Inventory (Advisory)",
        f"- **Total MEDIUM:** `{td.get('total_medium', 0)}` | **Total LOW:** `{td.get('total_low', 0)}`",
    ])
    top_files = td.get("top_files") or []
    if top_files:
        lines.append("")
        lines.append("| File | Advisory Findings |")
        lines.append("|---|---:|")
        for item in top_files:
            lines.append(f"| `{item['path']}` | {item['count']} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Headless Performance & Tech-Debt Profiling Harness (PROC-006)")
    parser.add_argument("--version", help="Release version tag (e.g. v0.2.1; defaults to VERSION file)")
    parser.add_argument("--spec", help="Optional technical spec path for quality-gates/playtests")
    parser.add_argument("--base", help="Optional base git revision for diff-scoped gate tech-debt scan")
    parser.add_argument("--head", default="HEAD", help="Head git revision (default: HEAD)")
    parser.add_argument("--telemetry-dir", action="append", default=[], help="Extra directory to scan for Measure JSON / CSV profiles")
    parser.add_argument("--run-playtest", action="store_true", help="Run packaged Playtest Measure suite before collecting telemetry")
    parser.add_argument("--filter", help="Optional playtest filter when --run-playtest is set")
    parser.add_argument("--skip-gates", action="store_true", help="Skip deterministic quality-gate tech-debt scan")
    parser.add_argument("--output", help="Output JSON path (default: Saved/Perf/<version>/profile-summary.json)")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown summary to stdout")
    parser.add_argument("--compare", nargs=2, metavar=("BEFORE_JSON", "AFTER_JSON"), help="Compare two profile-summary.json files")
    parser.add_argument("--fail-on-regression", action="store_true", help="Exit 1 when --compare detects a runtime regression")
    parser.add_argument("--tolerance-pct", type=float, default=2.0, help="Percent tolerance for regression detection (default: 2.0)")
    args = parser.parse_args(argv)

    if args.compare:
        before = json.loads(Path(args.compare[0]).read_text(encoding="utf-8"))
        after = json.loads(Path(args.compare[1]).read_text(encoding="utf-8"))
        diff = compare_summaries(before, after, tolerance_pct=args.tolerance_pct)
        print(json.dumps(diff, indent=2))
        if args.fail_on_regression and not diff["passed"]:
            return 1
        return 0

    version = _resolve_version(REPO_ROOT, args.version)
    if args.run_playtest:
        pt_script = REPO_ROOT / "tests" / "playtest" / "run_playtests.py"
        if not pt_script.is_file():
            print(f"BLOCKED: Playtest runner not found: {pt_script}", file=sys.stderr)
            return 2
        pt_cmd = [sys.executable, str(pt_script)]
        if args.spec:
            pt_cmd.extend(["--spec", args.spec])
        if args.filter:
            pt_cmd.extend(["--filter", args.filter])
        rc = subprocess.run(pt_cmd, cwd=str(REPO_ROOT)).returncode
        if rc != 0:
            return rc

    search_dirs = [
        REPO_ROOT / "Saved" / "Playtest",
        REPO_ROOT / "Saved" / "PlaytestCaptures",
        REPO_ROOT / "Saved" / "Profiling" / "CSV",
    ] + [Path(d) for d in args.telemetry_dir]

    telemetry = collect_runtime_telemetry(search_dirs)
    tech_debt = (
        {"available": False, "skipped": True, "gates": {}, "total_medium": 0, "total_low": 0, "top_files": []}
        if args.skip_gates
        else collect_gate_tech_debt(REPO_ROOT, sys.executable, args.base, args.head, args.spec)
    )

    summary: Dict[str, Any] = {
        "schema_version": 1,
        "version": version,
        "git_sha": _git_head_sha(REPO_ROOT),
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "telemetry": telemetry,
        "tech_debt": tech_debt,
    }

    out_path = Path(args.output) if args.output else (REPO_ROOT / "Saved" / "Perf" / version / "profile-summary.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if args.markdown:
        print(render_markdown(summary))
    else:
        print(f"PERF_PROFILE_OK output={out_path} buckets={len(telemetry)} medium_debt={tech_debt.get('total_medium', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
