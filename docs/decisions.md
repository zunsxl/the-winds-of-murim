# Standing rules and decision index

[World design](README.md) · [City designs](atlas/cities/README.md) · [Target and current baselines](#target-and-current-baselines) · [Version approvals](#version-approvals)

Use these rules for new work. For the rationale behind a shipped build, follow its version link below. Record owner-approved changes here with a decision ID, date, scope and link to the affected guide.

## Repository review

Every coordinator, worker and reviewer completes this review before planning, delegating, researching, editing or judging work. Use the revision and sources assigned for the task. In a blind review, record the unaided reading first. Withhold identifying material, expected answers and prior verdicts until the applicable review procedure permits them.

1. **Establish the baseline.** Check the branch, revision, working changes and [version](../VERSION) to fix the starting checkout. Read the repository instructions that apply to the paths in scope, the [documentation index](README.md), [vision](vision.md), [roadmap](scope.md) and the current rules and decisions in this file. Distinguish shipped behavior, current baselines, target baselines, and future commitments.
2. **Read the shared guides.** Read [art direction](art-direction.md), [visual fidelity](visual-fidelity.md), [city life](city-life-contract.md) and the [design rationale and adoption map](proposals/phantom-blade-zero.md). Use the decisions and current guides to distinguish requirements from experiments. Follow relevant links to the approved plans and references.
3. **Trace the assignment.** Find the applicable [product and technical specs](specs/), local contracts, owners and open findings. Follow the affected behavior through its inputs, implementation, callers, tools, tests and existing evidence. Check the actual checkout against the documents. Identify dependencies and what must remain unchanged.
4. **Apply the findings.** In the existing plan, handoff or review, cite the governing section, its consequence for this task and how to verify it. Call out discrepancies or unavailable evidence before relying on them. Keep the assigned scope and permissions. Resolve conflicts against current approved decisions and surface unresolved ones before affected work proceeds.

Each delegate checks the sources independently. Within one continuous session reuse unchanged reading at the same revision. Refresh affected context after a change, handoff or revision switch. A summary alone cannot replace the source review.

## Target and current baselines

Use these terms consistently across guides, specs, reviews and agent briefs. This section clarifies standing usage and changes no existing approval, lock, waiver or pinned reference.

- **Target baseline.** What we want to achieve — the aspirational bar for visual quality, look, feel and behaviour. Examples include *Phantom Blade Zero* under [ART-RULE-001](#art-sourcing-rules) and [ART-RULE-005](#art-sourcing-rules), approved Murim visual directions under [DEC-164](#world-art-direction-and-shuangjin-redesign), [DEC-166](#yunchuan-atlas), [DEC-167](#visual-production-contract), [DEC-168](#the-vermillion-deep) and [DEC-169](#character-direction), the approved flight look-and-feel direction under [DEC-170](#flight-feel) ([flight feel](flight-feel.md)), the proposed gameplay studies ([movement](movement-baseline.md) and [camera](camera-baseline.md), trialled for `v0.3.0` under [DEC-173](#playable-hero), plus [flight](flight-baseline.md) and [NPCs](npc-baseline.md)), and the approved [cultivation baseline](cultivation-baseline.md) and [modular cultivation system guides](cultivation/README.md) under [DEC-178](#cultivation-baseline) and [DEC-179](#cultivation-systems-expansion). A target baseline guides direction and gap tracking; it never implies the current build already achieves it.
- **Current baseline.** The verified state of our own models, builds and systems today, used as a **non-regression floor** so future work does not fall below what we already have. Distinguish three states explicitly:
  - *Locked or pinned current baselines:* owner-pinned or formally accepted references, such as the [ART-RULE-005](#art-sourcing-rules) character floor (24 repaired Shuangjin residents and repaired Hua Yan at `98285c04b`, plus the 27 December 2026 [raised floor](character-model-standard.md#raised-floor) with its open caveats) or any world or district build promoted after independent [PROC-004](#standing-rules) acceptance.
  - *Working verified state (not yet packaged or owner-locked):* in-repo builds verified by automated tests or editor reviews while formal packaged acceptance stays open, such as `v0.3.0` on-foot Hua Yan and shoulder camera (`DEC-173` trials, editor-verified, unpacked) and the `L_ShuangjinCrossings` structural build (visual acceptance open).
  - *No current baseline yet:* unbuilt systems and regions, including `v0.4.0` crowds and routines, `v0.5.0` *qinggong*, `v0.6.0` combat, sword flight, and the 20 destinations outside Shuangjin. The [three cultivation paths](#cultivation-paths) and their Lotus Guard HUD are implemented, unpacked and have no locked current baseline. The rest of cultivation is unbuilt.
  - Where no current baseline is locked, keep the gap explicit. Never promote a target reference, concept study, unreviewed work-in-progress, [nightly verification](#nightly-verification) run (`DEC-174`), or archived build to fill it.
- **Git and process starting points (separate).** Technical spec `Implementation baseline` commit SHAs (`RA-1`/`RA-2`), pre-dispatch `git status` snapshots and dated research snapshots (such as the `v0.2.20` snapshot in [Where the light falls](proposals/phantom-blade-zero.md)) record a starting point in Git, not a quality bar.

## Standing rules

- **DEC-000 · Scope.** The [vision](vision.md), [roadmap](scope.md) and [art direction](art-direction.md) guide each release. The Product Manager maintains the vision, roadmap, player-facing requirements and art inventory. Amendments require explicit owner approval.
- **PROC-001 · Delivery.** Pair `vX.Y.Z.md` and `vX.Y.Z-technical-spec.md` in [specs](specs/). The Software Architect defines contracts, work ownership and tests. Milestones proceed from spec to implementation to main. Default to Tier 2 Production. Declare Tier 1 Greybox explicitly. Only the owner can waive requirements.
- **PROC-002 · Verification.** Use automated unit and integration tests and intermediate render checks where applicable. Automated packaged playtests (`PT-*` / `tests/playtest/`) are retired under [DEC-171](#automated-playtests-retired); owner playtesting is permitted, and no PR, release pipeline run, or acceptance gate requires scripted playtests.
- **PROC-003 · Ownership.** The Designer owns visual direction, reference studies and 2D art. The Technical Artist owns environments, materials, lighting and effects. The Character Artist owns characters, costumes, rigs, cloth and animation. The Implementer owns gameplay, camera, UI and test tooling. Keep production pipelines reproducible.
- **PROC-004 · Production review.** Before current-baseline promotion, the Designer and an independent read-only Art Reviewer compare candidate visual captures with the current guides, approved boards and both target reference views. Keep the Designer's verdict hidden from the reviewer. Record results on the implementation branch. On failure, route fixes to their owners, verify remediation and record both post-remediation passes before locking current baselines. Automated playtest captures are retired under [DEC-171](#automated-playtests-retired) and do not block the release pipeline.
- **PROC-005/006 · Engineering.** Keep player requirements separate from engine details. Review correctness, contract fidelity and maintainability. Keep deterministic simulation in `MurimCore` and Unreal gameplay in `MurimGame`. Partition large world data as needed (DEC-095).

## Performance requirements

**DEC-161.** Omit profiling, performance audits and hardware budgets from new release gates. Keep functional, art and city checks. Use Epic 2560 × 1440 for visual sign-off and Low 1920 × 1080 for completeness. Automated `PT-29` playtest verification is retired under [DEC-171](#automated-playtests-retired).

## Automated playtests retired

**DEC-171 · 26 December 2026.** The owner retired automated packaged playtests (`tests/playtest/`, `PT-*` scripts and routes, and scripted packaged capture sweeps) project-wide across the release pipeline, issues pipeline, deterministic quality gates (`DI-2`, `PS-9`, `RA-10`, and `test-impact` playtest routing), and `tools/verify-all.sh`.

- **No playtest execution or blocking.** The release pipeline, issues pipeline and remediation workers must not execute automated playtests or packaged capture sweeps, and must not block PRs on missing automated playtest or packaged capture evidence.
- **What stays active.** Deterministic static/data quality gates and impacted unit/integration tests (`MurimCore` and non-playtest Python suites) remain active. [DEC-172](#pull-request-validation) replaces the review and release steps that followed them.
- **Historical records.** Existing files under `tests/playtest/` remain archived as historical records.
- **Nightly exception.** The [nightly verification](#nightly-verification) plays the game on its own schedule. *(Added 27 December 2026.)*

## Pull request validation

**DEC-172 · 26 December 2026.** The owner replaced the release pipeline's review process. It applies to every pull request to `main`.

1. **Gates only.** Opening or updating a PR runs the [deterministic quality gates](../quality-gates/README.md#release-pipeline) and nothing else. They run in the background on GitHub and open no T3 thread.
2. **One remediation pass.** Once every gate has finished, all findings go together to at most three workers in one T3 thread. GPT-6.3-Astra on high effort takes 3D models and visual work. Claude Opus 5.6 on high effort takes everything else, such as systems, mechanics and controls. An escalation worker, also Claude Opus 5.6 on high effort, takes one of the three places when the PR conflicts with `main`. The thread runs on the least busy of the owner's linked devices. No findings means no thread.
3. **Second check.** Every gate runs again. Findings that remain go to [technical debt](tech-debt.md) and do not stop the merge. A medium or low finding stays parked there and does not count again on later PRs until its entry is ticked off.
4. **Conflict rescue.** The escalation worker resolves every conflict with `main`, up to three rounds in one thread. When a PR conflicts with `main` before its gates run, a lightweight `pull_request_target` trigger (which never checks out PR code) wakes the dispatcher immediately so the escalation worker resolves the merge conflict and pushes first; deterministic quality gates then run on the resolved PR without spending its findings remediation pass. This also applies when `main` moves during the pass or after the PR has used it, in which case the gates rerun and the PR merges as usual. *(Added 27 December 2026; conflict-first trigger added 28 December 2026.)*
5. **Merge.** An agent merges the PR, including one that was rescued. It can hold a PR only when the escalation worker cannot resolve a conflict or a gate cannot run.
6. **No usage left.** Claude Opus 5.6 on high effort runs the thread. It and every worker have a fallback on another provider, used when the first runs out of usage. An exhausted coordinator does not count as a failed attempt. When its fallback is out too, the PR waits and is not held. *(Added 27 December 2026.)*

This retires the three-model review council, the documentation pass and further repair rounds for findings. The escalation worker returned on 27 December 2026 for conflicts only. Merging no longer starts a Windows build or GitHub Release. Those run when the owner asks. [PROC-004](#standing-rules) and the art, character and city review rules still govern the work itself before it reaches a PR.

## Nightly verification

**DEC-174 · 27 December 2026.** The owner added a verification pipeline that audits `main` every night at 12:00 AM Eastern. It is separate from [pull request validation](#pull-request-validation), which stays as it is.

1. **Scope.** Everything that reached `main` in the last 24 hours. A missed night, or one whose audit was incomplete, is covered by the next run.
2. **Three stages at the same time.** The deterministic quality gates and impacted tests, a council code review, and an art defect audit that plays the live game. The council is GPT-6.3-Astra, Gemini 4 Neon and Claude Opus 5.6, each on high effort. A finding of the council counts when two seats support it. A seat whose provider has no usage left is skipped, and the others decide without it.
3. **Fixes.** All findings go together to at most three workers, Claude Opus 5.6 on high effort with GPT-6.3-Astra on high effort as the fallback, for code and art alike. What stays open goes to [technical debt](tech-debt.md). Matters of taste and everything a standing decision locks, such as [Hua Yan's costume](#playable-hero), go there too and wait for the owner.
4. **Merge.** The fixes merge by themselves through a PR labelled `[VERIFICATION]`. A remediation worker resolves any conflict with `main`. The PR stays open as a draft only when a conflict cannot be resolved, when the fixes break a gate or the game that worked before, or when that cannot be checked.

For this pipeline only, the entry sets aside two retirements: automated playtests under [DEC-171](#automated-playtests-retired) and the model council under [DEC-172](#pull-request-validation). Neither becomes a condition for any other PR, release or acceptance. A picture taken at night accepts no art and promotes no current baseline under [PROC-004](#standing-rules).

## Art sourcing rules

1. **ART-RULE-001.** *Phantom Blade Zero* is the **target baseline** for grounded composition, light, air, material response and silhouette through the [two reference views](art-direction.md#2-visual-thesis), and the released game is the [target baseline](character-model-standard.md#target) for the faces, hair, layered dress and hands of playable, principal and featured characters. *(Characters added 26 December 2026.)*
2. **ART-RULE-002.** Judge the world from the 2–6 m shoulder camera, inside rooms and across vistas. Apply the [staged checks](visual-fidelity.md#required-visual-checks).
3. **ART-RULE-003.** Ship only original work or assets licensed for commercial use and repository redistribution. Record rights in the [art ledger](../ArtSource/ART_README.md). Never copy, trace or extract another game's assets. Exclude references and mockups from builds.
4. **ART-RULE-004.** Use the [Garden of Immortals](art-direction.md#garden-of-immortals) design for the Radiant Celestial Courts.
5. **ART-RULE-005 · Character models · 25 December 2026, reference replaced 26 December 2026.** Every new or revised production character must meet or exceed the [character model minimum](character-model-standard.md), which sets the **current baseline** (non-regression floor): the 24 repaired Shuangjin residents at revision `98285c04b` set the pinned cast floor, playable and featured characters must also match the repaired Hua Yan study, and on 27 December 2026 the owner had the finished models of the second pass examined and added the [raised floor](character-model-standard.md#raised-floor) on top (the second pass does not replace the pinned cast). Above this floor, on 26 December 2026 the owner approved three additions: *Phantom Blade Zero* as the **target baseline** ([target](character-model-standard.md#target)), judgement [in Unreal under the game's lighting](character-model-standard.md#matched-views), and a face rig with an acting clip for anyone who speaks or is seen in close-up. On 29 December 2026 the owner removed the three-reviewer requirement on target readings in favor of a single independent reading. The [character baseline](character-baseline.md) holds the evidence and gap record between current and target baselines. A failed comparison or missing required evidence stops the affected stage. Only the owner can waive a requirement or replace these references. This decision sets the quality standard and leaves inventory, rights and packaged approval with their existing reviews.

## World design

**DEC-084–095.** Build [Yunchuan](vision.md) as one connected world for a single martial artist. Keep standing buildings enterable and furnished, with [shared clearances](art-direction.md#6-architecture-interiors-and-materials). Use the [roadmap](scope.md) for staging. The current inspection camera (DEC-097) is provisional.

### Yunchuan atlas

**DEC-166 · 25 December 2026.** The owner selected the softened **Garden of Immortals** for the [Radiant Celestial Courts](art-direction.md#garden-of-immortals) above Rime Peak. The [atlas](references/Yunchuan-Map.png) counts the Courts once, alongside [20 continental locations](vision.md#the-world-of-yunchuan). It retires the Home Valley marker and inset while preserving the terrain benchmark for earlier builds. At Shuangjin both bridges serve the market island. Open water separates the port from Lantern Ward. The [measured plan](atlas/cities/shuangjin/plan/index.html) governs local geometry.

### The Vermillion Deep

**DEC-168 · 25 December 2026.** The Vermillion Deep lies far south of the human continent of Yunchuan. It is a fully submerged civilization of **non-humanoid sea demons**. The owner chose [the Hollow Sun](atlas/south/README.md) as its visual direction. The owner has yet to decide which creatures inhabit the Deep or where any of them live. The figures in concept paintings and the proposed map establish no species, territory, role or distribution. Apply the [character guidance](art-direction.md#sea-demons-of-the-vermillion-deep) to future studies.

## World art direction and Shuangjin redesign

- **DEC-164 · 24 December 2026.** The [world guide](art-direction.md) and [lighting standard](visual-fidelity.md) govern future grounded work. Preserve Yunchuan's original martial culture, seamless travel, inhabited interiors and cultivation arc.
- **DEC-165 · 24 December 2026.** A full [Shuangjin redesign](atlas/cities/shuangjin/README.md) is permitted. Retain six district functions and seven landmarks. The existing grid, lot counts and area boundaries do not bind the design. Preserve the current map, tests and open findings. The study grants no implementation, asset, deletion or visual approval.

**Shuangjin build record · 25 December 2026.** `v0.2.21-claude` rebuilds Shuangjin from nothing on the [DEC-165 plan](atlas/cities/shuangjin/architecture.md). Its 213 footprints include 205 buildings and 8 open-air sheds. The seven landmarks occupy eight of them. The new city has its own map and data set and is the only Shuangjin on the cook list. The v0.2.20 map, assets, tests and open findings stay in the project. The [spec](specs/v0.2.21.md#where-the-build-departs-from-the-drawing) lists build rulings that depart from the drawing, including the moon opening in the slip screen. **Final visual acceptance is open.** [Art review 1](reviews/v0.2.21-claude/art-review-1.md) failed Stages A and B and deferred Stage C. This entry records no owner approval and closes no finding.

## Character direction

**DEC-169 · 26 December 2026.** The owner confirmed **option 2 · Dark wuxia** as the direction for all of Yunchuan's human characters, both NPCs and playable. Use the [character guide](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md) and its [Shuangjin lineup](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/references/characters/shuangjin-dark.png) for acting, casting, palette, wear and costume. The [character model minimum](character-model-standard.md) governs finish and technical proof. Keep the painted depth of the approved faces as that standard describes. DEC-164 lighting, the cultivation arc, the Garden of Immortals and [DEC-168](#the-vermillion-deep) still apply.

The guide sits on an unmerged branch and calls this decision DEC-167. That number belongs to the visual production contract below. Cite DEC-169. This entry selects a direction only. It approves no individual design, starting hero, inventory or finished model, and it does not merge the guide.

**DEC-176 · 28 December 2026.** The owner chose to fill Shuangjin with the **24 existing residents, reused with varied colours and other small changes**, instead of making new faces. For ordinary residents and visitors this sets aside one line of the [casting check](character-model-standard.md#matched-views), which rejects a repeated face in a different dye. Every other line of the [character model minimum](character-model-standard.md) still applies to the models and their variants, and the casting check stays whole for playable, principal and featured characters. How the copies differ and how far apart they stay is part of the [NPC baseline](npc-baseline.md#the-people), which remains a proposal.

**DEC-180 · 29 December 2026.** The owner approved the **24 second-pass residents of Shuangjin** as they stand in the game at `44bfa58c8` ("Mark them as fully approved by me"). This is the owner's own acceptance and not a pass by the readers. In the last complete [city reading](reviews/v0.4.0-residents/nine/README.md) 20 of 24 passed both, and the [tenth](reviews/v0.4.0-residents/ten/README.md) was not finished. The approval closes AC-009 of [v0.4.0](specs/v0.4.0.md#acceptance-criteria) for this build. It accepts the listed [exceptions in the models](reviews/v0.4.0-residents/README.md#exceptions-in-the-models), the [repairs in the game](reviews/v0.4.0-residents/handoff.md#repairs-that-go-beyond-finish) and the [points left open](reviews/v0.4.0-residents/handoff.md#points-left-open) for these 24.

The entry names no new current baseline and changes no pinned reference. It releases nothing and does not mark PR #131 ready. Later changes to a resident, and the other [open questions](specs/v0.4.0.md#open-questions) of v0.4.0, stay under the usual rules.

**Change to the models · 30 December 2026.** For the [everyday movements](specs/v0.4.0-technical-spec.md#9-everyday-movements) the owner allowed the 24 approved models to change ("Change the models and fix the high findings"). Each rig gained [joints that only shift hanging cloth](../tools/dcc/resident_moves/CLOTH.md). The shape, stance, `Idle` and `Walk` approved in DEC-180 are kept. The owner has not yet judged the look of the other movements.

## Visual production contract

**DEC-167 · 25 December 2026.** The owner adopted the visual outcomes and review requirements identified in the [proposal](proposals/phantom-blade-zero.md#what-is-binding) for future work across Yunchuan. The [art guide](art-direction.md#production-requirements) governs identity, composition and movement. The [fidelity standard](visual-fidelity.md#required-visual-checks) governs light, shadow, surfaces, atmosphere and proof in motion. The [city contract](city-life-contract.md#ordinary-routes-and-working-edges) also governs inhabited districts, including their least flattering approaches. Preserve the original Courts under DEC-166 and the sourcing rules above.

For each affected location or shared system, identify the views, stage, owner, controls and protected routes in the paired specs. Apply the checks at both DEC-161 presets. A regression in a protected view or a failed required check stops the affected stage. Missing required evidence blocks it. Record future dependencies separately. Apply PROC-004 and any required district review before integration or current-baseline promotion. Only explicit owner approval can change or waive these requirements.

This decision approves no implementation, new asset, replacement map or baseline. DEC-165 still protects the existing city, tests and findings. Proposed layouts, example shots, engine settings, numerical image targets and schedules remain trials. Existing construction limits, required capture conditions and verification procedures remain in force.

## Flight feel

**DEC-170 · 26 December 2026.** The owner approved the recommended [look and feel of flying](flight-feel.md). It covers every flying move a version spec adopts.

- **Style.** The weightless leap: quick in the hand, slow in the air, firm on the ground.
- **Hang.** Start from about 0.6 s near the top of each leap and step.
- **Steering.** The hero flies where the player looks. The mouse steers up and down as well as left and right.
- **Lens.** It does not widen with speed.

The hang length and the guide's other numbers remain target-baseline trials under [DEC-167](#visual-production-contract) until a paired spec adopts them. This entry approves no implementation, animation, audio or roadmap change. It leaves the [flight baseline](flight-baseline.md#decisions-for-the-owner) target decisions open, including which flying moves ship and when.

## Playable hero

**DEC-173 · 26 December 2026.** The owner directed work to start on a playable character and camera controls, with **Hua Yan** as the primary playable character, following the [movement](movement-baseline.md) and [camera](camera-baseline.md) target baselines. The [v0.3.0 spec](specs/v0.3.0.md) adopts the on-foot and shoulder camera numbers as trials for its own checks under [DEC-167](#visual-production-contract).

**Her costume is not to be changed.** The outfit, jewellery, hair ornaments, sandals and their textures stay as in the [approved study](../ArtSource/Characters/Shuangjin/README.md#hua-yan). [DEC-169](#character-direction) does not alter them. The owner allowed one adjustment the same day: the sandals' skin weights may change in the game rig so that they move with her feet, with no visible change to the costume.

**Owner clarification, 28 December 2026.** The playable rig may redistribute weights locally at the hip and upper thigh to remove stretching during turns. Use the existing joints and preserve the surface at rest, costume, textures and skeleton. The owner also allowed a trial at 3.3 steps per second on level ground if the jog improves and passes the contact and turn checks. The stair cadence stays at 3.0.

This entry approves no finished model, animation or visual result. It leaves the remaining [movement](movement-baseline.md#decisions-for-the-owner) and [camera](camera-baseline.md#decisions-for-the-owner) target-baseline decisions open.

## Cultivation baseline

**DEC-178 · 29 December 2026.** The owner approved the [cultivation and Dao baseline](cultivation-baseline.md) as the target baseline for P2-2. It covers the whole guide: the three paths and their realm names, the Dao system, each path's arts, breakthroughs and tribulations, Domains and immortality.

- **Numbers stay on trial.** Costs, curves, rates, percentages and realm gates for flight are starting points until a paired spec adopts them.
- **Order is unchanged.** P2-2 keeps its place in the [roadmap](scope.md). A spec may adopt one part at a time and leave the rest for later.
- **Neighbouring guides stay as they are.** The [NPC](npc-baseline.md) and [flight](flight-baseline.md) baselines are still proposals. NPC cultivation still needs its extension in the P2-2 specs. The flight charge still needs its test against the flight study.

This entry approves no spec, implementation, asset or release. The [implementation goals](proposals/cultivation-implementation.md) are a working breakdown of the guide and add no rules to it.

## Cultivation systems expansion

**DEC-179 · 29 December 2026.** Extending [DEC-178](#cultivation-baseline), the owner approved fleshing out Murim's individual cultivation systems as six modular target guides under [`docs/cultivation/`](cultivation/README.md) alongside [the cultivation charter](cultivation-baseline.md) for P2-2. All numeric curves, thresholds and tuning values stay on trial until paired P2-2 specs adopt them under [PROC-001](#standing-rules).

- **Methods and training ([methods-and-training.md](cultivation/methods-and-training.md)).** Four method grades (`Common → Sect → Grand → Supreme`), three styles (`Orthodox`, `Self-Reliant`, `Unorthodox`), evolution-first upward growth (`CUL-20` refocused on evolving methods), lossless switching with transition seclusion and a re-attunement period, an ordinary Untrained starting state for Hua Yan, and **quiet, player-selected seclusion for stage cultivation (no purposeful stage drills)** on the ordinary world clock.
- **Dao and Domains ([dao-and-domains.md](cultivation/dao-and-domains.md)).** A starter catalog of ~15 canonical Daos (5 Elements, 4 Martial, 3 Abstract, 3 Craft) with both orthodox and unorthodox readings; tactile battlefield Dao Domains with Unity polarity flips; and both peaceful Dao Synthesis (founding a rare new Dao) and volatile mid-combat Skill Fusion (high-cost, interruptible finisher with backlash on mistiming).
- **Combat arts and synergy ([combat-arts-and-synergy.md](cultivation/combat-arts-and-synergy.md)).** Distinct Body transformation families (at most one active combat form plus one orthogonal utility layer, no damage/defense stacking) paired with soft-capped street sprint speed and explosive athletic gains; visible Essence realm milestones; 3-stage capped Soul Erosion (`Rattled → Fractured Focus → Vulnerable Mind`) plus dark Soul arts (`Coercive Soul-Searching`, non-lethal on settled residents; `Echo Vessels` strictly from ruin echoes or [DEC-168](#the-vermillion-deep) sea-demons, never settled residents) carrying Yamen/sect law and Dao Heart/karma fallout; 5–9 form martial lineages with 3-phase mastery; and organic cross-path synergy alongside explicit dual-cost Hybrid Techniques.
- **Breakthroughs and immortality ([breakthroughs-and-immortality.md](cultivation/breakthroughs-and-immortality.md)).** Repairable `Flawed` / `Solid` / `Flawless` foundation grades shaped by Peak over-tempering; Dao Heart stability summoning Heart Demon waves at Realms 4, 7 and 9; escalating 3-, 6- and 9-wave live Heavenly Tribulations with opt-in Tribulation Tempering and intruder escalation (settled residents strictly incapacitated, never killed; civic law heat inside settlements); `Minor Strain` vs. `Severe Injury` (with combat impact on the injured path) and three cure routes; and Realms 6–9 tactical projections barred from parallel cultivation.
- **Alchemy and resources ([alchemy-and-resources.md](cultivation/alchemy-and-resources.md)).** Three path-distinct material families with renewable substitutes; optional personal alchemy (`Flawed` / `Standard` / `Pure` / `Peerless` purity governed strictly by recipe mastery, practice and ingredient quality—no cauldron or flame equipment tracking), Body medicinal baths and Tiers 7–9 live Pill Tribulations; dual stagnation plus diminishing returns; regional Yunchuan Ambient Qi Quality tiers (no second currency); and a hard cap on Soul Essence restoratives (at most halving seclusion time).
- **World, flight, visual spectacle and schedule ([world-presentation-and-npcs.md](cultivation/world-presentation-and-npcs.md)).** Distinct cultivation traditions for the four Sect Seats (`Snowmelt Abbey`, `Redleaf Hall`, `Cloudstep Hall`, `Sunken Court`) with unaffiliated Realm 9 parity; active Soul-driven rank sensing vs. Concealment; **autonomous P2-2 NPC cultivation confirmed** for a small named circle of Shuangjin residents on identical rules; **Realm 4 Wind Riding and Realm 7 Sword Flight on any path locked to a blade-stored flight charge** (replacing raw *qi* in [flight baseline](flight-baseline.md)); **earlier visible *xuanhuan* spectacle from Realms 3–4+** (qi armor/shrouds, glowing resonance halos/rings, elemental shrouds, hardened mantles and visible Domain perimeters, updating [art-direction.md §9](art-direction.md#9-three-stage-cultivation-language) while preserving [DEC-167](#visual-production-contract) reduced-effects and dark-doorway readability); [DEC-168](#the-vermillion-deep)-gated Vermillion Deep hooks; and **pausing all new cultivation implementation code after draft PR #129 until Phase 1 (`v0.4.0`–`v0.7.0`) ships**.
- **Explicitly deferred / out of scope.** Purposeful stage-training drills (stage cultivation runs strictly through player-selected seclusion), constitutions, bloodlines, master-memory inheritances, time-dilation seclusion rooms, Mortal Walks / self-sealing, exact `CUL-08`/`CUL-09` meditation-board and breadth-drill UX (left to paired P2-2 specs), cauldron/flame equipment tracking, Deviant Foundations / Severing, meridian/acupoint anatomy charts, and separate side-systems (Forging/Artifacts, Formations/Talismans, Overdrive gates, Acupuncture, Puppets).

This entry approves no spec, implementation, asset or release, and leaves the Phase 1 [roadmap order](#roadmap-order) unchanged.

## Roadmap order

**DEC-175 · 28 December 2026.** The owner moved **crowds and daily routines to v0.4.0**, and ***qinggong*, mounts and boats to v0.5.0**. The two follow strictly one after the other: work on v0.5.0 starts once v0.4.0 has shipped. The [roadmap](scope.md) and the movement, camera and flight baselines use the new numbers. Older specs, reviews and decision records keep the numbers they were written with.

This entry changes the order only. The [NPC baseline](npc-baseline.md) stays a proposal, and no spec, asset or flying move is approved here.

## Cultivation paths

**DEC-177 · 28 December 2026.** The owner directed: "Implement the three independent cultivation paths systems only, each with nine realms and four stages per realm. Reference the cultivation document." The [P2-2 spec](specs/p2-2-cultivation-paths.md) adopts these parts of the [cultivation guide](cultivation-baseline.md):

- **Three independent paths.** Body, Essence and Soul each have their own rank, training, reserve, injury and trials. Any one of them is enough for immortality.
- **Nine realms, four stages.** Early, Mid, Late and Peak in each realm, with the [realm names the owner selected](cultivation-baseline.md#what-each-breakthrough-changes).
- **Three gates.** Entering realms 4, 7 and 9 needs Understanding, Embodiment and Domain. The game compares these with the deepest demonstration recorded on that path. How a Dao is found and shown is not part of this.

Every number is a trial, whether the guide gives it or the spec fills a gap, and can change after play. The spec lists the gaps under its [open questions](specs/p2-2-cultivation-paths.md#open-questions).

**Materials, 29 December 2026.** The owner left materials for later. For now a step costs training sessions only, and a failed trial costs no progress. The guide's material costs stay a proposal.

**Vision and trials, 29 December 2026.** The owner approved updating [the vision](vision.md#2-travel-and-cultivation) to the three nine-realm paths with their chosen names, kept the trial numbers as they are for now, and left Hua Yan's movement speed unhooked from Body speed for now.

**Reserves, HUD and scope, 29 December 2026.** PR #129 also includes `CUL-02` held arts and favorable surroundings plus the [Lotus Guard HUD](references/hud/README.md) (`ART-045`) and hero session HP. Cultivation methods stay deferred to P2-2 under [DEC-179](#cultivation-systems-expansion).

This entry approves no other part of P2-2 and no version number or release. The [roadmap order](#roadmap-order) stays as it is, although this part is built ahead of its slot. [DEC-178](#cultivation-baseline) and [DEC-179](#cultivation-systems-expansion) have since approved the whole guide as the target for P2-2. The paths follow both except for two trial numbers listed in their [open questions](specs/p2-2-cultivation-paths.md#open-questions).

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
