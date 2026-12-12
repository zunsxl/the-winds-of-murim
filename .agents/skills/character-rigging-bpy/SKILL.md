---
name: character-rigging-bpy
description: >-
  Guides headless Blender 5.2 (bpy) 3D character assembly, modular garment and
  hair fitting, canonical skeleton binding, weight transfer and normalization,
  skeletal LOD bone reduction, binary FBX 7.4+ skeletal/animation export, and
  posed deformation plus eye-level/multi-distance readability sheets under
  tools/characters/. Use when authoring or processing SK_* skeletal meshes,
  robes, rigs, or animation FBXs. Don't use for static environment meshes (use
  blender-headless-bpy) or UE5 skeletal import/retargeting (use
  ue5-skeletal-anim-pipeline).
---

# Headless Blender 5.2 (`bpy`) Character & Rigging Pipeline

All 3D character processing, modular garment fitting, rigging/weight transfer, skeletal LOD preparation, and deformation preview rendering in *The Winds of Murim* run deterministically via headless Blender scripts committed under `tools/characters/` (exporting from `ArtSource/Characters/` into `Staging/Characters/`).

## 1. Headless Execution Command

Load `BLENDER_BIN` from `.env.local` (never hardcode user paths — `SP-2`):

```bash
"${BLENDER_BIN}" --background --factory-startup \
  --python "tools/characters/<script>.py" -- --output "Staging/Characters/SK_<Character>.fbx"
```

Always separate script arguments after `--` and parse `sys.argv[sys.argv.index("--") + 1:]` with `argparse`.

## 2. Canonical Skeleton & Sourcing Rules (`PROC-003`, `ART-RULE-003`)

- **Approved Base Sources Only:** Build `Tier 2` characters from approved original builds or commercially licensed / CC0 clean humanoid base rigs under `ArtSource/Characters/` (provenance recorded in `ArtSource/ART_README.md`). Never ship raw uncleaned Image-to-3D (`ArtSource/Raw3D/`) watertight mesh soup or blind procedural math humans as production skeletal meshes.
- **Single Canonical Humanoid Skeleton (`SKEL_MurimHumanoid`):** All villager, disciple, and elder modular parts share the same canonical bone hierarchy, bone naming, and **A-pose** bind pose so animations and robes share cleanly across the entire roster.
- **Root & Transform Invariants:**
  - Armature object named `root` (or configured without extra double-root wrapper per UE5 FBX importer convention), root bone at `(0, 0, 0)` with identity rotation and uniform scale `(1, 1, 1)`.
  - **Coordinate System & Units:** Z-up, centimeters (`scene.unit_settings.system = 'METRIC'`, `scale_length = 0.01`, `UnitScaleFactor = 1.0`).
  - **Facing Axis:** Standard UE5 humanoid skeletal meshes face **`-Y` forward** (so `CharacterMovementComponent` / `UMurimAnimInstance` `+X` Actor forward aligns after the standard `-90°` mesh yaw offset) unless the spec explicitly contracts `+X` skeletal forward. Lock and validate one convention across every `SK_*` and `AS_*` FBX—never mix axes.

## 3. Topology, Weighting, Cloth & Skeletal LODs

- **Deformation-Safe Topology:** Preserve clean edge loops at shoulders, elbows, wrists, spine, hips, knees, ankles, and wide wuxia sleeves/skirts before final export triangulation. Never run destructive remeshers across skinned joints.
- **Skin Weights:**
  - Transfer weights cleanly from the canonical base body or cage mesh to modular robes/garments using `DATA_TRANSFER` (`VGROUP_WEIGHTS`, nearest interpolated face) followed by smooth/cleanup passes.
  - Enforce **max 4 bone influences per vertex** (`bpy.ops.object.vertex_group_limit_total(limit=4)`) unless the spec explicitly contracts `8`, normalize all weights (`vertex_group_normalize_all`), and assert **zero unweighted vertices** (`sum(w) > 0.999` for every vertex).
- **Robe & Garment Articulation:** Use contracted secondary skirt/sleeve/sash bone chains or clean vertex-group cloth masks (pinning waist/collar/shoulders `0.0`, grading lower hem `0.0 → 1.0`) so martial stances and strides do not cause leg/thigh interpenetration.
- **Skeletal LODs & Bone Reduction:** Generate `LOD0`–`LOD3` (or export clean LOD meshes per contract) within Part 3 per-tier budgets. Preserve full hero/near-camera face, finger, cloth and hair fidelity at `LOD0`–`LOD1`. For distant crowds (`LOD2+`), progressively reassign finger, facial and secondary ribbon/cloth weights to retained parent bones before removing bones.
- **FBX Export Settings:** Binary FBX 7.4+, `object_types={'ARMATURE', 'MESH'}` for `SK_*` (`bake_anim=False`, `add_leaf_bones=False`, `use_mesh_modifiers=True`, triangulated, zero cameras/lights), and `object_types={'ARMATURE'}` with `bake_anim=True` (`bake_anim_use_all_actions=False`, `add_leaf_bones=False`) for `AS_*` animation clips.

## 4. Mandatory Render & Deformation Checkpoints (`Tier 2: Production`)

Never commit skeletal FBX outputs without rendering and visually inspecting non-committed previews under `Saved/Previews/`:
1. **Turnaround & Eye-Level Multi-Distance Readability Sheet:** Render OIDN-denoised Cycles front, side, back, and 3/4 views plus third-person eye-level previews at **close `2–6 m` over-the-shoulder**, **mid-distance across a street block**, and **far crowd/vista distance** (`ART-RULE-002`, `DEC-093`). Check hero cloth and hair detail, distinct role/rank silhouettes, and non-shimmering crowd shapes against `docs/references/vX.Y.Z/`.
2. **Deformation Stress-Test Pose Sheet:** Pose the rigged character in **6 standard test poses** (bind A-pose, arms raised overhead, deep martial horse stance / crouch, full running stride, overhead sword/palm strike, and robe/sleeve sway) and inspect for skinning spikes, shoulder/hip collapse, wrist candy-wrapper twisting, and cloth-through-body clipping.
3. **Staging Gate:** Run skeletal `LINT-ART-*` and `art-quality` before UE5 import:

```bash
.venv/bin/python quality-gates/run_gates.py art-quality \
  --spec docs/specs/vX.Y.Z-technical-spec.md --art-dir Staging
```
