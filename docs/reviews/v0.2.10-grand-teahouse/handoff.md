# Grand Teahouse Kitchen & Guestrooms (`v0.2.10`) · UE5 Integrated & Captured · Ready for Cold Art Reviewer Sign-Off

- **PR:** `#34` (`v0.2.10 -> main`) — D4 `LM_GrandTeahouse` Ground-Floor Kitchen veranda/hearth & Floor 2 Guestrooms suite craft (`ART-025`, `ART-026` Lock B *Ink & celadon*, `DEC-125`)
- **Final FBX:** `Staging/Meshes/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int.fbx` (`64,820` tris, `282` UBX, byte-identical repeat export SHA-256 `4a334e0a9330904a828bbfff74060f9a1070094d078ab2d26a606b0fd0013e64`)
- **Evidence:** [Post-remediation `1600×900` Cycles review plates](images/) · [Packaged Win64 `Epic 2560×1440` UE5 captures](ue5-captures/) · [UE5 integration & playtest report](monitor.md)

## Remediation Pass #2 Summary (Art Reviewer & Code Review Findings)

1. **Zero Floating Components in Floor 2 Guestrooms & Kitchen (`40 -> 0` detached components):**
   - Extended all 9 pleated canopy bed drapes to `z = 764..987` (`h = 223`) seating cleanly into the canopy top rails while staying strictly outside `Bay0` bed AABB (`0` clips).
   - Connected all 4 canopy key-fret friezes (`z = 964..986.5`, length `bw - 4` / `bd - 4`) into both the top rails and corner posts with zero coplanar overlap.
   - Seated all 4 canopy corner post finials (`z = 991..997`) and the top canopy fabric valance dust-cloth (`z = 989.5..991.0`, `bw - 4` × `bd - 4`) cleanly into the top rails.
   - Seated all 4 suite-divider key-fret strips (`local y = ±6.5`, depth `3`) `1.0 cm` into the `LIME` plaster panel faces (`y = ±6.0`).
   - Relocated both suite-divider wall-lantern brackets & lantern assemblies to `y = -6` and `y = 194`, embedding `4.0 cm` directly into the solid vertical door jambs (`x ∈ [dx-10, dx+10]`, `y ∈ [-12, 4]` / `[184, 200]`) while keeping the full `180 cm` clear doorway unobstructed.
   - Seated the Kitchen veranda key-fret frieze (`y = ky0 - 2.5`, depth `4`) cleanly into the front eaves girder face (`y = -560.0`).
2. **Eliminated `248.0 cm²` Kitchen Spice Rack vs West-Court Window Sill Coplanar Z-Fighting:**
   - Stepped the floor-anchored & wall-backed 2-tier Kitchen crockery/spice dresser to `z = 0..98` (posts `z = 0..97`, top rail `z = 92.5..98.0`, shelves `z = 50..55` and `86..91`, jars `z = 55..72` and `91..106` at `y = -222`), staying cleanly below the existing west-court window sill (`cid=255`, `z = 99..109`, `y ∈ [-213, -187]`) and leaving the glazed west-court fanlight window (`z = 116..285`) completely unobstructed.
3. **Permanent Regression Guards (`tools/art/test_shuangjin_sites.py`):**
   - Added `self.assertTrue(drape_mask.any())` non-vacuity guard on canopy drape checks.
   - Added full AABB contact-graph zero-floating-component check across all new `teahouse_kitchen_and_guestrooms` components (`floating == []`).
   - Extended the coplanar Z-fighting check to compare new geometry against **both new and existing interior geometry** (`0` mixed-material pairs, `0` planes `> 25 cm²`).
4. **UE5 Editor Integration, Packaged Win64 Captures & Review Plates:**
   - Reimported `SM_Landmark_GrandTeahouse_Int.fbx` into `Content/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int.uasset` via serialized `sj-import` → `sj-rebind` → `sj-readback` (`LINT-ART-08` PASS).
   - Packaged Win64 `Development` (`RunUAT BuildCookRun`, `1,727` packages, `1m05s`) and captured fresh `Epic 2560×1440` `PT-17`, `PT-19`, `PT-30`, and dual-tier `PT-15` telemetry under [`ue5-captures/`](ue5-captures/).
   - Rendered 6 post-remediation `1600×900` Cycles OIDN review plates under [`images/`](images/).
5. **Provenance Manifests Updated:**
   - Updated `ArtSource/ART_README.md` and `ArtSource/Shuangjin/CITY_PROGRESS.md` with exact `4a334e0a9330904a…` SHA-256, `282 UBX`, remediated geometry descriptions, and review archive links.
