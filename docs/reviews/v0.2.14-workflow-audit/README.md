# Why Shuangjin still feels unfinished after v0.2.14

**Release audit · 20 December 2026 · [Explore the streets](streets.html) · [Reproduce the measurements](measure.py)**

The team delivered a larger city and some convincing individual places. It had no reliable way to reject a street where those places read as isolated objects on a broad expanse of paving. A warning about exactly that problem survived in an artist’s prose, disappeared from the list of blockers, and never became a required return visit in the records I found.

**Recommendation.** Retain v0.2.14 as a layout and content milestone. Reopen visual acceptance. Prove that the workflow can reject and then improve Guild West in the packaged game before applying it to another district. Keep the mechanical tests that worked.

## 1. Follow one street through the pipeline

| Handoff | What happened at Guild West, D3 | What the next person could miss |
|---|---|---|
| Planning | The [dossier](../../specs/v0.2.14-shuangjin-all-dossier.md) assigns ARCH-011 five lots, three stalls, three scenes, an arch and two mesh rebuilds. It names tea samples, shipping brokers, seal desks and courier satchels. | Closing four map points and furnishing the shops can leave the publicly visible sides of the avenue bare. The brief gives no test for the walk between destinations. |
| Layout | The new Guild West Cross is about 83 m long. The tagged survey finds a 31.9 m interval without projected building coverage near XY **−1350, −19205 cm**. | The street is outside the legacy corridor list used by the blocking layout validator. |
| Execution | The [artist’s completion log](../../../Saved/Logs/orchestrator/v0.2.14/ARCH-011-20261220-064625.log) reports 44 interiors, three stalls, four scenes, two rebuilt structures and eight passing tests. At line 198 it says **“The wider street remains visually sparse pending shared asset integration.”** Line 251 returns an empty blocker list. | The team recorded a visual concern as an expectation that integration might help. There is no structured obligation here for anyone to return, take the same view and either fix or explicitly accept it. |
| Integration | In the [D3 A street capture](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass2/PT-30-d3-subzone-a-day.png), the foreground desk and crates read clearly. Look just past them. Both sides open into expanses of paving, with little overlap between façades and a distant bare bank. | A composed object near the camera can pass while the middle distance fails. This capture illustrates the sub-zone, not the exact midpoint of the measured gap. |
| Acceptance | The [final art review](../../../Saved/Logs/orchestrator/v0.2.14/ART-REVIEW-v0.2.14-20261220-184052.log) reports that all eight reference comparisons and 185 candidate screenshots passed visual inspection. It blocks a different problem, an obstructed D2 probe. | Reviewing every submitted picture cannot establish the quality of unsubmitted views. I found no explicit disposition of the Guild West warning. |

The artist had permission to edit one sub-zone module, two meshes and a test. The [actual dispatch](../../../Saved/Logs/orchestrator/v0.2.14/prompts/ARCH-011-20261220-064625-c6f0.prompt.txt) reserved layout edits for others and deferred engine work. That division makes concurrent editing safer. It also placed decisions about street width, building setback and blank sides upstream of the person discovering their effect. Integration needed a way to reopen those decisions.

## 2. What the game images show

I inspected retained packaged Development captures, offline comparisons and the locked boards. These pairs compare the **design principle** in each reference with an ordinary view. They are not matched-camera renders or a claim about every frame.

