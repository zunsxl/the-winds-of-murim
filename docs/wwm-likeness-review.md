# The Winds of Murim — *Where Winds Meet* Likeness Review

> **Status:** Standing procedure, every version; see [DEC-094](decisions.md#art-direction-decisions).
> **Applies:** ART-RULE-001 and ART-RULE-002 ([Art sourcing rules](decisions.md#art-sourcing-rules)).
> **Roles:** The [Art Reviewer](../agents/art-reviewer.md) scores; the [Designer](../agents/designer.md) corrects
> source art and the [Technical Artist](../agents/technical-artist.md) corrects materials, lighting, and engine
> settings ([DEC-102](decisions.md#standing-rules)); each recaptures after its fixes.

This procedure scores how closely in-game art matches the visual style of *Where Winds Meet*. It uses in-engine
captures taken from this game's camera. It moved here from the
[v0.1.0 iteration record](references/v0.1.0/production/wwm-review/README.md), which keeps v0.1.0's status,
references, and ledger.

Scores are structured visual judgments, not measured percentages of *Where Winds Meet* content. A score around 75
means the visual language is coherent but visible gaps remain; 90 means only minor differences in treatment
remain at every required view and state. Technical contract compliance (the `art-quality` gate) and originality
(ART-RULE-003) are separate checks. Do not relax dimensions, triangle budgets, species, content scope, or approved
UI choices to raise a score. Report a demonstrated conflict if those limits prevent further progress.

The high-realm celestial look is outside this review (ART-RULE-004, DEC-010). Mark it `N/A — outside WWM target`;
the Designer's capture review judges it against [docs/art-direction.md](art-direction.md).

## Inputs per version

- **References:** the selected reference views for the version, mapped to its `ART-XXX` categories, under
  `docs/references/vX.Y.Z/` (for example v0.1.0's
  [references.md](references/v0.1.0/production/wwm-review/references.md) and
  [categories.json](references/v0.1.0/production/wwm-review/categories.json)). A version without its own set reuses
  the latest one. External screenshots stay reference-only and never ship.
- **Captures:** in-engine captures from the version's build (for example `Saved/Verify/<sha>-playtest/`). Blender
  previews, source textures, and mockups are not in-game art and cannot be scored.
- **Record:** `tests/playtest/vX.Y.Z-wwm-review.md`, written by the Art Reviewer.

## How a measured pass works

1. Import the exact source revision into the approved Unreal project. Record the source SHA-256, game/build commit,
   engine version, material/configuration hashes, graphics settings, and resolution. Evaluate a mask, normal map, or
   atlas through its rendered material, never by comparing the raw data image to a game screenshot.
2. Capture the unchanged baseline at the approved ordinary, close, and overview camera positions. Record camera
   transform, zoom/FOV, season, time, weather, and exposure state. Include the asset's relevant seasonal, wet, and
   snow variants, all exposed rock faces, terrain seam and border views, and UI states. Use the same setup for
   before and after; a shared light or material change requires rechecking all affected assets.
3. Place each ungraded game capture beside the relevant reference view. Label source, crop, and scale. Preserve the
   original capture separately; comparison resizing must not hide defects. Compare at similar on-screen asset size.
   *Where Winds Meet*'s third-person framing does not replace the contracted management camera. Compare animation
   with short, repeatable clips as well as stills.
4. Score six components, each from 0 to 100: **palette, lighting, materials, silhouettes, proportions, and
   detail**. Weight applicable components equally; mark a genuinely inapplicable component N/A with a reason. Do
   not award points for missing components. The mean is the visual-review score, and the weakest required camera
   or state determines the final asset score. Record the three largest observed gaps and the specific corrective
   change for each.
5. The Designer (source art) or the Technical Artist (engine side) fixes the largest visible gaps and captures
   again under the same conditions via the `PT-N` capture playtest (`DEC-063`); when an item has both source-art and
   engine-side findings, land the source-art fix before tuning the engine side. The Art Reviewer scores the new pass.
   Keep before/after images, the comparison image, component scores, total, delta, changes,
   remaining gaps, and reviewer notes. Link all dependent source files to the evaluated appearance, without
   inventing independent raw-texture scores. Commit the changed source files, provenance, evidence, and record to
   the version's branch after each completed pass or coherent batch.

## Order and stopping rules

- Work through the priority groups, fixing the weakest visible assets first. Bring **every deliverable** to at
  least 75 before deliberately polishing one toward 90. A blocked or unmeasured deliverable does not satisfy that
  rule. If an initial score is already 90, stop work on it while the rest catch up.
- Stop an asset at 90. Preserve its evidence, and reopen it only if a later shared change regresses it.
- A baseline is pass 0. After each edit-and-recapture pass, compare its score with the preceding comparable score.
  If each of the last three consecutive pass deltas is below 2 points, stop as plateau-blocked and explain the
  remaining bottleneck. A negative delta counts as below 2. Do not substitute a three-pass total gain.
- Stop after ten edit-and-recapture passes even without a plateau. Record the unresolved gap and what would unblock
  it. Reference changes or capture-setting changes require an explicit comparability note; never reset counters to
  evade a limit.
- Missing engine access is a dependency block, not a failed pass. Source iterations and format checks do not
  consume these ten passes, and no 75 or 90 result may be inferred from them.

## Required pass record

Each appended record contains `pass`, `date_utc`, `asset_paths`, `source_hashes_before`, `source_hashes_after`,
`engine_version`, `build_commit`, `capture_settings`, `reference_ids`, `before_capture`, `after_capture`,
`side_by_side`, `component_scores_before`, `component_scores_after`, `score_before`, `score_after`, `delta`,
`biggest_gaps`, `changes`, `remaining_gaps`, `reviewer`, `status`, and `commit`. Evidence paths and hashes must
resolve to committed artifacts. Null scores are allowed only for an explicitly blocked or preflight record, never
a completed pass.
