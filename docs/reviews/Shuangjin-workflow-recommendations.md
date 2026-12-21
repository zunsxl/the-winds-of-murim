# Shuangjin workflow recommendations

**Post-mortem of v0.2.12 · Lessons from v0.2.14 · Visual reference from the isolated D3 pilot**

**First decision for the next release.** Commission one complete, walkable street within one district. Give one person responsibility for how the whole street reads. Require a packaged walkthrough and independent review of its weakest shop, street edge and transition before authorizing parallel work across the district.

The owner approved the D3 courier post as a visual direction. Its transferable lesson is that a player should be able to infer **what was built, what changed over time and what someone was doing moments ago**. The pilot stays isolated. Its assets, static lighting, collision assumptions and proposed backstory carry no production approval.

This is a change proposal. The implementation status below describes the local workspace at the time of review. It does not imply that the changes have shipped.

## 1. What actually failed

The v0.2.12 Canal Market reviews found the problems. The designer recorded three P0, two P1 and one P2 finding. The art reviewer recorded two critical and three high findings. Those reports overlap. DEC-138 authorized release for that version without the combined visual repair pass. Both failed reports remained on record. Future releases need earlier opportunities to correct the work and a reliable way to carry exceptions forward.

| Evidence | What the next workflow must catch |
|---|---|
| Six sampled ground-floor shops showed roughly 70–90% bare floorboards. The designer requested a review of all 16 new buildings. | Check every changed shop from the entrance and from inside. A furnished room can still look vacant from the street. |
| Zones A, C, D and the plaza near E had broad paved expanses with isolated objects. | Review the ordinary walk between destinations, including the reverse journey. Give each open space a clear function and designed boundaries. |
| None of 87 reviewed PNGs established the rebuilt warehouse exterior. Some views showed a door or the wrong structure. | Verify that the intended subject and its defining features are actually visible before accepting a capture. |
| A hillside read as stretched stone and became a snow ramp. Covered surfaces showed wet reflections. Night lighting blew out hoist components. | Pair clear, rain, snow and night views at the same locations. Assign terrain, material and lighting defects separately. |
| All 15 PT-29 records reported Epic despite a five-preset comparison. | Verify the effective renderer configuration and reject repeated preset evidence. |
| In v0.2.14 an artist reported a sparse street pending integration, then returned an empty blocker list. | Persist unresolved concerns across tickets. Require a named reviewer to revisit the same camera after integration. |

The 70–90% figure is a visual assessment of six views. It should never become a universal floor-coverage quota. Shops need walking room, courtyards need breathing space and working yards need clear lanes.

## 2. Prioritized changes

| Order | Change | Accountable owner | Stop condition |
|---|---|---|---|
| 1 | Separate visual acceptance, exception approval and release authorization. | Release manager and orchestrator | A failed or waived candidate cannot become a visual baseline automatically. |
| 2 | Prove one representative street before scaling. Include a difficult transition and a mundane interior. | Planner and integration lead | Hold parallel production if the weakest approach still reads as unfinished. |
| 3 | Lock the street plan, camera intent and building histories before asset production. | Planner and designer | Return unassigned frontage, unspecified open land or missing references to planning. |
| 4 | Give micro-detail and weathering separate work and review time. | Technical artist | Reopen the relevant work when either category fails, even if total quality scores are high. |
| 5 | Capture every changed public-facing space and test the evidence itself. | Implementer and playtester | Wrong subject, stale build, missing lighting state, blocked route or false preset invalidates the affected evidence. |
| 6 | Fund a combined repair pass and independent recheck before release. | Integration lead and cold reviewers | Leave unresolved defects open. If time runs out, narrow scope or record a specific exception. |

## 3. Change the agent instructions

Use these as standing instructions for district work. They are responsibilities, so an existing agent can fill a role. Keep the final reviewer independent of the authors.