| Evidence | Visual reading | Repair to test |
|---|---|---|
| [D3 arcade](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass1/PROBE-04-conn-marketarcade11-d3.png) and [4B market](../../references/v0.2.2/ART-027-B.png) | The foreground stall has baskets, cloth, timber joints and stacked goods. Broad empty paving separates it from the next activity. In 4B, shade and goods continue along both edges and diminish into depth. | Connect receiving, weighing and dispatch through the public edges. Give each a distinct threshold, a shared working surface and a reason to be adjacent. Keep cart clearance. |
| [D4 dusk](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass2/PT-30-d4-subzone-b-dusk.png) and [7A lantern street](../../references/v0.2.2/ART-008-A.png) | The lit steps and overhead frame are legible. The wide left plane and repeated detached fronts leave the stairs visually isolated. In 7A, diners’ furniture, kitchens, upper galleries and lamps frame the walk at multiple heights. | Compose a stepped dining edge, awning returns, stools and work surfaces along one side. Review the unlit daytime version and the reverse walk too. |
| [D6 rain](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass2/PROBE-p2-d6-eastridge-rain.png), [D6 coast](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass1/PROBE-10-d6-seacliff-retain12.png) and [3A round openings](../../references/v0.2.2/ART-033-A.png) | Rain and reflections work. A large blind gable, exposed wall ends and a small isolated object dominate the bend. A round gate alone does little to form a courtyard. The reference uses steps, planted margins, layered walls and an actual destination beyond the opening. | At the village, turn fronts toward the walk and complete enclosed courts. On the coast, preserve intervals of sky and sea with a legible edge, a safe arrival and a framed view. |
| [D5 scholar well](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass2/PT-30-d5-well-relocated-day.png) and [D2 silk shop](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass1/captures/PROBE-13-d2-silkshop-5b-interior.png) | The well, winding drum, bowl, writing table and plant relate to the wall and change in level. The shop’s lamp, kettle and rolls describe a trade. These are useful internal references for grouping and scale. | Preserve these pockets. Require the approach, exit and adjacent ordinary building to sustain a related level of care. |

The core problem appears at three scales. At a distance, separated buildings leave long sightlines to bare ground. At walking distance, walls and thresholds often fail to define the edges of a street. At arm’s length, individual clusters can be quite good, but their function often ends at the edge of the cluster. Adding small objects uniformly would leave the first two problems in place. The [product spec](../../specs/v0.2.14.md) deliberately excludes NPCs. The environment was supposed to communicate recent use on its own.

## 3. What actually changed

The release tag `977f61e40` and reviewed integration commit `1865d13e2` have the same Git tree, `75a4956a6c2a4e76e3319a2d7f1989d76de8742c`. The table uses tagged data and staged placement lists. The working directory contains unrelated modified binary assets, so I did not use those as release evidence.

| Measurement | v0.2.13 | v0.2.14 |
|---|---:|---:|
| Standing buildings / rooms | 374 / 724 | 432 / 828 |
| Open shops / working doors | 133 / 369 | 167 / 419 |
| Stalls / outdoor scenes / connectives | 230 / 162 / 84 | 284 / 242 / 127 |
| Ground links / roads tested by survey | 64 / 41 | 80 / 57 |
| Modular building designs | 60 | 60 |
| Staged placement rows / outdoor detail rows¹ | 12,819 / 2,284 | 16,256 / 3,347 |
| Survey road intervals ≥15 m / summed length | 7 / 144.1 m | 19 / 536.9 m |
| Dry grid samples ≥14 m from a listed center / total | 394 / 1,362 | 173 / 1,362 |
| Ranked, limited dry-site list | 61 | 39 |

¹ Outdoor detail means `shelteredInterior=false` in the Primary, Functional or Incidental layers. A row may represent a mesh with many parts. It is neither a triangle count nor a tally of everything a player sees.

**The expansion improved existing routes.** At roughly one sample per metre on the 41 existing roads, the share farther than 6 m from an outdoor detail origin fell from 53.9% to 43.3%. The 16 additional roads contributed 1,329 samples, 676 of them beyond 6 m. Across the larger network the share fell to 44.9%, but the absolute count rose from 2,723 to 2,861. At 8 m the absolute count falls instead. The conclusion is sensitive to distance, so use this to choose views, never to assign a visual grade.

**Detail is concentrated.** Stalls and scenes own 3,093 of 3,347 outdoor detail rows (92.4%). Counting sorted asset lists, 284 stalls have 283 distinct lists and 242 scenes have 242. This undercuts a simple explanation based on identical prop recipes. Distinct lists can still have similar silhouettes, spacing or uses. Every one of the 374 prior standing buildings retained its XY center and yaw. The [additive layout decision, DEC-146](../../decisions.md) protected continuity but also preserved pre-existing setbacks and orientations beyond the named protected routes. This is a design constraint worth revisiting locally.

