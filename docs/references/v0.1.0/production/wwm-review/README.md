# WWM comparison and iteration record

The owner requested original assets approaching a 90/100 Where Winds Meet style match, in-engine side-by-side comparisons, broad improvement to 75 before polishing any asset to 90, and a stop after either three consecutive gains below two points or ten passes. This record implements that review procedure; it does not change the art contract or claim owner acceptance.

**Current result: blocked before pass 1.** The checkout has no Unreal project, imported assets, Development build or `Content/Data/look.json`. No Unreal editor was found on PATH or in `/workspace`, `/opt` or `/usr/local`. There are no in-engine before/after captures, numerical scores or completed passes. Existing Blender proofs remain source inspections. Source technical PASS is not a style score.

- [Selected references](references.md): thirteen inspected reference views, mapped to all seventeen ART categories. The PDF contributes two views from one page. External screenshots remain reference-only.
- [Per-file ledger](asset-ledger.json): all 122 contracted files, plus ART-009 lighting and ART-017 outer-land integration. Scores are null and pass lists are empty.
- [Full summary table](asset-status.md): one row per deliverable.
- [Category priorities](categories.json): terrain, ground, rock, trees, undergrowth, skyline, outer land and shared lighting first; then water, sky, weather, leaves and persistent UI; then occasional panels/loading.

## Procedure

The measured-pass procedure, stopping rules, and required pass record now live in the version-independent [*Where Winds Meet* likeness review](../../../../wwm-likeness-review.md) ([DEC-094](../../../../decisions.md#art-direction-decisions)). Scoring is done by the [Art Reviewer](../../../../../agents/art-reviewer.md). This folder keeps v0.1.0's status, selected references, ledger, and category priorities.

## Current dependency handoff

The Implementer supplies ARCH-001's Unreal project/build and the relevant ARCH-003/005/006/007 integration. A compatible UE 5.8 rendering environment is required. The Designer then owns the visual comparisons, source corrections and ART-009 tuning using `Murim.ReloadLook`; the initial spec numbers are not final tuning. No engine installation, budget change or substitute renderer is assumed authorized by this record.

The Technical Writer still owns central `ArtSource/ART_README.md` credits; the complete [credit handoff](../credits-handoff.md) is ready. PT-27 owner acceptance remains separate from the numerical review. The owner approved source-art publication in DEC-062 after seeing the portfolio and Blender approximation. The initial push received HTTP 403; GitHub write access was subsequently confirmed for the authorized retry. Source publication removes the art-source dependency without closing the runtime gates. See [publication history](../publication-status.json).

## Independent review

The same-profile Designer verified all 124 ledger rows and their source hashes, category/reference mappings and stopping rules, with no new blocking defect in this preflight record. See [review.md](../review.md#wwm-iteration-preflight-review--2026-12-03). Motion and direct loading-animation references still need completion before judging animation; still-image selections do not establish those properties. No score or runtime acceptance was granted.
