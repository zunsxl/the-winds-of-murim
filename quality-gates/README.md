# Deterministic Quality Gates

Zero-dependency Python 3 quality gates for The Winds of Murim, an Unreal Engine 5 game. Every gate is a pure
deterministic program: the same inputs always produce the exact same checks, findings, decision, and exit code.

## Project layout the gates assume

| Path | Contents |
|---|---|
| `TheWindsOfMurim.uproject` | Project file; `EngineAssociation` pinned to an exact UE5 release; modules synced with `Source/*/*.Build.cs` |
| `Source/MurimCore/` | Pure C++ game rules and state. `MurimCore.Build.cs` depends only on `Core`: no `CoreUObject`, `Engine`, UI, game, or editor modules, and no `UCLASS`/`UPROPERTY` reflection |
| `Source/MurimGame/` | Runtime game module: actors, components, input, rendering, UMG UI. Calls into `MurimCore` |
| `Source/MurimEditor/` | Editor-only module. Runtime code reaches editor APIs only inside `#if WITH_EDITOR` |
| `Source/*/Private/Tests/` | Automation tests (also any `*Test.cpp`, `*Tests.cpp`, `*Spec.cpp`). Test names or comments cite test-plan IDs such as `T-CORE-01` |
| `Content/Data/*.json` | Tunable JSON configuration & Shuangjin schema-3 pages, staged as a non-asset directory |
| `ArtSource/` / `Staging/` | Source art (PNG, FBX, TTF/OTF) and `ART_README.md` credits under `ArtSource/`, deterministic pre-import outputs (`.fbx`, `_ORM`, 16-bit `_H16`) under `Staging/`, imported into `Content/` as `.uasset` |
| `Config/DefaultGame.ini` | `ProjectVersion=X.Y.Z` under `[/Script/EngineSettings.GeneralProjectSettings]` (synced with `VERSION`) |
| `Config/DefaultEngine.ini` | Collision channels & profiles synced 1-to-1 with `Source/MurimGame/Public/Core/MurimCollisionChannels.h` |
| `Build/Notices/` | Third-party attributions & SIL OFL 1.1 font notices (T-TOOL-06) |

Unreal-generated folders (`Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`) are never scanned.

## Exit codes and decisions

| Decision | Exit code | Meaning |
|---|---|---|
| `PASS` | `0` | No unwaived `CRITICAL` or `HIGH` findings and no blocked prerequisites |
| `FAIL` | `1` | At least one unwaived `CRITICAL` or `HIGH` finding |
| `BLOCKED` | `2` | Missing required input file, invalid git revision, or unavailable required tool |

## Performance Architecture

`run_gates.py` is built for sub-second PR diffs and minimal CI wall-clock time:
- **Shared `ScanContext` (`gates/scan_context.py`)**: Runs `git diff --name-status` once, walks directories with `os.scandir`, reads each file once, and shares vectorized C++ comment/string stripping, method parsing, Python AST parsing, and strict JSON parsing across all gates in the same process.
- **Parallel Execution (`--jobs auto`)**: Runs requested gates concurrently via `ThreadPoolExecutor` while preserving deterministic output ordering and reporting per-gate `duration_ms`.
- **Content-Addressed Caching (`--cache-dir <dir>`)**: SHA-256 keyed by gate code hash, CLI options, `base_sha`/`head_sha`, waiver file hash, and working-tree dirty file hashes (`git status --porcelain`). Clean re-runs hit cache in milliseconds while any edit deterministically busts stale entries; `BLOCKED` reports are never cached.
- **Tiered Fail-Fast (`--fail-fast`)**: Runs instant Tier-0 gates (`repo-hygiene`, `config-integrity`, `security-privacy`) before heavier static/data/test gates and short-circuits on Tier-0 failure.

## Available gates

### Release Pipeline Gates (no `--spec` required; included in `--preset pr`)