| Role | Required behavior | Required handoff |
|---|---|---|
| `$develop` and planner | Survey all ground routes and dry land. Pick one district and one representative street. Define who lives or works here, how goods move, where people wait and what each open area does. | District plan, zone owners, building histories, coverage map, reference views and visible rejection criteria. |
| Designer | Select positive references and examples of unacceptable work. Describe what must be visible from the street, doorway and arm’s length. Identify what should remain clean, empty or recently repaired. | Annotated views and a short test for each intended activity. Keep the answers out of the blind review packet. |
| Architect | Turn the plan into seven ordered waves. Reserve time for revising layouts, rebuilding the package and reviewing fixes. Keep parallel ownership disjoint. | Ticket dependencies, named integration lead, physical budgets and capture obligations for every change. |
| Technical artist | Compose each place around a specific task. Model the use of materials, contact, deformation, repair and accumulated wear. Compare the same cameras after each consequential edit. | Matched evidence, critique, physical checks and a recorded finding for every unresolved concern. |
| Integration lead | Own the gaps between tickets. Walk the merged street, inspect seams and reopen layout or architecture when props cannot solve the problem. | Worst-location list, cross-zone fixes and evidence that deferred work actually happened. |
| Implementer | Make camera and route tests identify the intended subject, actual preset, build and environment. Keep shelter, lighting, navigation and performance tests independent. | Reproducible packaged scripts, failure logs and evidence manifest. |
| Playtester | Walk both directions, look sideways, enter buildings and inspect exits. Test the same places under changed conditions. Flag clipping, popping and unusable framing. | Continuous route traces, representative movement footage and matched stills. |
| Independent art reviewer | First infer the activity from anonymous views. Then compare with the brief. Score each zone and explain the weakest views. | Frozen first reading, scores, exact evidence references and explicit verdict on each repair. |
| Code reviewer and release manager | Verify that approvals, tests and evidence refer to the same candidate. Check exceptions and regressions before release. | Separate technical, artistic and release decisions with revision identifiers. |

## 4. Use seven production waves

The local district workflow already defines these seven waves. Keep the order and strengthen what must be shown at each handoff.

1. **Foundation.** Map public and service routes, grades, drainage, building setbacks and intended open space. Walk the block at player height before dressing it. Reopen layout for a barren route or inaccessible shop.
2. **Architecture.** Establish street enclosure, entrances, roof silhouettes, side walls, rear elevations and transitions. A blank wall dominating the approach needs an architectural decision. A few crates rarely resolve it.
3. **Craft.** Furnish a complete activity from incoming supplies through work, storage and dispatch. Give every changed interior usable furniture, functional stock and traces of recent activity. Preserve door swings, sightlines and aisles.
4. **Micro-detail.** At 0.5 m inspect seams, edges, grain, knots, fasteners and support. At 1 m inspect handling marks and tool placement. At 2 m check the task. At 3 m check whether the whole arrangement reads clearly. Return to the street to verify its contribution.
5. **Weathering and history.** Show exposure, repeated use, maintenance and adaptation. Capture the same scene before and after ageing so the reviewer can isolate that contribution.
6. **Integration.** Merge the work, check terrain and weather, remove repetition, walk the weakest routes and compare across zone boundaries. One lead owns the combined result.
7. **Acceptance.** Review the actual packaged candidate, resolve findings and retest affected views. Keep the release decision distinct from the artistic verdict.

Retain the existing two offline render rounds per ticket across attempts. Use the first to diagnose and the second to demonstrate the change. If a defect survives, explicitly reopen the responsible work and allocate a repair ticket. Never resolve a defect merely because the render budget expired.

## 5. Turn the pilot into repeatable art direction

For the representative street, keep four matched states in the reviewer. Capture the released condition, the functional build with micro-detail, the aged surfaces, and the final occupied setting with repairs and adaptations. Keep camera, field of view, clock, weather and quality preset fixed within each comparison. Record intentional lighting changes separately.

The D3 study used a courier post with an existing rice sign. A plausible former rice shop explained a reused frontage, patched sign, worn counter and later parcel equipment. This is a design hypothesis. Future buildings need histories drawn from their own uses.

