---
name: quality-gates-verify
description: >-
  Guides running deterministic quality gates (quality-gates/run_gates.py),
  verification suites (tools/verify-all.sh), interpreting PASS/FAIL/BLOCKED exit
  codes, configuring .venv/.env.local, and handling explicit owner waivers
  (WAIVED: XX-F-NNN) in docs/decisions.md. Use when running any quality gate,
  verification suite, or gate unit test. Don't use for writing UE5 C++ features
  (use ue5-cpp-architecture) or Blender scripts (use blender-headless-bpy).
---

# Deterministic Quality Gates & Verification Suites

Use the project Python venv (`.venv/bin/python` on Linux/macOS, `.venv\Scripts\python.exe` on Windows; falls back to `python3`) to run all deterministic gates and verification wrappers.

> **Authority Rule (`PROC-001(e)`):** During role workflows, run formal quality gates when owner-triggered or required by ticket verification, report output verbatim, and **never self-waive** a blocking finding. Only the project owner may record `WAIVED: <FINDING-ID>` in `docs/decisions.md`.

## 1. Exit Codes

| Exit Code | Decision | Meaning |
| :--- | :--- | :--- |
| `0` | **`PASS`** | Zero unwaived `CRITICAL`/`HIGH` findings and zero blocked prerequisites |
| `1` | **`FAIL`** | One or more unwaived `CRITICAL`/`HIGH` findings |
| `2` | **`BLOCKED`** | Missing required input file, invalid git revision, or unavailable tool |

## 2. Deterministic Quality Gate Commands

```bash
# List all 7 available gates
.venv/bin/python quality-gates/run_gates.py --list

# 1. Product Spec & Art Inventory (Product Manager)
.venv/bin/python quality-gates/run_gates.py product-spec art-inventory \
  --spec docs/specs/vX.Y.Z.md

# 2. Technical Spec & Security (Software Architect — auto-detects sibling docs/specs/vX.Y.Z.md)
.venv/bin/python quality-gates/run_gates.py requirements-architecture security-privacy \
  --spec docs/specs/vX.Y.Z-technical-spec.md

# 2b. All Spec Gates Together (Product + Technical)
.venv/bin/python quality-gates/run_gates.py product-spec art-inventory requirements-architecture security-privacy \
  --spec docs/specs/vX.Y.Z-technical-spec.md --product-spec docs/specs/vX.Y.Z.md

# 3. Source/Staging Art & Import Readiness (Technical Artist / Character Artist / Designer)
.venv/bin/python quality-gates/run_gates.py art-quality \
  --spec docs/specs/vX.Y.Z-technical-spec.md [--base <base-sha> --head HEAD] [--require-imported]

# 4. Implementation Diff (Implementer)
.venv/bin/python quality-gates/run_gates.py code-quality correctness-maintainability security-privacy \
  --base <base-sha> --head HEAD --spec docs/specs/vX.Y.Z-technical-spec.md

# 5. Repository-wide Security & Privacy Scan (CI / Pre-commit)
.venv/bin/python quality-gates/run_gates.py security-privacy

# 6. Quality Gate Self-Test Suite (unit tests incl. AQ-5 inverted foliage normal check)
.venv/bin/python -m unittest discover -s quality-gates/tests -v
```

> **Visual Gate Reminder (`PROC-004`):** Automated `art-quality` / `LINT-ART-*` (`PASS`) verifies deterministic metadata, UV/bounds, and upward foliage normal orientation (`AQ-5`), **not** aesthetic likeness. Every `Tier 2: Production` release still requires intermediate render checkpoints (`Saved/Previews/`) plus a **cold independent `Art Reviewer` `PASS`** on `vX.Y.Z-impl` before locking `tests/playtest/baselines/`.

Add `--format json` for CI or machine-readable consumption.

## 3. Focused & Full Verification Suites (`tools/verify-all.sh`)

```bash
bash tools/verify-all.sh --suite gates              # Gate unit tests + repo security-privacy scan
bash tools/verify-all.sh --suite core [--filter X]  # Fast headless MurimCore C++ tests (T-CORE-*)
bash tools/verify-all.sh --suite engine [--filter X]# UE5 Automation / Functional tests (T-ENG-*)
bash tools/verify-all.sh --suite art                # Staging lint (LINT-ART-*) & art import checks
bash tools/verify-all.sh --suite playtest           # Packaged Test-build PT-N (Assert/Measure/Capture)
bash tools/verify-all.sh --suite all                # Full sequential verification across all suites
```

## 4. Troubleshooting Blocked Gates

- **Missing `.venv`:** Run `python3 -m venv --without-pip .venv` (the quality gates use Python 3 standard library only — zero external dependencies).
- **Missing UE5/Blender/Gaea binaries:** Copy `.env.local.example` to `.env.local` and set local paths (`UE_ROOT`, `UE_EDITOR_CMD`, `UE_UAT`, `BLENDER_BIN`, `GAEA_SWARM`, `PYTHON_VENV`). Never commit `.env.local`.
- **Waivers:** Only after explicit owner approval, add `WAIVED: <XX-F-NNN>` with rationale to `docs/decisions.md`. Re-running the gate lists the finding as `(WAIVED)` and does not fail on it.