| Gate | Checks | What it verifies |
|---|---|---|
| `repo-hygiene` | `RH-1..RH-5` | Git merge conflict markers & fast read-only `git merge-tree --write-tree` mergeability preflight, forbidden generated/local artifacts, `.gitattributes` Git LFS pointer integrity (batched `git cat-file`) & oversized non-LFS files, Windows case collisions / reserved names / UTF-8 & BOM hygiene, `.agents`↔`.claude` `SKILL.md` parity & `orchestrator.json` validation |
| `config-integrity` | `CF-1..CF-4` | `VERSION`↔`Config/DefaultGame.ini` `ProjectVersion` SemVer parity, 1-to-1 `Config/DefaultEngine.ini`↔`MurimCollisionChannels.h` channel & profile sync, `.uproject`↔`Source/*/*.Build.cs` symmetry & critical INI packaging/renderer invariants, pre-merge T-TOOL-06 `Build/Notices/` SIL OFL 1.1 & FreeType readiness |
| `security-privacy` | `SP-1..SP-8` | Secret scanning (redacted), hardcoded local user paths & PII APIs, unsafe C++/shell AND Python AST sinks (`eval`, `exec`, `os.system`, `shell=True`, `pickle.load*`, unsafe `yaml.load`), Shipping debug re-enables, `Content/Data` JSON bounds, pinned deps, and tooling script failure propagation |
| `python-quality` | `PY-1..PY-5` | Python 3.12 stdlib AST audit: syntax & `SyntaxWarning` escape checks, unsafe sinks, structural bug patterns (tuple `assert`, duplicate dict keys, duplicate defs, mutable defaults, bare `except:`, unreachable code), debug breakpoints & broken relative imports, and AST complexity/nesting/length metrics |
| `ue5-cpp-safety` | `UE-1..UE-7` | `#pragma once` / UHT `.generated.h` last-include & `GENERATED_BODY()`, unmanaged `UObject*`/`TObjectPtr` GC hazards missing `UPROPERTY()`, unchecked `Cast<T>(...)->`, mutating side effects inside Shipping-stripped `check()`/`checkf()`, IWYU non-unity include hygiene, `AddRaw(this)` / unguarded `GEngine->` checks, and public `MURIM*_API` export advisories |
| `code-quality` | `CQ-1..CQ-9` | `MurimCore` include/`.Build.cs` boundary, `#if WITH_EDITOR` guards in `MurimGame`, no allocations/world searches in `Tick`, function size/nesting/params/complexity, consolidated maximal duplicate blocks, Core debug leftovers, `bWarningsAsErrors = true`, and optional `clang-format --dry-run --Werror` (`--run-tools`) |
| `correctness-maintainability` | `RC-1..RC-9` | Core determinism (no unseeded RNG, clocks, threads, pointer hashes, CPU-dependent trig), named collision channels, validated `LexTryParseString` parsing, no empty `catch`, `Content/Data/*.json` bounds, delegate teardown symmetry, no disabled tests, test-plan traceability, and optional `--run-tests` |
| `data-integrity` | `DI-1, DI-3` | `Content/Data/*.json` bounds/finite-JSON/schemaVersion + full Shuangjin schema-3 manifest SHA-256, row count, orphan-page, duplicate-ID, door-endpoint, air-return, and street-link integrity; diff-scoped `ArtSource/`/`Staging/` PNG/binary-FBX/TTF/OTF sanity (LFS-pointer safe). `DI-2` (automated playtests) is retired under `DEC-171` |
| `test-impact` | `TI-1..TI-3` | Runs affected Python suites in parallel, including directly modified eligible `test_*.py` and `*_test.py` files. `--tier pr` (default) routes only fast, zero-LFS, self-contained suites and filters out Nightly-only suites even when directly modified (`DEC-172`); `--tier nightly` (used by `verification-pipeline`, `DEC-174`) adds heavy, LFS-reading, and DCC/Blender suites plus strictly report-only subprocess `coverage.py` reporting (`--coverage`, `TI-3`). After the first pass, each timed-out suite runs once more on its own with three times the configured timeout. |

### Spec & Art Delivery Gates (require `--spec`)

| Gate | What it verifies |
|---|---|
| `product-spec` | Product spec structure, Status/Goal, no placeholders, unique IDs, testable criteria, local links, art inventory cross-refs (automated playtest check `PS-9` retired under `DEC-171`) |
| `art-inventory` | `ART-NNN` inventory table, exact counts, dispositions, existing paths, `F-XX` linkage, and no watermarked shipping sources |
| `art-quality` | Supplied `ArtSource/`/`Staging/` PNG textures (including 16-bit `_H16`), seamless tiles/sprites, binary FBX meshes, and TTF/OTF fonts against Art delivery contracts & UE import readiness |
| `requirements-architecture` | Technical spec header/sections, git baseline commit existence, AC-to-ticket/check traceability, acyclic `ARCH-NNN` DAG, execution plan ownership, `ART-NNN` contracts, and `ProjectVersion` match (automated playtest check `RA-10` retired under `DEC-171`) |

## Examples

