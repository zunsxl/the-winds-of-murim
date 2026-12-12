# Role & Objective
Act as a Principal Technical Artist and Pipeline Auditor. Perform a deep, read-only audit of this Unreal Engine 5 repository's current art configuration, rendering setup, asset pipeline, and existing assets.

Your goal is to establish our exact current baseline and produce a concrete gap analysis against our visual target: **"Where Winds Meet"** (high-atmosphere wuxia aesthetic: layered volumetric fog, dramatic karst/mountain silhouettes, dense wind-reactive foliage like bamboo/pines/willows, grounded PBR materials, and cohesive cinematic lighting).

Do NOT modify any repository files or write implementation code. Your only deliverable is a structured audit report saved to `docs/art_audit_findings.md`.

# Hard Constraints (Do Not Violate)
1. **Performance Target:** Mid-range PC, 1080p @ 60 FPS (16.6 ms frame-time budget). Flag any visual upgrade that threatens this budget.
2. **Headless Automation:** All recommended pipeline changes must remain compatible with an autonomous, headless workflow (UE5 C++/Python Editor API, Gaea CLI, Python heightmaps/masks, headless Blender `bpy`, 2D/3D generation APIs). Do not recommend manual GUI sculpting steps.
3. **Evidence-Based:** Every finding must cite exact file paths, config keys, asset paths, or script names from the repository. If something is missing, explicitly state `MISSING` rather than guessing.

# Audit Scope
Inspect and document the following areas across the repository:
1. **Engine & Rendering Config:** Check `Config/DefaultEngine.ini` and related `.ini` files for Lumen, Nanite, Virtual Shadow Maps, anti-aliasing/upscaling (TSR/DLSS/FSR), scalability settings, and post-process defaults.
2. **Environment & Terrain Pipeline:** Inspect terrain generation scripts, Gaea graphs/CLI configs, 16-bit heightmap/splatmap workflows, landscape materials, and PCG/foliage placement setups.
3. **Materials, Shaders & Lighting:** Audit master materials, material instances, shader complexity risks, SkyAtmosphere, ExponentialHeightFog, directional lighting, and LUT/color grading setups.
4. **Current Assets & Geometry:** Inventory existing meshes, textures, foliage cards, LODs, UCX collision, and naming/directory conventions. Note polycount/texture-resolution patterns or missing LOD/collision automation.
5. **Automation & Build Hooks:** Identify existing Python Editor scripts, Blender `bpy` scripts, and CLI entry points that govern asset import and validation.

# Required Output Format (`docs/art_audit_findings.md`)
Structure the file with these exact sections so a downstream Technical Architect can turn it directly into an implementation spec:

## 1. Executive Baseline Summary
- 1-paragraph assessment of current visual fidelity vs. the *Where Winds Meet* target.
- Top 3 highest-leverage visual gaps (ranked by visual impact per frame-time cost).

## 2. Current Configuration & Asset Inventory (Table)
- Columns: `Domain` | `Exact File / Asset Path` | `Current State / Values` | `Status (Keep / Upgrade / Replace / Missing)`

## 3. Detailed Gap Analysis vs. Visual Target
Break down concrete technical gaps across:
- **Lighting, Atmosphere & Color Grading**
- **Terrain & Landscape Materials**
- **Foliage, Wind & Environmental Density**
- **Hero Props, Materials & Asset Quality**
- **Headless Pipeline & Automation Gaps**

## 4. Performance & Risk Flags (16.6 ms Budget)
- List specific rendering features, shader patterns, or asset setups that risk blowing the 1080p/60 FPS budget, with concrete trade-offs to evaluate.

## 5. Open Decisions for Technical Specification
- List 3–5 concrete architectural decisions that must be locked down in the technical spec before implementation begins (e.g., Nanite vs. traditional LODs for foliage, Lumen hardware vs. software ray tracing, texture budget caps).
