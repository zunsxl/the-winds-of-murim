# The Winds of Murim

## Project overview

A single-player, third-person, open-world wuxia and xianxia action RPG for Windows 11. Players can walk through furnished shops in the Song and Jiangnan canal port of Shuangjin, cross its roofs using qinggong, explore Home Valley and look out over Yunchuan. Preserve this experience from Low through Cinematic.

[Owner decisions](docs/decisions.md) govern conflicts. Consult the relevant `DEC-*`, `PROC-*` and `ART-RULE-*` entries, [vision](docs/vision.md), [scope](docs/scope.md) and [art direction](docs/art-direction.md). Surface unresolved product or visual tradeoffs to the owner. Only the owner can waive a blocking finding by recording `WAIVED: <XX-F-NNN>` in the decision log.

This file supplies project knowledge to Planner and T3 agents. The [legacy JSON](project-profile.json) still configures existing tools. Use the profile and specifications from the approved revision for the whole ticket.

## Planning and dispatch

For a new T3 milestone, the Planner prepares four files under `docs/specs/`. The owner approves the contract. Leave all approved inputs unchanged throughout implementation.

| File | Approved content |
| --- | --- |
| `vX.Y.Z.md` | Player experience, scope, exclusions and acceptance criteria |
| `vX.Y.Z-technical-spec.md` | Architecture, shared interfaces, protected areas, design commitments, budgets, verification commands and required evidence |
| `vX.Y.Z-dag.json` | Schema 2 deliverables, required dependencies, acceptance references and checks. Render the compatibility tables from this file. |
| `vX.Y.Z-coverage.json` | Invariants, population definitions, rejected cases, any contractual counts or inventories and earlier findings |

Before approval, probe the riskiest end-to-end behavior on a disposable branch. Record measurements, uncertainties and any owner-approved tolerances. Keep only hard prerequisites in the DAG. Leave discretionary sequencing with the Orchestrator. Preserve the seven district stages and DEC-159 design decisions.

For schema 2, run the installed Planner validator with `--preflight --target <trusted SHA>` on the clean committed draft and `--approved --target <trusted SHA>` on the final commit. Resolve the target SHA independently from the configured remote. Recheck after changes to the target, spec or kit. Verify the independent review traced protected writes for every deliverable, including any with an empty `protectedReview` path list. For new city models, test the installed inventory selector, art gate, linter and regression fixtures against the proposed inventory. For changes to evidence or exceptions, trace the district review and capture readers. Require exact `approvedEdits` for necessary protected writes or land support on the target first. Leave ordinary file reservations to dispatch.

Start `vX.Y.Z-impl` at the validated spec commit. The Orchestrator plans the next ready work against the actual integration tip. Keep producers, consumers, fixtures and publication compatible at every integration. Resolve uncertain geometry with measured probes. Keep owner-approved layouts, fixed dimensions and protected placements locked. Derive other measurements within the contract and retain the evidence. Any change to a requirement, approved design, interface or budget needs owner approval and a revised approved contract.

For districts run `python -B tools/city/district_review.py technical --rolling --plan docs/specs/vX.Y.Z-district.json --evidence RUN/waves` in planning and preflight. Use the same evidence directory for stage reviews. A single street has one craft deliverable. Record each stage approval before advancing.

For schema 2 use the shared ticket checker's `plan` commands. Map `WORK-NNN` assignments to `ARCH-NNN` outcomes. Record the launch SHA, role, `owns`, `sharedEdits`, rationale and evidence outside the checkout in the run history. Use one isolated worktree per assignment. Parallel work requires verified dependencies, independent changes, disjoint paths and available resources. The worker chooses implementation details inside its reservation. If scope needs to move, preserve the stopped assignment and issue a new one. Keep remediation findings, retry budgets and failed evidence across changes.

After integration, reconcile actual diffs, production entry points and full item coverage against independent inventories. Verify rejected cases and replay combined assembly before dependent work. Record each required receipt. Require current candidate evidence for all deliverables, independent reviews and all existing release gates. Only the owner can authorize release of the exact candidate through T3. A changed candidate invalidates approval.

Existing schema 1 milestones keep their original approved ticket DAG, file ownership, coverage and audit rules. Never migrate a running milestone in place.

## Resource limits for T3

Run one version at a time in this repository. The limits below apply across its worktrees. A worker using a resource counts toward both the worker limit and the resource limit.