```bash
# List all 13 deterministic gates (legacy plain-text output)
python quality-gates/run_gates.py --list

# List gate presets, member gates, and default phases (markdown by default, or JSON)
python quality-gates/run_gates.py --show-presets
python quality-gates/run_gates.py --show-presets --format json

# Run the full 9-gate deterministic release-pipeline sweep in parallel with caching
python quality-gates/run_gates.py --preset pr \
  --repo . --base origin/main --head HEAD \
  --jobs auto --cache-dir ~/.t3/murim-gate-cache --format json

# Fast fail-fast static & data sweep (no test subprocesses)
python quality-gates/run_gates.py --preset pr-fast \
  --repo . --base origin/main --head HEAD --jobs auto --fail-fast

# Run the 2-phase sweep the Issues Pipeline uses (8 static/data gates -> test-impact only on PASS)
python quality-gates/run_gates.py --preset unified-pr \
  --repo . --base origin/main --head HEAD \
  --jobs auto --cache-dir ~/.t3/murim-gate-cache --format json

# Preview which Python test suites a diff impacts without running them
python quality-gates/run_gates.py test-impact \
  --repo . --base origin/main --head HEAD --dry-run

# Run nightly-tier impacted tests with report-only subprocess coverage.py metrics
python quality-gates/run_gates.py test-impact \
  --repo . --base origin/main --head HEAD --tier nightly --coverage --coverage-out Saved/Coverage

# Run full pure-Python per-directory coverage.py report (configured via .coveragerc)
python quality-gates/coverage_report.py --group all --show-files

# Validate product + technical specs together
python quality-gates/run_gates.py product-spec art-inventory requirements-architecture security-privacy \
  --spec docs/specs/v0.1.0-technical-spec.md --product-spec docs/specs/v0.1.0.md --jobs auto
```

`--list` and `--show-presets` are mutually exclusive and exit `0` without running gates. `--list` always prints legacy plain-text output (ignoring `--format`), whereas `--show-presets` honors `--format`: `markdown` (default) emits ``- `<preset>` (single-phase|two-phase)  <gates>``, and `json` emits `{"<preset>": {"gates": [...], "two_phase": <bool>}}` (`two_phase` is `true` for `unified-pr` and `false` for `pr` and `pr-fast`).

## CI Integration

### Issues Pipeline