| Pilot observation | Production rule | How to reject weak work |
|---|---|---|
| Parcels looked like rigid boxes. | Distinguish cloth, paper, wicker and timber through silhouette, compression, seams, ties and response to weight. | Inspect at 0.5–1 m. Reject identical corners, hovering string, intersecting bundles and repeated rotations. |
| The drain looked too regular. | Follow the grade and outlet. Vary joints, repairs, chipped edges, dampness and sediment where flow explains them. | Inspect the full water path in rain. Reject arbitrary dirt, uniform spacing or a channel sitting implausibly above the paving. |
| Roof repairs were difficult to see. | Give replacement tiles a credible repair boundary and a readable difference in material age. | Require a normal approach and an elevated diagnostic view. Do not exaggerate damage solely to improve an aerial shot. |
| A fixed lantern made daylight too orange. | Bind light and emissive intensity to the game’s time and weather system. Preserve local colour and legibility. | Compare the same counter in daylight, dusk and night. Check highlights, shadows, spill and performance on both quality tiers. |
| The bench improved close up while the street remained sparse. | Design the counter, frontage, threshold, alley and opposing street edge together. | Fail the street if removing the hero close-up leaves no clear activity or spatial purpose. |

### Copyable building brief

```markdown
- Building ID, zone, owner and reference views
- Original use, present use, approximate age and occupants’ means
- What was replaced, what survived and why
- The task interrupted moments ago and its visible sequence
- Materials touched, rubbed, exposed to rain or sheltered
- Where dirt collects, where people sweep and what stays clean
- One deliberate asymmetry or alteration with a physical cause
- What the player should recognize from the street, doorway and work surface
- Clearance, interaction, shelter, light and performance constraints
- The specific result that would cause rejection
```

Use shared district patterns where they make sense. Wharves collect salt and tide marks. Market stalls show handling and repeated cleaning. Customs offices show freight impacts, ink and repaired fittings. Residential lanes show successive household changes. Affluent properties can be old, polished and meticulously maintained.

## 6. Make evidence difficult to misread

**Already present locally.** The district tools generate route samples at intervals of 5 m or less, flag road gaps of at least 15 m, retain dry-land candidates, inspect both sides of the street and require dispositions. They support matched detail cameras, packaged images and movement traces, separate blind readings, seven wave approvals and per-zone scoring. The monitor applies the district checks to opted-in work. These checks still depend on honest reviewer input.

**Recommended additions, in implementation order**

1. **Validate the subject.** Add an expected subject ID, required visible features and allowed occlusion to every proof camera. Check projected bounds and visibility in the package. Have a reviewer confirm semantic framing. A warehouse door cannot satisfy a request to show a roof and projecting hoist.
2. **Test the entire changed set.** Reconcile the plan with the actual changed buildings, interiors, streets and terrain. Include ordinary and adverse views alongside selected hero images. Require a reason, owner and evidence for exclusions.
3. **Bind evidence to the build.** Have the build process write the source revision and package hashes. Verify that record before capture. Retain original images, pose, phase, effective preset, route trace, failures and reviewer decisions together.
4. **Extend environmental checks.** Add matched rain, snow, shelter and dry-ground witnesses to high-risk sites. Validate all five effective PT-29 preset values independently. Keep Epic and Low performance testing separate from screenshot quality.
5. **Generate the comparison reviewer automatically.** Include four-stage pairs, time controls, close inspection, street context, camera metadata, findings and links to original evidence. Make the weakest views as easy to reach as the strongest.
6. **Preserve failed attempts.** Quarantine incomplete captures and keep crash logs. A successful retry restores missing evidence. Repeated instability remains a separate engineering finding.

## 7. Make findings survive integration and release

Use the existing `CITY_FINDING` record for unresolved concerns. A phrase such as “pending integration” must create an owned follow-up even if the ticket has passed its local tests.

```text
CITY_FINDING {"id":"D2-C-001","location":"Zone C market approach, reverse view","severity":"high","owner":"foundation","summary":"The stall stands alone against a bare slope. Recheck enclosure and grade after integration."}
```

