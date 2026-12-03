# WWM comparison and iteration record

The owner requested original assets approaching a 90/100 Where Winds Meet style match, in-engine side-by-side comparisons, broad improvement to 75 before polishing any asset to 90, and a stop after either three consecutive gains below two points or ten passes. This record implements that review procedure; it does not change the art contract or claim owner acceptance.

**Current result: blocked before pass 1.** The checkout has no Unreal project, imported assets, Development build or `Content/Data/look.json`. No Unreal editor was found on PATH or in `/workspace`, `/opt` or `/usr/local`. There are no in-engine before/after captures, numerical scores or completed passes. Existing Blender proofs remain source inspections. Source technical PASS is not a style score.

- [Selected references](references.md): thirteen inspected reference views, mapped to all seventeen ART categories. The PDF contributes two views from one page. External screenshots remain reference-only.
- [Per-file ledger](asset-ledger.json): all 122 contracted files, plus ART-009 lighting and ART-017 outer-land integration. Scores are null and pass lists are empty.
- [Full summary table](asset-status.md): one row per deliverable.
- [Category priorities](categories.json): terrain, ground, rock, trees, undergrowth, skyline, outer land and shared lighting first; then water, sky, weather, leaves and persistent UI; then occasional panels/loading.

## How a measured pass works

1. Import the exact source revision into the approved Unreal project. Record the source SHA-256, game/build commit, engine version, material/configuration hashes, graphics settings and resolution. A mask, normal map or atlas is evaluated through its rendered material, never by comparing the raw data image to a game screenshot.
2. Capture the unchanged baseline at the approved ordinary, close and overview camera positions. Record camera transform, zoom/FOV, season, time, weather and exposure state. Include the asset's relevant seasonal/wet/snow variants, all exposed rock faces, terrain seam/border views and UI states. Use the same setup for before and after; a shared light/material change requires rechecking all affected assets.
3. Place each ungraded game capture beside the relevant reference view. Label source, crop and scale. Preserve the original capture separately; comparison resizing must not hide defects. Compare at similar on-screen asset size. WWM's third-person framing does not replace the contracted management camera. Compare animation with short, repeatable clips as well as stills.
4. Record six component judgments, each from 0 to 100: palette, lighting, materials, silhouettes, proportions and detail. Use equal weights across applicable components; mark genuinely inapplicable components N/A with a reason. Do not award points for missing components. The mean is the visual-review score, with the weakest required camera/state determining the final asset score. Record the three largest observed gaps and the specific corrective change.
5. Fix the largest visible gaps, capture again under the same conditions, and append a pass. Keep before/after images, comparison image, component scores, total, delta, changes, remaining gaps and reviewer notes. Link all dependent source files to this evaluated appearance without inventing independent raw-texture scores. Commit the changed source files, provenance, evidence and ledger to `v0.1.0-spec` after each completed pass or coherent batch.

Scores are structured visual judgments, not measured percentages of WWM content. A score around 75 means the visual language is coherent but visible gaps remain; 90 means only minor differences in treatment remain at every required view/state. Technical contract compliance and originality are separate gates. Do not relax dimensions, triangle budgets, species, content scope or approved UI choices to raise a score. Report a demonstrated conflict if those limits prevent further progress.

## Order and stopping rules

- Work through the priority groups, fixing the weakest visible assets first. Bring **every deliverable** to at least 75 before deliberately polishing one toward 90. A blocked or unmeasured deliverable does not satisfy that gate. If an initial score is already 90, stop work on it while the rest catch up.
- Stop an asset at 90. Preserve its evidence and re-open only if a later shared change regresses it.
- A baseline is pass 0. After each edit-and-recapture pass, compare its score with the preceding comparable score. If each of the last three consecutive pass deltas is below 2 points, stop as plateau-blocked and explain the remaining bottleneck. A negative delta counts as below 2. Do not substitute a three-pass total gain.
- Stop after ten edit-and-recapture passes even without a plateau. Record the unresolved gap and what would unblock it. Reference changes or capture-setting changes require an explicit comparability note; never reset counters to evade a limit.
- Missing engine access is a dependency block, not a failed pass. Prior source iterations and format checks do not consume these ten passes. No 75/90 completion may be inferred from them.

## Required pass record

Each appended record contains `pass`, `date_utc`, `asset_paths`, `source_hashes_before`, `source_hashes_after`, `engine_version`, `build_commit`, `capture_settings`, `reference_ids`, `before_capture`, `after_capture`, `side_by_side`, `component_scores_before`, `component_scores_after`, `score_before`, `score_after`, `delta`, `biggest_gaps`, `changes`, `remaining_gaps`, `reviewer`, `status` and `commit`. Evidence paths and hashes must resolve to committed artifacts. Null scores are allowed only for an explicitly blocked/preflight record, never a completed pass.

## Current dependency handoff

The Implementer supplies ARCH-001's Unreal project/build and the relevant ARCH-003/005/006/007 integration. A compatible UE 5.8 rendering environment is required. The Designer then owns the visual comparisons, source corrections and ART-009 tuning using `Murim.ReloadLook`; the initial spec numbers are not final tuning. No engine installation, budget change or substitute renderer is assumed authorized by this record.

The Technical Writer still owns central `ArtSource/ART_README.md` credits; the complete [credit handoff](../credits-handoff.md) is ready. PT-27 owner acceptance remains separate from the numerical review. The owner approved source-art publication in DEC-062 after seeing the portfolio and Blender approximation. The initial push received HTTP 403; GitHub write access was subsequently confirmed for the authorized retry. Source publication removes the art-source dependency without closing the runtime gates. See [publication history](../publication-status.json).

## Independent review

The same-profile Designer verified all 124 ledger rows and their source hashes, category/reference mappings and stopping rules, with no new blocking defect in this preflight record. See [review.md](../review.md#wwm-iteration-preflight-review--2026-12-03). Motion and direct loading-animation references still need completion before judging animation; still-image selections do not establish those properties. No score or runtime acceptance was granted.