Open a [GitHub issue](https://github.com/zunsxl/the-winds-of-murim/issues/new) as `zunsxl` for a small fix. Include what happened, what you expected and how to reproduce it. No label or comment is needed. The [issue trigger](../.github/workflows/issues-pipeline-trigger.yml) sends only the repository, issue number, action and delivery ID. The [T3 dispatcher](../.agents/skills/issues-pipeline/DISPATCH.md) rechecks GitHub, selects the oldest eligible open issue and reserves one isolated worktree at a time. It ignores PRs, bots, locked issues and reports older than `issuesPipeline.dispatch.createdSince`.

The [coordinator](../.agents/skills/issues-pipeline/SKILL.md) diagnoses the report, routes scoped code and art fixes and checks the resulting commit with trusted two-phase gates. It opens one non-draft PR to `main` containing `Closes #N` through T3's release-eligible GitHub identity. The PR event starts normal release review. The issue stays open until merge. Ambiguous requests, new feature work and missing proof are reported in T3 without a PR.

The Issues Pipeline has its own `issuesPipeline` settings in [orchestrator.json](../.agents/orchestrator.json), SQLite state, and webhook. Configure the dedicated Actions secrets `T3_ISSUES_PIPELINE_WEBHOOK_URL` and `T3_ISSUES_PIPELINE_WEBHOOK_SECRET` with the task's private HTTPS endpoint and matching signing key. T3 verifies `X-T3-Signature` with the `sha256=` prefix and filters by repository and `opened`. Keep the workflow author check and the issue allowlist aligned. Use `$workflow models` to inspect or change routing independently of release roles.

The trigger takes effect on the default branch. To recover a missed delivery, run `$issues-pipeline` in T3. The webhook accepts HTTP requests only. Manual intake and one-time T3 tasks use the same [dispatcher prompt](../.agents/skills/issues-pipeline/WAKE.md) to recheck open reports, skip published issues and wait on active leases.

After finalizing, the coordinator checks the queue and schedules nothing if it is idle. Once any required wakeup is confirmed, it can remove its own pending guard and watchdog by the task IDs received from the dispatcher. Recovery timers can still fire during long runs or after failures. If fetching main fails or GitHub intake retries run out, restore access and run `$issues-pipeline` again.

Substantive blockers remain stopped until the title or body changes and a new wakeup occurs. Edits alone do not trigger a run. Keep the database when restarting T3. Use `python -I -B .agents/skills/issues-pipeline/scripts/issues_pipeline.py plan` from trusted main to check the queue without claiming work.

### Release Pipeline

[`pr-quality-gates.yml`](../.github/workflows/pr-quality-gates.yml) checks every PR to `main` on GitHub's Windows runners, without a T3 thread:

1. It merges the PR with the latest `main` and runs all eight static gates **and** the impacted tests, even when one fails early. The rules and scripts come from `main`.
2. The findings are saved as the `gate-report-<head sha>` artifact and shown in the run summary. The check turns red for `CRITICAL`, `HIGH` or a gate that could not run.
3. A signed webhook wakes the T3 dispatcher, retrying for two hours if T3 is restarting. With no findings its agent merges the PR. With any finding it opens one thread, on the least busy of the owner's linked devices, that follows the [runbook](../.agents/skills/release-pipeline/SKILL.md): up to three workers fix everything in one pass, every gate runs again, any findings left over are logged in [tech debt](../docs/tech-debt.md) and an agent merges. If the PR conflicts with `main`, an escalation worker in that thread resolves the conflict first, even when the PR has already had its one pass.

`MEDIUM` and `LOW` findings count too, unless they are already open in tech debt. The gates read whole files, so an old warning would otherwise return with every PR that touches the file. Drafts are checked but not merged. A PR whose report is older than `main` is checked again before it merges. GitHub skips `pull_request` workflows when a PR conflicts with `main`, so [`pr-conflict-trigger.yml`](../.github/workflows/pr-conflict-trigger.yml) (using `pull_request_target` without ever checking out PR code) wakes T3 immediately on conflicting PRs; an escalation worker resolves the merge conflicts and pushes **before** deterministic quality gates run, without consuming the PR's findings remediation pass. The `sweep` job remains as a backstop whenever `main` moves and on a schedule, waking T3 for newly conflicting or stranded PRs and starting skipped gates. A `release-pipeline` status on the PR shows which device is working and how it ended. The dispatcher frees a PR whose remediation thread died and starts another, up to three in all. To check a PR again by hand, run the workflow from `main` with its number. Without a number it sweeps now. You can also run `$release-pipeline` in T3 to go through the queue now.

GitHub's runner never downloads art, so it does not use up the LFS allowance. When a PR changes art, or a failing test suite reads some, the report says that art checks are owed. The dispatcher's script then runs the gates again in the background on the T3 host, which keeps the files cached, and other PRs carry on meanwhile. That needs no thread, and missing art is never reported as a defect.

### Verification Pipeline

Every night at 12:00 AM Eastern a scheduled T3 task audits everything committed to `main` in the last 24 hours. It is separate from PR validation: no PR waits for it, and the Release Pipeline keeps its own rules, settings and state. [DEC-174](../docs/decisions.md#nightly-verification) records the owner's decision and the [runbook](../.agents/skills/verification-pipeline/SKILL.md) describes each step.

1. Three diff-scoped checks run in parallel with warm gate, build, DDC, and dependency caches and strict per-stage timeouts. The Release Pipeline gates read the day's range via `--cache-dir`. Three models from different providers review a pre-bundled diff and overlap voting with playtest/art-audit, short-circuiting as soon as 2-of-3 seats agree (with zero loss in 2-of-3 rigor). When the 24h diff touches game or art files, incremental warm builds, single-launch walk+stills batches, diff-scoped C++ test filters, and scoped views run; non-game/non-art diffs skip playtest and art-audit cleanly.
2. Up to three parallel workers fix findings together, polled on short 30-second slices. What stays open is logged in [tech debt](../docs/tech-debt.md).
3. Worker edits fast-fail on local/affected gates and tests before triggering full re-verification (warm static gates across the full window, affected/previously-failed tests, and fix-scoped game checks). The fixes go into one PR labelled `[VERIFICATION]`. An escalation worker resolves any conflict with `main`, and the PR merges by itself. It stays open as a draft only when a conflict cannot be resolved, when the fixes break something that worked before, or when that cannot be checked.

The settings are in `verificationPipeline` in [orchestrator.json](../.agents/orchestrator.json): the schedule, models, camera views, strict per-stage `timeouts`, persistent `cache` directories, limits, and PR label. The gate list, art path routing, and tech debt file come from `releasePipeline`. Use `$workflow models` to change a model.

### Commit checks

- **Git Pre-Commit Hook (`bash tools/install-git-hooks.sh`)**: Runs the instant static safety tier (`repo-hygiene`, `config-integrity`, `security-privacy`, `python-quality`, `ue5-cpp-safety`) on staged files.

## Explicit waivers

To waive a specific deterministic finding in `docs/decisions.md`, record `WAIVED: <FINDING-ID>` (for example,
`WAIVED: CQ-F-001`) alongside the owner's reason. The gate still lists the finding in its report marked
`(WAIVED)` and does not fail on it.

## Running the gate test suites

Run these suites from a full repository checkout. The exported `trustedRoot` snapshot omits `tests/pipeline_git_fixture.py`, which the release and verification pipeline suites import.

```bash
python -m unittest discover -s quality-gates/tests -v
python -m unittest discover -s .agents/skills/issues-pipeline/scripts -v
python -m unittest discover -s .agents/skills/release-pipeline/scripts -v
python -m unittest discover -s .agents/skills/verification-pipeline/scripts -v
python -m unittest discover -s .agents/skills/workflow/scripts -v
python -m unittest tests/test_pipeline_git_fixture.py -v
```