### Where the survey and the passing gate disagree

The [scanner](../../../tools/city/survey_region.py) samples dry land on a 12 m lattice. A single lot, stall, scene or connective center within 14 m clears a sample. The scanner ranks candidates, suppresses neighbors within 20 m, then stops at 12 per district. It does not measure which way the nearest façade faces, whether a wall blocks it or whether anything occupies the rest of the view.

The [proposal’s claim](../../specs/v0.2.14-shuangjin-all-dossier.md) of 61/61 applied to a shortlist. Replaying the original points against the release finds **60 strictly below 14 m**. D1 at XY −9300, 14600 is exactly 14 m from `BLD_D1_065`. That boundary difference is minor. The consequential mistake was treating a ranked sample as a complete map. A fresh run still yields 39 shortlisted sites. The 173 raw flags are district grid samples, not 173 places to build.

| District | Raw flags before → after | Fresh shortlist | Gaps ≥15 m | Longest | Samples beyond 6 m |
|---|---:|---:|---:|---:|---:|
| D1 Wharves | 54 → 11 | 8 | 4 | 25.3 m | 36.1% |
| D2 Canal | 17 → 1 | 1 | 3 | 18.6 m | 36.4% |
| D3 Guild | 81 → 24 | 12 | 2 | 31.9 m | 53.9% |
| D4 Lantern | 38 → 6 | 6 | 0 | — | 43.2% |
| D5 Terraces | 1 → 0 | 0 | 0 | — | 44.0% |
| D6 Shrine | 203 → 131 | 12 | 10 | 100.7 m | 62.3% |

**Two different gap tests were in play.** The survey projects nearby lots onto streets, alleys, stair streets and quays and flags 15 m intervals. The [blocking validator](../../../tools/city/shuangjin_v3_validate.py) checks assigned buildings along 26 legacy corridors with a [35 m limit](../../../tools/city/shuangjin_v3_specs.py). Its projection differs too. All 16 new roads lie outside that loop. Fifteen of the 19 flagged intervals occur on new roads. The [technical spec, T-TOOL-08](../../specs/v0.2.14-technical-spec.md) credits the layout check with proving void closure. I reran `python -B tools/city/build_layout.py --check`. It passed all 55 files without verifying that claim.

The D5 crest dropped below the threshold. D2’s named 23.5 m gap went away, while a separate 18.6 m gap on the same walk remained. D6 East Ridge still has a 16.6 m interval near the original 30.1 m one. The 100.7 m D6 interval is on the new South Headland Crest Walk. A stall, scene and railings are nearby. That span measures building frontage, not a completely empty hundred metres. D4 illustrates the converse. No flagged building gap prevented the sparse dusk view.

## 4. Why the workflow allowed it

### Planning and execution had different definitions of a finished district

[DEC-133 and the playbook](../../city-expansion-playbook.md) responded to an earlier citywide skeleton by making one district the unit of delivery. [DEC-144](../../decisions.md) deliberately expanded the release to six districts with 16 craft tickets, preserving the craft requirements. This was an approved exception. The vertical split did produce genuine work. Its weakness was treating disjoint asset ownership as coverage of the space between those assets.

The [develop skill](../../../.agents/skills/develop/SKILL.md) ends at the spec PR. Its gates check product requirements, inventory and whether the [proposal viewer](../../../tools/city/build_proposal_viewer.py) works. Those are useful checks on the proposal. They cannot determine whether the assembled game looks complete. The skill needs to export a list of places and views whose acceptance remains open until integration.

The [product spec, AC-004](../../specs/v0.2.14.md) demands visual richness across every shop, stall, scene and sub-zone under three lighting conditions. The dossier allocates assets and stories but does not supply an exhaustive mapping from those claims to final in-game views. Counts can be verified automatically. Whether a person can infer what just happened at a doorway requires actual visual judgment.