**Recommended lifecycle.** Open → assigned → corrected awaiting verification → independently verified. Keep intentional design decisions separate from exceptions. Reopening an earlier wave invalidates its approval and those of dependent waves. Retain the original evidence and reason.

| Decision | Meaning |
|---|---|
| Visual direction approved | The owner endorses an example or approach. No other location inherits a pass. |
| Artistically accepted | Every zone meets the rubric, the independent review passes and all findings have verified dispositions. |
| Released by exception | The owner authorizes this specific candidate despite recorded failures. Preserve the failed verdict, affected locations, owner, reason and next review milestone. Exclude it from automatic benchmark promotion. |

Carry unresolved exceptions into the next planning session automatically. Show them before new expansion proposals. Require a disposition for each. Enforce equivalent checks on manual merge paths through repository rules where available.

### Existing scoring policy

Score each zone from 1 to 5. Composition, story, micro-detail and weathering each carry 15%. Density and architecture each carry 10%. Materials, lighting, terrain and physical credibility each carry 5%. Require **at least 4 in every category and 85/100 per zone**. A failed lived-in verdict or missing evidence blocks acceptance regardless of the average.

Require reviewers to identify the five weakest street views, five weakest architectural views, and at least one weak interior, repeated pattern, transition and open space. Cite actual images and explain why each location passes or needs work. Distinguish a flawed scene from a camera that failed to show it.

## 8. Prove the workflow before the next expansion

Run a regression exercise using archived evidence and synthetic failure cases. Do not modify the old release, its reviews or the approved pilot.

| Deliberate test | Expected outcome |
|---|---|
| Submit the v0.2.12 warehouse door as exterior proof. | Reject the capture and request the missing roof and hoist view. |
| Submit the six empty shop views alongside a strong warehouse interior. | Fail the affected shops and inspect the remaining changed interiors. |
| Submit a detailed workbench with a barren reverse approach. | Reopen street composition even when the bench scores highly. |
| Report five presets with every observed value set to Epic. | Reject preset evidence. |
| Submit the stretched snow slope, wet covered paving or blown-out hoist. | Assign terrain, shelter or lighting repair and require a matched retest. |
| Mention a sparse street in prose and return an empty blocker list. | Block handoff until a finding is recorded or an independent reviewer documents why it is inapplicable. |
| Change the candidate after review or waive a failed verdict. | Require fresh evidence for the changed build. Preserve a waiver as an exception and prevent automatic baseline promotion. |

**Recommended rollout.** First implement the regression cases and exception tracking. Next add subject, weather, lighting and preset validation. Then trial the full seven-wave process on one street. Expand only when the independent reviewer can identify the intended work, age and use from ordinary packaged views and the failure cases above reliably stop acceptance.

## Source records

These paths are relative to the game repository root unless marked otherwise. The guide is usable without the repository.

- [v0.2.12 visual review](../../tests/playtest/v0.2.12-visual-review.md) and [art review](../../tests/playtest/v0.2.12-art-review-v1.md) — original defects, coverage and verdicts.
- [Decision log](../decisions.md) — DEC-138 for release exceptions, DEC-148 and DEC-149 for subsequent workflow changes.
- [v0.2.14 workflow audit](v0.2.14-workflow-audit/README.md) — Guild West handoff and survey gaps.
- [Current district review procedure](../district-review.md), [city expansion playbook](../city-expansion-playbook.md) and [district verifier](../../tools/city/district_review.py).
- Local pilot evidence under `Saved/D3Pilot/` includes `Courier-post-notes.md`, `Courier-post-review.html` and `Courier-post-evidence.json`. The four stages contain 132 matched captures across 11 cameras and three lighting conditions. These files remain outside the game.
- Change locations include `.agents/skills/develop/`, the sibling `agents/agents/` role definitions and `agent-workflow-monitor/orchestrator/district_checks.py`. Coordinate these changes across repositories so published instructions and enforcement stay aligned.
