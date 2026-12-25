# Standing rules and decision index

[World design](README.md) · [City designs](cities/README.md) · [Version approvals](#version-approvals)

Use these rules for new work. For the rationale behind a shipped build, follow its version link below. Record owner-approved changes here with a decision ID, date, scope and link to the affected guide.

## Standing rules

- **DEC-000 · Scope.** The [vision](vision.md), [roadmap](scope.md) and [art direction](art-direction.md) guide each release. The Product Manager maintains the vision, roadmap, player-facing requirements and art inventory. Amendments require explicit owner approval.
- **PROC-001 · Delivery.** Pair `vX.Y.Z.md` and `vX.Y.Z-technical-spec.md` in [specs](specs/). The Software Architect defines contracts, work ownership and tests. Milestones proceed from spec to implementation to main. Default to Tier 2 Production. Declare Tier 1 Greybox explicitly. Only the owner can waive requirements.
- **PROC-002 · Verification.** Use automated tests, intermediate render checks and scripted packaged Win64 playtests. Use Test builds, or Development where the Launcher omits Test. No acceptance check depends on an owner playtest.
- **PROC-003 · Ownership.** The Designer owns visual direction, reference studies and 2D art. The Technical Artist owns environments, materials, lighting and effects. The Character Artist owns characters, costumes, rigs, cloth and animation. The Implementer owns gameplay, camera, UI and test tooling. Keep production pipelines reproducible.
- **PROC-004 · Production review.** Before integration and baseline promotion, the Designer and an independent read-only Art Reviewer compare every candidate playtest capture with the current guides, approved boards and both reference views. Keep the Designer's verdict hidden from the reviewer. Record results on the implementation branch. Run one automated visual review pass. On failure, route fixes to their owners, verify remediation and record both post-remediation passes before locking baselines. Missing evidence blocks acceptance.
- **PROC-005/006 · Engineering.** Keep player requirements separate from engine details. Review correctness, contract fidelity and maintainability. Keep deterministic simulation in `MurimCore` and Unreal gameplay in `MurimGame`. Partition large world data as needed (DEC-095).

## Performance requirements

**DEC-161.** Omit profiling, performance audits and hardware budgets from new release gates. Keep functional, art and city checks. Use Epic 2560 × 1440 for visual sign-off and Low 1920 × 1080 for completeness. Verify switching among Low, Medium, High, Epic and Cinematic with PT-29.

## Art sourcing rules

1. **ART-RULE-001.** Use the [two reference views](art-direction.md#2-visual-thesis) from *Phantom Blade Zero* for grounded composition, light, air, material response and silhouette.
2. **ART-RULE-002.** Judge the world from the 2–6 m shoulder camera, inside rooms and across vistas. Apply the [staged checks](visual-fidelity.md#required-visual-checks).
3. **ART-RULE-003.** Ship only original work or assets licensed for commercial use and repository redistribution. Record rights in the [art ledger](../ArtSource/ART_README.md). Never copy, trace or extract another game's assets. Exclude references and mockups from builds.
4. **ART-RULE-004.** Use the [Garden of Immortals](art-direction.md#garden-of-immortals) design for the Radiant Celestial Courts.

## World design

**DEC-084–095.** Build [Yunchuan](vision.md) as one connected world for a single martial artist. Keep standing buildings enterable and furnished, with [shared clearances](art-direction.md#6-architecture-interiors-and-materials). Use the [roadmap](scope.md) for staging. The current inspection camera (DEC-097) is provisional.

### Character art direction

**DEC-167 · 25 December 2026.** The owner selected **option 2 · Dark wuxia** for Yunchuan's NPCs and playable characters. Use the [character guide](character-art.md) and [selected Shuangjin lineup](references/characters/shuangjin-dark.png) for naturalistic faces, strong silhouettes, layered tailoring and restrained martial tension. Apply the direction across the cast. The [other two treatments](references/characters/directions.html) remain comparison material. DEC-164 lighting, the cultivation arc and the Garden of Immortals still apply. This selects a direction only. Individual designs, the starting hero, inventory and production acceptance remain separate decisions.

### Yunchuan atlas

**DEC-166 · 25 December 2026.** The owner selected the softened **Garden of Immortals** for the [Radiant Celestial Courts](art-direction.md#garden-of-immortals) above Rime Peak. The [atlas](references/Yunchuan-Map.png) counts the Courts once, alongside [20 continental locations](vision.md#the-world-of-yunchuan). It retires the Home Valley marker and inset while preserving the terrain benchmark for earlier builds. At Shuangjin both bridges serve the market island. Open water separates the port from Lantern Ward. The [measured plan](cities/shuangjin/plan/index.html) governs local geometry.

## World art direction and Shuangjin redesign

- **DEC-164 · 24 December 2026.** The [world guide](art-direction.md) and [lighting standard](visual-fidelity.md) govern future grounded work. Preserve Yunchuan's original martial culture, seamless travel, inhabited interiors and cultivation arc.
- **DEC-165 · 24 December 2026.** A full [Shuangjin redesign](cities/shuangjin/README.md) is permitted. Retain six district functions and seven landmarks. The existing grid, lot counts and area boundaries do not bind the design. Preserve the current map, tests and open findings. The study grants no implementation, asset, deletion or visual approval.

## City & Region Expansion Governance (Standing)

Follow the [city life contract](city-life-contract.md) for surveys, occupation and evidence.

- **DEC-115 · Coverage.** Inspect ordinary and previously unseen routes as well as landmarks. Compare the port with v0.2.0 and record water beside Home Valley with stationary and moving cameras. Independent district approval is required before a settlement sets a craft benchmark. Adapt craft to each place. Preserve scope and quality unless the owner approves a change.
- **DEC-133 · Expansion.** Survey the complete district, protect verified routes and present the proposal for approval. Pair the product spec with a craft dossier covering coordinates, defects, prior records, activities and zone ownership. Carry both into technical planning and follow the [construction checks](city-life-contract.md#construction-and-integration-dec-133). Reuse applicable reference boards. Seek new visual options for new regions, hero landmarks or material and architecture families.
- **DEC-159 · Design.** Settle creative choices in the city spec PR, including the complete list of new models. Pair the schema 3 plan with `vX.Y.Z-design.json`. Return missing or unbuildable choices to the PR.
- **DEC-162 · Exception.** Only explicit `$develop-city-persistence` runs waive DEC-159. They may make routine creative choices, create original models and update inventories in offline passes, followed by one versioned `[PERSISTENCE]` PR for owner review and engine integration.

## Version approvals

The [full decision record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md) preserves the original wording and release context. These links point to the last revision before consolidation.

| Record | Original decisions |
|---|---|
| <a id="vision-decisions"></a>Vision | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#vision-decisions) |
| <a id="roadmap-decisions"></a>Roadmap | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#roadmap-decisions) |
| <a id="art-direction-decisions"></a>Art direction | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#art-direction-decisions) |
| <a id="open-world-pivot-decisions-v020"></a>Open world · DEC-084–095 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#open-world-pivot-decisions-v020) |
| <a id="v010-decisions"></a>v0.1.0 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v010-decisions) |
| <a id="v011-decisions"></a>v0.1.1 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v011-decisions) |
| <a id="v012-decisions"></a>v0.1.2 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v012-decisions) |
| <a id="v013-decisions"></a>v0.1.3 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v013-decisions) |
| <a id="v014-decisions"></a>v0.1.4 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v014-decisions) |
| <a id="v015-decisions"></a>v0.1.5 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v015-decisions) |
| <a id="v016-decisions"></a>v0.1.6 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v016-decisions) |
| <a id="v020-decisions"></a>v0.2.0 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v020-decisions) |
| <a id="v021-decisions"></a>v0.2.1 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v021-decisions) |
| <a id="v022-decisions"></a>v0.2.2 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v022-decisions) |
| <a id="v024-decisions"></a>v0.2.4 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v024-decisions) |
| <a id="v0212-decisions"></a>v0.2.12 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v0212-decisions) |
| <a id="v0213-decisions"></a>v0.2.13 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v0213-decisions) |
| <a id="v0214-decisions"></a>v0.2.14 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v0214-decisions) |
| <a id="v0216-decisions"></a>v0.2.16 | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v0216-decisions) |
| <a id="v0216-release"></a>v0.2.16 release | [Read record](https://github.com/zunsxl/the-winds-of-murim/blob/fc5c264efa6acca38264bc897ee19d0149de47a3/docs/decisions.md#v0216-release) |