### A contradictory dispatch weakened the review loop

All **39 retained Wave 2 dispatch prompts** for ARCH-005 through ARCH-020, including retries, contain both the four-round minimum and the two-round ceiling. Compare lines 145 and 158 in the [ARCH-011 prompt](../../../Saved/Logs/orchestrator/v0.2.14/prompts/ARCH-011-20261220-064625-c6f0.prompt.txt). The [playbook, line 102](../../city-expansion-playbook.md) requires four full-neighborhood critique cycles with changes between them. The dispatcher’s rule 9 caps offline self-review at two. Lighting changes and alternate cameras became substitutes for iterations.

- [ARCH-011](../../../Saved/Logs/orchestrator/v0.2.14/ARCH-011-20261220-064625.log), [ARCH-012](../../../Saved/Logs/orchestrator/v0.2.14/ARCH-012-20261220-064616.log) and [ARCH-018](../../../Saved/Logs/orchestrator/v0.2.14/ARCH-018-20261220-064710.log) each have one retained worker run. They describe two rounds with multiple verdicts, lighting passes or renders. The first reports the street concern.
- Some retries recovered additional review. [ARCH-017](../../../Saved/Logs/orchestrator/v0.2.14/ARCH-017-20261220-072638.log) explicitly reports round four. It would be inaccurate to conclude that every ticket stopped at two.
- The [D3 A test](../../../tools/art/test_shuangjin_d3_a.py) skips evidence verification without local previews. The [D6 C test](../../../tools/art/test_shuangjin_d6_c.py) conditionally checks a mapping of camera verdicts. Four camera names can satisfy the length check without four edit cycles. Worker-local evidence is useful during drafting but insufficient to reconstruct sign-off.

### Integration and playtesting favored selected views

The [offline viewer builder](../v0.2.14-shuangjin-all/build.py) produces 48 isolated turntable images of four assets. The remaining 48 images represent 12 baseline cameras with three proposed lighting states and one baseline each. It uses simplified materials. This is useful for comparing massing. It cannot substitute for a walk through actual game materials, lighting and scenery. The [city ledger](../../../ArtSource/Shuangjin/CITY_PROGRESS.md) accurately labels ARCH-022 as assembled and ready for verification.

| Test | Evidence in the tagged script | Limit |
|---|---|---|
| [PT-30](../../../tests/playtest/scripts/PT-30.json) | 8 reference shots and 34 other shots. The 34 divide into 11 each for D2 and D5 and three each for D1, D3, D4 and D6. | Even one dedicated shot per sub-zone per phase would require 48. Only one of 19 flagged midpoints has a PT-30 camera within 6 m in XY. Thirteen are over 20 m away. A distant camera can still see a gap. Other tests also capture the game. |
| [PT-28](../../../tests/playtest/scripts/PT-28.json) | 37 subject probes, 24 of them district street lighting samples. | These probes cannot independently certify the visual composition of 828 rooms or 167 storefronts. |
| [PT-29](../../../tests/playtest/scripts/PT-29.json) | 50 probes across 10 distinct subject IDs and five presets. | Preset consistency and a census are different questions from whether a room looks inhabited. |
| [PT-17](../../../tests/playtest/scripts/PT-17.json) | 55 screenshots, including landmark and shop views. | The art review itself flags some D5 cameras pointed at corners. A clear lens can still miss its intended subject. |

This explains how the visual sweep could pass. The review rubric emphasizes producing and inspecting the contracted pictures. A targeted check for a dry veranda, readable sign, clear stair or visible landmark can succeed even when the street around it fails. No evidence I found gives an independent reviewer responsibility for the least convincing ordinary block in every district.

### Release completion and visual acceptance diverged

The following records concern the **same integration tree**. The sequence matters more than the filenames.