| Work | Maximum concurrent | Scope |
| --- | ---: | --- |
| Implementation tickets | 5 | Implementers and technical artists combined |
| Headless checks | 3 | Core, gates and offline art verification |
| Blender generation | 2 | Mesh, texture and offline rendering jobs |
| Unreal Engine and GPU verification | 1 | One shared slot for imports, editor sessions, engine tests and packaged playtests |

Keep the engine slot for the full operation. Queue competing requests. A deferred check needs its own result before claiming verification.

The following block supplies the Orchestrator with the trusted target branch policy. Read it from the target commit. A spec PR cannot override it. Visual approval is mandatory for Tier 2 and district contracts. Keep the Designer assessment separate from the cold Art Reviewer assessment.

<!-- t3-classic-policy -->
```json
{
  "rollingSchema": 2,
  "maxConcurrentWorkers": 5,
  "maxConcurrentHeadlessChecks": 3,
  "maxConcurrentBlenderJobs": 2,
  "maxConcurrentEngineSessions": 1,
  "ticketRetries": 2,
  "remediationRounds": 2,
  "playtesting": true,
  "visualReview": true,
  "releasePackaging": true,
  "releaseApproval": "supervised"
}
```

## Engine and toolchain

- Unreal Engine 5.8 loads `TheWindsOfMurim.uproject`. Required plugins include EnhancedInput, PythonScriptPlugin, EditorScriptingUtilities, PCG, Niagara, WorldPartition and FunctionalTestingEditor. Launcher builds use `UE_PLAYTEST_CONFIG=Development` for packaged playtests because they omit Test.
- Use C++20 and Python 3.11+ with the project's virtual environment. On Windows PowerShell 5.1, check `$LASTEXITCODE` after native commands. Use script files for multiline Python. Run Bash wrappers in Git Bash or WSL. Use `uv run --with pytest pytest tools/city/ -q --tb=short` for city tests when pytest is absent.
- Run `bpy` scripts inside Blender 5.2, for example `& $env:BLENDER_BIN -b --python <script.py> -- <args>`. Use Gaea 2 for the terrain pipeline. Keep machine paths in ignored `.env.local` via `UE_ROOT`, `UE_EDITOR_CMD`, `UE_UAT`, `BLENDER_BIN`, `GAEA_SWARM` and `PYTHON_VENV`.
- For WSL2 builds keep Git in the source checkout. Sync the non-Git Windows mirror through `tools/sync_win_mirror.sh` when `TWOM_USE_WIN_MIRROR` and `TWOM_WIN_MIRROR_DIR` are configured. Share the derived data cache through `TWOM_UE_DDC_DIR`. Batch editor steps with `tools/ue_import/run_ue_steps.py`.
- Hydrate Git LFS binaries before validation or import. These include `.uasset`, `.umap`, `.fbx`, `.glb`, `.blend`, `.terrain`, `.png`, `.exr`, `.tga` and `.wav`. Version changes must agree in `VERSION` and `Config/DefaultGame.ini` (`ProjectVersion=X.Y.Z`).

## Codebase layout and architecture

| Location | Responsibilities and constraints |
| --- | --- |
| `Source/MurimCore/` | Headless simulation depends only on Core. Use seeded random generators and integer fixed ticks. Exclude wall clocks, threads, `FMath::Rand`, `rand()`, `UE_LOG`, reflection, CoreUObject, Engine, UMG, Slate, Audio and UnrealEd. |
| `Source/MurimGame/` | Actors, components, subsystems, input, UI and `UMurimAnimInstance`. Guard editor APIs with `#if WITH_EDITOR` and all developer and test hooks with `#if !UE_BUILD_SHIPPING`. |
| `Source/MurimEditor/` | Editor-only utilities, excluded from Test and Shipping. |
| `Config/` | Engine, game, input, scalability and editor settings. |
| `Content/Data/` | Tunable JSON with integer `schemaVersion` and finite values. Warn and fall back safely on missing, oversized or malformed input. Cap ordinary files and partitioned city data at 64 KiB each unless the loader, SP-5 and RC-5 verify a specific exception. |
| `Content/Maps/` | Tickets writing World Partition maps also own `Content/__ExternalActors__/Maps/<Level>/` and `Content/__ExternalObjects__/Maps/<Level>/`. |
| `tools/`, `quality-gates/`, `tests/` | Authoring scripts, deterministic project checks, core and engine suites, scripted playtests, routes and baselines. |

