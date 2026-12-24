# Tech Debt & Audit Backlog

Tracked follow-ups for **The Winds of Murim**. Automated PR audits append both unresolved blockers (left after remediation rounds) and non-blocking advisory/tech-debt findings here, deduplicated by HTML comment key (`<!-- td:pr-<N>:<slug> -->`).

## Unresolved Blockers

<!-- Items remaining after max remediation rounds are appended below. -->

## Advisory & Tech Debt

<!-- Non-blocking council and quality-gate follow-ups are appended below. -->

- [ ] **[PR #58 | `e4a0f4bf`] `Source/MurimGame/Private/World/MurimDoorActor.cpp:415` — Simplify the door camera clearance calculation** — Extract the swept bounds calculation from `TryNudgeCameraClearOnClose` to reduce its 77 lines and complexity of 18. Preserve sliding and hinged behavior. *(source: code-quality CQ-3 and CQ-6)* <!-- td:pr-58:murimdooractor-cpp-simplify-the-door-cam-4a4a3f7adf -->
- [ ] **[PR #58 | `e4a0f4bf`] `tools/dcc/regions/shuangjin/d2/subzone_e.py:73` — Share repeated D2 and D5 pavilion geometry** — Consolidate the common column, bracket, brace and roof routines with `d5/subzone_c.py` while preserving district dimensions. The 17 overlapping duplication findings cover the same group of helpers. *(source: code-quality CQ-7)* <!-- td:pr-58:subzone-e-py-share-repeated-d2-and-d5-pa-1fde67b9ac -->
- [ ] **[PR #58 | `e4a0f4bf`] `tools/ue_import/assemble_shuangjin.py:316` — Limit placement rewrites to intended changes** — The compiler now rewrites D2 through D5 without the drift check. Compare changed IDs with the expected edits before publishing each district. *(source: Claude)* <!-- td:pr-58:assemble-shuangjin-py-limit-placement-re-6b2f7b05b1 -->
- [ ] **[PR #58 | `e4a0f4bf`] `Source/MurimGame/Private/World/MurimDoorActor.cpp:33` — Expose stale mounts and test the 2 cm boundary** — Report the affected door ID and distance in development builds when the saved direction takes precedence. Test exactly 2 cm, just beyond it and a saved D4 fixture. *(source: Claude and Codex)* <!-- td:pr-58:murimdooractor-cpp-expose-stale-mounts-a-6a16249467 -->
- [ ] **[PR #58 | `e4a0f4bf`] `docs/specs/v0.2.16-technical-spec.md:120` — Separate the SJ0217 inventory from SJ0216 acceptance criteria** — Version the offline contract explicitly. Rows T-ENG-16 and T-TOOL-04 still reference 807 meshes and 1,048 rules while the new contract specifies 810 and 1,051. *(source: Claude)* <!-- td:pr-58:v0-2-16-technical-spec-md-separate-the-s-a638a2361b -->
- [ ] **[PR #58 | `e4a0f4bf`] `tools/city/build_layout.py:1907` — Define the D4 screen socket once** — Share the local mount (40, 140, 360) with `tools/dcc/shuangjin_common.py` and retain the independent world-space alignment check. *(source: Claude)* <!-- td:pr-58:build-layout-py-define-the-d4-screen-soc-5d624edd7c -->
- [ ] **[PR #58 | `e4a0f4bf`] `tools/dcc/build_shuangjin_interiors.py:2341` — Clarify the asset export arguments** — Parse the list after `--assets` separately from options so a trailing flag is not reported as an unknown asset. Reject incompatible modes explicitly. *(source: Gemini)* <!-- td:pr-58:build-shuangjin-interiors-py-clarify-the-b0c4837bfd -->
- [ ] **[PR #58 | `e4a0f4bf`] `tools/art/test_shuangjin_d3_integration.py:14` — Refresh the frozen placement baseline after integration** — Replace the in-memory reconstruction of historical rows with approved versioned digests at the next integrated release. Keep independent checks for intentional placement changes. *(source: Gemini)* <!-- td:pr-58:test-shuangjin-d3-integration-py-refresh-ca90f87c4b -->

## Resolved in UE 5.8.4

- [x] **[PR #58 | `e4a0f4bf`] `Source/MurimGame/Private/Tests/Integration/MurimIntegrationTests.cpp:3722` — Import the three missing interior meshes** — Imported and bound `SM_Int_Furniture_49` through `_51`. T-ENG-23 verified their names, 99 interiors and 609 counted variants. <!-- td:pr-58:murimintegrationtests-cpp-import-the-thr-5a77611987 -->
- [x] **[PR #58 | `e4a0f4bf`] `tools/ue_import/assemble_shuangjin.py:1859` — Rebuild the saved Shuangjin map with the revised D4 kit** — Reimported `SM_Kit_D4_03` and verified all six revised mounts, 32 new furnishings and 23 changed furnishings after reopening the saved map. T-ENG-24 passed. <!-- td:pr-58:assemble-shuangjin-py-rebuild-the-saved--08935eff1f -->
- [x] **[PR #58 | `e4a0f4bf`] `tools/ue_import/assemble_shuangjin.py:1205` — Align editor clearance with signed slide travel** — The assembly script now uses signed travel for the center and absolute travel for the width. All six revised screens had a clearance center of -82.5 cm and a half-width of 170 cm on the slide axis. <!-- td:pr-58:assemble-shuangjin-py-align-editor-clear-e13628d6c3 -->