1. The [targeted pass 2 report](../../../Saved/Logs/orchestrator/v0.2.14/playtest/playtest-report-pass2.md) confirms a real Martial Hall plaque fix and nine passing scripts. Its retained timestamp is 17:37 UTC. It describes a Development build. The [verification summary](../../../Saved/Logs/orchestrator/v0.2.14/verification-summary.json) records one cached deterministic quality step. Playtests ran separately. Neither record by itself demonstrates the entire dual-tier procedure in [DEC-147](../../decisions.md).
2. A [pass 1 report](../../../Saved/Logs/orchestrator/v0.2.14/playtest/playtest-report-pass1.md) **saved later** at 18:12 UTC reports 16 passing harness scripts and two exploratory failures, [D3 arch and wall interference](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass1/PROBE2-03-d3-paifang-clip-side.png) and [D6 wall striping](../../../Saved/Logs/orchestrator/v0.2.14/playtest/probes-pass1/PROBE2-04-d6-bld021-wall-closeup.png). It also describes using an empty baseline directory after encountering unhydrated older images. Treat the defects as open reports to reproduce. A still image alone cannot establish dynamic flicker. The earlier plaque check does not resolve them.
3. The [last code review](../../../Saved/Logs/orchestrator/v0.2.14/CODE-REVIEW-v0.2.14-20261220-184043.log) failed on stale D5 test coordinates and path-based spec identification. The [last art review](../../../Saved/Logs/orchestrator/v0.2.14/ART-REVIEW-v0.2.14-20261220-184052.log) failed on an obstructed D2 camera. Its board and candidate-image checks passed. The [remediation run](../../../Saved/Logs/orchestrator/v0.2.14/REMED-POSTWAVE-1-20261220-185643.log) ended with exit −15. Its attempted changes are outside the released tree.
4. The [pipeline state, line 150](../../../Saved/Logs/orchestrator/v0.2.14/pipeline-state.json) records manual completion and a skip to Release Lock. The [release log](../../../Saved/Logs/orchestrator/v0.2.14/RELEASE-LOCK-20261220-190640.log) records a waived performance check, skipped pre-merge verification and successful publication. I found no versioned Designer review, final passing cold review or locked v0.2.14 baseline manifest in the tag under [tests/playtest](../../../tests/playtest/).

This explains **why unresolved findings reached release**. It does not explain the geometry or guarantee that waiting for those particular fixes would have cured the sparseness. The art reviewer had already passed the visual comparisons. The quality standard and the release decision both need attention.

## 5. Recommended recovery

### First prove one complete walk

Use Guild West as a pilot because it has a recorded warning, a measurable gap and a clear trade. Take **Customs Avenue → Guild West Cross → Guildhall Promenade**, then reverse it. Include the backs of the frontage, one side street and a shop entrance. Keep the protected weighing yard and Customs House fixed unless a separately approved repair is necessary.

1. **Record the baseline.** Use a clean packaged build, fixed player eye height and normal field of view. Walk continuously in both directions. Capture every turn, doorway transition and roughly every 5 m in day, dusk and night. Add an off-axis camera selected by someone outside the authoring team. Record camera, build, preset and time with every frame.
2. **Fix large forms first.** Walk to the 31.9 m interval. Check whether the player sees a public side, a party wall, a raw bank or a framed civic opening. Test simple masses for a returning frontage, a receiving court or a covered work bay. Move or rotate unprotected lots if needed. Reject the layout before fine detailing if the next destination and street edges remain unclear.
3. **Build one continuous trade story.** At the receiving edge, a sling and crate labels show tea arriving. A sample tray, open ledger and seal connect the threshold to the broker’s desk. At the exit, tied parcels and a satchel face the courier route. Distinguish public work areas from clear cart lanes. Give the reverse approach an equally legible destination. Check support, door sweep, shelter, sightlines and performance again.
4. **Review without the brief.** Give a fresh reviewer the entire walk, then ask them to identify the trade, what was interrupted and the weakest stretch. Require a timestamp or camera ID for every objection. If they can only identify the story after reading the brief, revise the scene. Repeat the same views after changes. Keep intentional quiet spaces when their purpose reads clearly.
5. **Scale only after the pilot passes.** Next tackle D6 East Ridge and the crest, treating village and scenic overlook separately. Then inspect D1 dock approaches and D2 hillside gaps. Use D4’s open paving and D5’s route transitions as checks that the method catches issues even where the building test is green. Rank the rest by actual walkthrough results.