Keep player-state mutations decoupled and omit replication overhead (DEC-095). Enable `bWarningsAsErrors` and follow `.clang-format` with four-space tabs, 120 columns and Allman braces. Use named collision constants and `LexTryParseString`. Handle errors explicitly. Unbind delegates and timers on teardown. Keep allocations, spawns and `GetAllActorsOfClass` out of Tick. Use `set -euo pipefail` in Bash and propagate failures.

## Art direction

Follow *Radiant Celestial Courts* (DEC-029, ART-RULE-001 through 004).

1. Grounded wuxia uses *Where Winds Meet* as an eye-level atmosphere reference. Use timber wharves, stone embankments, arch bridges, grey tiles, cream plaster, restrained cinnabar lacquer and natural PBR variation. Furnish all enterable buildings. In Home Valley favor bamboo, pines, willows and groundcover.
2. Mystical cultivation adds ordered amber and jade inscriptions and local stone or bronze formations. Keep the underlying material legible.
3. Celestial xianxia uses an original visual language of pale stone, suspended courts, selective gold, organized radiant geometry, soft white clouds and negative space (DEC-086).

Judge framing from 2–6 m behind the player at eye level. Maintain door widths of at least 1.6 m, corridors of 2 m and ceilings of 3.2 m. Preserve rooftop routes, seamless walk-in interiors and distant vistas (DEC-088, DEC-093).

Log every original, commercially licensed or CC0 asset in [the provenance manifest](ArtSource/ART_README.md). Keep `-LICENSE.txt` alongside static fonts. Never copy or trace third-party assets, extract game content or package reference mockups. For approved concept work the project provides `tools/art/generate_nano_banana.py`. Exit 42 indicates a host image generation fallback where authorized.

## Asset pipeline

Keep raw concepts, trim sheets, terrain and character sources under `ArtSource/`. Generate reproducible FBX meshes, packed textures and heightmaps in `Staging/`. Run `python tools/art/lint_art.py` and the art quality gate before importing into `Content/` with `tools/ue_import/run_ue_steps.py`. Never package raw sources.

- Use `T_`, `SM_`, `SK_`, `SKEL_`, `PHAT_`, `AS_`, `AM_`, `BS_`, `ABP_`, `IKR_`, `RTG_`, `M_`, `MI_`, `MF_` and `NS_` prefixes. Static collision uses `UCX_`, `UBX_`, `UCP_` or `USP_`.
- Use `_D` for sRGB color, `_N` for DirectX negative-Y normals, linear Masks for `_ORM` (occlusion, roughness, metallic) and `_MSK` (livery, wear, aging), `_T` for transmission and `_H16` for 16-bit heights. Mipmapped World and Effects PNGs must be power-of-two and at most 8192 pixels per side.
- Export triangulated binary FBX 7.4+ in centimeters with `UnitScaleFactor = 1.0`. Static meshes use Z up and X forward. Trees use opaque `M_MurimBark` with Wrap in slot 0 and masked `M_MurimFoliage` with Clamp in slot 1. Single-surface rocks, props and grass get one slot, modular architecture and hero furniture up to six.
- Keep Clamp UV0 in [0,1], macro density at 128–512 px/m and eye-level interiors and props at 256–1024 px/m. Limit anisotropy to 2.2:1. Leaf cards need mean `normal.z > 0.15` (DEC-061 through 065, DEC-093).
- Reuse `Content/Core/` materials for landscape, bark, foliage, grass, rock, water, sky and ridge clouds, and light shafts. Preserve `MF_MurimWeatherSurface`, `MPC_MurimWorldState` and `T_LUT_MurimShanshui` coupling.
- Inspect uncommitted Tier 2 checkpoints in `Saved/Previews/`. Include 1024×1024 OIDN-denoised Cycles views at 1.6–2 m, three-quarter and silhouette sheets, engine GBuffer swatches and UI sheets at 1280×720 or larger.

## Character pipeline

Use `SKEL_MurimHumanoid` with the root at the origin, uniform scale, negative Y forward and an A-pose bind (PROC-003, DEC-073). Build from approved original or licensed modular sources under `ArtSource/Characters/`. Retopologize and inspect generated assets before rigging.

