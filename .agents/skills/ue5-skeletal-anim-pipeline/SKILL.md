---
name: ue5-skeletal-anim-pipeline
description: >-
  Guides headless Unreal Engine 5.8 Python import and wiring for 3D characters,
  skeletal meshes (SK_*), canonical skeletons (SKEL_*), Physics Assets
  (PHAT_*), Chaos Cloth / anim dynamics, character livery materials (_MSK /
  Custom Primitive Data), IK Rig (IKR_*), IK Retargeter (RTG_*), animations
  (AS_*/AM_*), Blend Spaces (BS_*), and Animation Blueprints (ABP_*) under
  tools/ue_import/. Use when importing or validating skeletal character assets
  and animation graphs. Don't use for Blender rigging/skinning (use
  character-rigging-bpy) or static environment import (use ue5-python-import).
---

# UE5.8 Headless Skeletal, Character & Animation Pipeline

All character assets under `Content/Entities/Characters/` and character Master Materials under `Content/Core/` must be imported, wired, and verified via deterministic headless scripts under `tools/ue_import/` rather than unscripted editor clicks (`PROC-003`).

## 1. Headless Execution Command

Load tool paths from `.env.local` (never hardcode machine paths — `SP-2`):

```bash
"${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
  -ExecutePythonScript="tools/ue_import/<character_script>.py" \
  -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
```

Required UE5 plugins: `PythonScriptPlugin`, `EditorScriptingUtilities`, `IKRig`, `ControlRig` (when contracted), `ChaosCloth` (when contracted).

## 2. Character Asset Prefixes & Import Invariants (`docs/project-profile.md`)

| Prefix / Suffix | Asset Type | Required UE5 Import & Asset Invariants |
| :--- | :--- | :--- |
| `SKEL_*` | Canonical Skeleton | Shared across all modular humanoid characters (`SKEL_MurimHumanoid`), standard sockets (`hand_r_weapon`, `hand_l_prop`, `back_sheath`, `head_ornament`), zero non-uniform scale |
| `SK_*` | Skeletal Mesh | `import_as_skeletal = True`, bound to existing canonical `SKEL_*`, `convert_scene_unit = False` (cm FBX), `use_t0_as_ref_pose` per contract, max `<= 4` skin weights/vertex (unless contracted `<= 8`), skeletal LODs with progressive bone reduction |
| `PHAT_*` | Physics Asset | Clean capsule/sphyl bodies covering pelvis, spine, head, limbs; no oversized or overlapping root collision; skeletal bounds scale tuned against animation frustum-cull pops |
| `AS_*` / `AM_*` | Anim Sequence / Montage | Bound to canonical `SKEL_*`; explicit root motion vs. in-place locomotion flags; exact contracted Anim Notify names for `Implementer` gameplay/combat/work hooks |
| `BS_*` / `ABP_*` | Blend Space / Anim Blueprint | Parented to `Implementer`'s contracted `UMurimAnimInstance` C++ base class (or Part 2 variable contract); zero Blueprint compile errors/warnings |
| `IKR_*` / `RTG_*` | IK Rig / IK Retargeter | Deterministic retarget chains from licensed mocap/source rigs onto `SKEL_MurimHumanoid` with foot-locking/root-height preservation |
| `T_*_MSK` | Livery / Wear / Aging Mask | `sRGB = False`, `TC_Masks` (e.g., R = Primary robe dye, G = Secondary trim/sash, B = Accent/emblem, A = Wear/dirt or aging blend) |

## 3. Character Shading, Cloth & Crowd Performance

- **Shared Character Master Materials:** Author and reuse `M_MurimSkin` (subtle subsurface scattering at eye level), `M_MurimCloth` (UE 5.8 Substrate cloth/sheen slab + `_MSK` livery/wear channels + Custom Primitive Data indices for per-instance tinting), and `M_MurimHair` (stylized sculpted/non-shimmering hair shading). Consume `MF_MurimWeatherSurface` (owned by `Technical Artist`) for rain wetness and snow dusting—never duplicate world weather graphs.
- **Robe & Garment Motion:** Prefer lightweight secondary skirt/sleeve bones or Anim Dynamics for crowds; reserve Chaos Cloth for hero/elder garments within Part 3 per-tier frame-time budgets and configure distance-based cloth suspension so distant crowds pay zero cloth simulation cost.
- **Skeletal Bounds & LOD Verification:** Programmatically assert after import:
  1. `SK_*` bounding box height matches contracted `height_m ± 10%` (catches `100×` import scale bugs immediately).
  2. Facing direction aligns with canonical `SKEL_*` forward convention (zero `90°` yaw hacks).
  3. Bone and triangle counts meet Part 3 ceilings. Hero `LOD0`–`LOD1` retain full face, finger, cloth and hair fidelity; distant crowd `LOD2+` progressively strips finger/face/secondary cloth bones.
  4. All `ABP_*` / `M_*` assets compile cleanly for packaged `Test` (`Development`) and `Shipping` targets.

## 4. Mandatory UE5 Look-Dev & Motion Checkpoints (`Tier 2: Production`)

Before merging any character import/material/animation ticket:
1. Render non-committed preview sheets under `Saved/Previews/` showing:
   - **Livery & Weather Swatches:** Villager, disciple, and elder `_MSK`/CPD variants across Clear/Rain/Snow lighting states.
   - **Animation Filmstrips:** Multi-frame keyframe strips (idle, walk/run, work loop, martial stance/strike) from the third-person eye-level camera at close (`2–6 m` over-the-shoulder), mid-street and far crowd/vista distances (`DEC-093`). Verify clean silhouette, foot grounding, and zero robe/limb clipping. Compare sheets side-by-side against `docs/references/vX.Y.Z/`.
2. Run deterministic staging + import verification:

   ```bash
   .venv/bin/python quality-gates/run_gates.py art-quality \
     --spec docs/specs/vX.Y.Z-technical-spec.md --require-imported
   ```

3. For `v0.2.0+`, verify packaged character and crowd budgets at both `Epic` 1440p60 (flagship performance and cold visual sign-off) and `Low` 1080p60 (automated floor regression) under Exclusive Hardware Verification (`DEC-094`). Never self-approve captures.