### Change the handoffs

| Owner | Change | Required before moving on |
|---|---|---|
| Planner and `develop` | Default to one district. Inventory every route, both sides, corners, backs, entrances and seams. Mark each segment as active frontage, transition, public open space or landscape with a written purpose. | Every flagged point and road has a named owner and planned view. Archive the full scan alongside the shortlist. Approval of the proposal leaves visual acceptance open. |
| Architect and workflow monitor | Reconcile the project minimum with the dispatch ceiling before work starts. Under a two-round self-review limit, schedule a separate integrated review and revision stage, or explicitly change the conflicting contract. | Reject contradictory prompts in a dispatch test. Count a revision only when an observed problem, change and same-camera comparison are recorded. Four lighting variants count as one design. |
| Layout and tooling | Derive tested roads from the final layout. Rerun the same scanner on old and new routes. Keep separate thresholds for engineering clearance and visual review. Refresh the obsolete survey test. | All links classified, all new intervals ≥15 m and remaining dry flags reviewed, and zero unexplained gaps. A lookout may pass with a documented composition and evidence. A lone prop cannot automatically close a street. |
| Artist and integrator | Keep disjoint files but assign one person end-to-end ownership of each walk. Record open concerns with route, pose, severity, responsible ticket and required repeat view. | A concern such as “pending shared integration” reopens the upstream ticket or blocks visual sign-off until resolved. Keep evidence outside disposable worktrees. |
| Playtest and independent art review | Generate a route-by-time coverage manifest from the approved plan. Include ordinary views, reverse walks, the worst-scoring stretches and an independent sample. Compare the actual game to the chosen board on enclosure, ground transitions, threshold use, upper detail, variation and readable activity. | Report inspected / required for each claim. Missing or blocked evidence is unknown. Reviewers can reject monotonous or uncomposed routes even when every object is present. |
| Release owner | Store results per build and run, keep unresolved findings across retries and separate publication status from visual acceptance. | Require a matching final review or a visible exception listing the unverified scope, reason, owner and follow-up. A performance waiver closes only performance policy. |

**Stop condition for the pilot.** Both directions are readable at normal movement speed, each segment has an intentional use or view, the unbriefed reviewer can interpret the activity, there are no unresolved blocking findings, and the same packaged build passes the physical and regression checks. Use that accepted walk as the reference for the next district. Do not set a citywide prop quota.

## 6. Reproduction and limits

From a checkout of v0.2.14 with both tags available, run

```powershell
python -B docs/reviews/v0.2.14-workflow-audit/measure.py
python -B tools/city/build_layout.py --check
python -B -m unittest tools.city.test_survey_region.TestSurveyRegion.test_shuangjin_scan_covers_all_six_districts
```

The first command emits JSON from Git objects using the checkout’s survey helpers and terrain geography. The last command currently **fails** because [the scan test](../../../tools/city/test_survey_region.py) expects D6 to contain 20 lots instead of 34. This is an outdated test fixture, not an additional 14-lot defect. The second command passed.

Road samples are equally spaced at approximately 1 m on each tagged survey road. They ignore height, walls, view direction, mesh extent, embedded decoration, lighting and movement. The view-distance calculation only uses PT-30 camera positions. Dry samples follow the original district-local search. The shortlist retest uses all districts’ centers. These are screening tools. Grade actual views separately.

Local evidence links under `Saved` depend on retained logs, which are outside Git. Some illustrative pass 2 street captures predate the final plaque fix. I distinguish them from the same-tree reports above. I did not launch the owner’s executable or verify its exact settings. The available captures and tagged data already reproduce important aspects of the complaint. They do not establish that every player saw the same scene or rule out additional runtime issues. No game, workflow or release settings were changed by this audit.