Use normalized nonzero weights with at most four influences per vertex unless explicitly contracted for eight. Export animations with `add_leaf_bones=False`. Preserve face, finger, garment and hair detail in LOD0–1 at 2–6 m. Reduce secondary bones and fingers for crowds from LOD2. Use `PHAT_` collision for characters.

Bind `M_MurimSkin`, `M_MurimCloth` and `M_MurimHair` to the weather and mask pipeline. Check clothing for interpenetration with Chaos Cloth or secondary bones. Connect retargeting and animation assets through `UMurimAnimInstance`. Inspect turnarounds, near/mid/far views, six deformation poses, livery swatches and animation filmstrips.

## Quality presets

`Config/DefaultScalability.ini` defines Low, Medium, High, Epic and Cinematic across 16:9, 16:10 and 21:9. Account for UE 5.8 Substrate, Nanite, Lumen, VSM, RVT and TSR.

| Preset | Resolution | Purpose |
| --- | --- | --- |
| Epic | 2560×1440 | Visual sign-off captures |
| Low | 1920×1080 | Visual and structural completeness captures |

Performance requirements and performance measurements (FPS, frame-time, draw-call, and VRAM targets, `PT-15`, and profiling runs) are not required (DEC-161).

## Verification and quality gates

Run applicable checks from the project root with the real version and commit IDs. Record the command, result, revision and evidence location. Distinguish a failed check, a deferred check and missing evidence.

```sh
python quality-gates/run_gates.py product-spec art-inventory --spec docs/specs/vX.Y.Z.md
python quality-gates/run_gates.py requirements-architecture security-privacy --spec docs/specs/vX.Y.Z-technical-spec.md
python quality-gates/run_gates.py art-quality --spec docs/specs/vX.Y.Z-technical-spec.md
python quality-gates/run_gates.py code-quality correctness-maintainability security-privacy --base BASE_SHA --head HEAD_SHA --spec docs/specs/vX.Y.Z-technical-spec.md
python quality-gates/run_gates.py code-quality correctness-maintainability security-privacy --run-tests
bash tools/verify-all.sh --suite gates
```

Use `--require-imported` for the imported-art check. The verification wrapper accepts `--suite` with `gates`, `core`, `engine`, `art`, `playtest`, `build` or `all`. Apply `--filter`, `--spec` and `--use-mirror` where appropriate.

- Core tests map to `T-CORE-*`, engine automation to `T-ENG-*` and offline art validation to `LINT-ART-*`.
- Run packaged Win64 scenarios through `tests/playtest/run_playtests.py`. Use `--smoke --candidate` for a smoke check. Active playtests use Assert, Measure and Capture (`PT-15` is excluded per DEC-161).
- Verify the release archive and third-party notices with `tools/art/verify_release_notices.py` and `RELEASE_ZIP_PATH=<zip> bash tools/verify-all.sh --suite build` (T-TOOL-06).

## Review and release artifacts

Keep look-lock references in `docs/references/vX.Y.Z/`. Store the manifest and PDF copy in `Saved/Logs/look-lock/vX.Y.Z/`. The desktop copy is `vX.Y.Z-look-lock.pdf`.

For visual review under PROC-004 use `tests/playtest/vX.Y.Z-visual-review.md` and `tests/playtest/vX.Y.Z-art-review-v1.md`. Archive preliminary reviews and provisional CITY_PROGRESS updates on the implementation branch as audited work before freezing the candidate. Preserve the final independent verdicts, exact candidate SHA and hashes under the run directory and attach them to the PR evidence. Never amend the reviewed candidate solely to record its own verdict. If a change must land, audit it and repeat all affected reviews and gates. Preserve locked LFS baselines and their SHA-256 `MANIFEST.json` under `tests/playtest/baselines/vX.Y.Z/`. Art audits go in `docs/art_audit_findings_vX.Y.Z.md`.

For an authorized Win64 Shipping release use `RunUAT.bat BuildCookRun -platform=Win64 -clientconfig=Shipping -build -cook -stage -pak -iostore -unattended -utf8output`. Stage `Build/Notices/NOTICES.txt` and `Build/Notices/ThirdPartyNotices/`. Exclude debug symbols. Verify `TheWindsOfMurim-vX.Y.Z-win64.zip` and its `.sha256` before publishing under tag `vX.Y.Z`. Preserve local environment settings, shared caches, unmerged work and evidence needed for recovery. This profile grants no release or cleanup permission.

