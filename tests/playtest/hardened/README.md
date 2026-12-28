# Hardened Packaged Playtest & Capture Sweep Harness

Opt-in, manual verification harness for packaged Win64 Development builds of *The Winds of Murim*.

> **DEC-171 Compliance:** Per [docs/decisions.md](../../../docs/decisions.md), this suite is strictly opt-in and manual. It does **not** gate PRs, `quality-gates`, `verify-all.sh`, or the Release/Verification pipelines.

## Execution & Timing Contract

A real-time 5-minute (`>= 300s`) steady-state soak inherently exceeds a 5-minute wall-clock total once engine startup, warm-up, and shutdown are included (~347s). To satisfy both a strict `< 5 minute` standard pipeline turnaround and a full `>= 300s` steady-state memory soak without cutting corners, full certification uses two provenance-linked commands:

1. **5-Minute Steady-State Soak (`--mode soak`):**
   ```powershell
   python tests/playtest/hardened/pipeline.py --mode soak --soak-seconds 300 --preset High --wait-for-gpu-idle 180 --out-dir Saved/PlaytestHardened/soak_run --report Saved/PlaytestHardened/soak_report.json
   ```
   Primes locomotion and weather pools with one warm-up patrol lap, resets the soak baseline, then measures `>= 300.0s` of continuous patrol on `L_ShuangjinCrossings` (`<= 16.6ms` mean wall frame time, `< 3` hitches/min, `< 5%` steady-state RAM growth, `0` crashes/ensures/fatal logs/stuck events/missing materials).

2. **Standard Playtest + Capture Pipeline (`--mode pipeline`, `< 300s` budget):**
   ```powershell
   python tests/playtest/hardened/pipeline.py --mode pipeline --runs 3 --preset High --soak-report Saved/PlaytestHardened/soak_report.json --budget-sec 300 --wait-for-gpu-idle 180 --out-dir Saved/PlaytestHardened/final --report Saved/PlaytestHardened/report.json
   ```
   Runs `3/3` consecutive real-time critical-path runs plus the `15`-waypoint deterministic `1080p` capture sweep in `< 300s` (~122s), re-validates every metric and build-provenance digest (`executableSha256` + `sourceSha256`) of `--soak-report`, and writes a single sanitized machine-readable JSON verdict (`PASS`, `FAIL`, or `INCOMPLETE`) plus 3-panel visual diff PNGs for any failing waypoint.

Running `--mode pipeline` without `--soak-report` (or with `--runs < 3`) reports `status: "INCOMPLETE"` and exits non-zero so partial runs cannot masquerade as full 4-target acceptance.

## Baseline Provenance

The PNGs in `tests/playtest/baselines/v0.3.0-hardened/` are tracked via Git LFS and indexed by SHA-256 in `MANIFEST.json`. Unless `approvalRecord` is populated following [PROC-004](../../../docs/decisions.md) Designer and Art Reviewer sign-off, `baselineStatus` is explicitly recorded as `"self-seeded-regression-reference"` rather than claiming art approval.