## Shuangjin district assignments

Apply this section only when the approved milestone has a district contract. Follow [district review](docs/district-review.md) and the [city expansion playbook](docs/city-expansion-playbook.md). Keep technical verification, artistic acceptance, exceptions and release approval separate. Carry unresolved findings across retries. Before the role's final output block, emit one `CITY_FINDING` JSON line per unresolved issue. Use the states `open`, `assigned`, `corrected_awaiting_verification` and `independently_verified`. Reaching the two-round offline render limit across attempts never clears a defect.

### Planner

Reconcile [carried exceptions](docs/reviews/district-exceptions.json) and open findings before expanding scope. Choose a representative street (`scopeMode` of `street`, at most one Wave 3 craft ticket and remaining areas marked `out_of_scope`) or one district (`district`, two to five disjoint zones and a named `integrationLead`). Include `docs/specs/vX.Y.Z-district.json` alongside the contract graph. Specify positive and unacceptable references, deliberate empty spaces, ten-field building briefs by tier, named reviewers, and proof cameras with `expectedSubjectId`, `requiredFeatures` and `maxOcclusion`. Require clear, rain, snow, night and sheltered witnesses.

Encode the seven ordered stages as required deliverable dependencies covering foundation, architecture, craft, micro-detail, weathering, integration and acceptance. Keep stable `ARCH-NNN` references in the district plan and link their execution receipts through the assignment history. Preserve DEC-159 creative approvals and mandatory stage reviews. Reserve time for layout revisions, package rebuilds and a combined repair pass. Keep parallel write sets disjoint.

### Implementer

Rebuild the candidate survey. Reconcile every changed entrance and interior and both travel directions on every active street. Verify camera subjects, routes, weather, shelter and all five effective PT-29 renderer presets independently. Record the source revision and package hashes in `build-manifest.json`. Preserve failed or crashed captures in quarantine. Check shelter, lighting and navigation independently of image quality.

### Technical Artist

Show a specific interrupted activity grounded in each building's history and exposure. Model weight, contact, deformation, ties, compression, repair and wear in cloth, paper, wicker and timber. Preserve intended empty spaces and travel lanes. Compare matched views at 0.5, 1, 2 and 3 m and back on the street. Separate Wave 4 micro-detail from Wave 5 weathering. Compare aging before and after at day, dusk and night. Avoid uniform grime and copied damage.

The Wave 6 integration lead walks the merged street both ways, checks seams, terrain, shelter, weather and night balance, and owns the combined repair pass. Reopen foundation or architecture when adding props cannot fix a bare approach or blank wall.

### Playtester

Run the full diff-scoped packaged matrix initially. For an explicit targeted recheck, cover the previous findings and all surfaces changed during repair. Retain each PNG, metadata sidecar, movement trace and quarantined failure against the exact build. Walk both directions, look sideways, enter changed shops and inspect exits. Revisit risks in clear weather, rain, winter snow, dusk and night. Capture the four close distances at day, dusk and night. Check focus, occlusion, visibility, clipping, popping, stretched snow, wet covered paving, blown highlights, repeated PT-29 presets and unusable framing.

### Code Reviewer

Review read-only. Match approvals, tests, `build-manifest.json`, `packaged.json`, `manifest.json` and receipts to the same candidate. Reject altered captures, stale evidence, incomplete changed sets and missing PT-29 preset coverage. Verify dispositions of carried exceptions. Exclude waived and `released_by_exception` candidates from automatic benchmark promotion.

### Art Reviewer

Review read-only. Record and freeze the activity inferred from `anonymous/` before revealing the brief. Compare the result with references, rejection criteria, histories, framing confirmations (`cameraConfirmations`) and intended empty spaces. Examine each changed shop from the entrance and inside. Compare matched aging, activity and wear at all four close distances.

Score each category from 1 to 5 with a minimum of 4, at least 85/100 per zone and `livedInVerdict: PASS`. Score micro-detail and weathering separately. Critique the five weakest street views, five weakest architectural views and at least one weak interior, repeated pattern, transition and open space. Distinguish camera faults from scene defects. Reject sterile, bare-floorboard or uniformly dirtied scenes. Verify every resolution against evidence with `verifiedBy != owner` and return results to the evidence custodian. Never promote a waived candidate automatically.
