# v0.3.0 art reviews: Hua Yan on foot

Three readings under [PROC-004](../../decisions.md#standing-rules), each on Epic at 2560 × 1440 and Low at 1920 × 1080. The Designer and the Art Reviewer worked separately and did not see each other's verdict. Captures came from the editor build in game mode, not from a package. They are not stored in the repository.

| Round | Date | Pictures | Designer | Independent Art Reviewer |
|---|---|---|---|---|
| 1 | 26 December 2026 | 45 | [Reject](designer-1.md) | [Reject](art-reviewer-1.md) |
| 2 | 27 December 2026 | 232 | [Accept with notes](designer-2.md) | [Accept with notes](art-reviewer-2.md) |
| 3, changed views only | 27 December 2026 | 132 | [Accept with notes](designer-3.md) | [Accept with notes](art-reviewer-3.md) |

The [PR 106 movement study](movement-106.md) records later changes to Hua Yan's stride, turns,
contact timing and jump release. It leaves the three review rounds and their open findings in force.
The [running rework](running-rework.md) of 28 December 2026 changes how she runs, turns, stops and jumps.
It had its own two rounds. The second rejected how she met walls. That has been repaired since, but no reviewer
has seen the repair and the owner has not judged it yet.
The [reference match](reference-match.md) of the same evening is the first pass that watched and measured the lead reference. It gives
her long, low arms, streaming hair, quicker corners and open arms in a jump, and repairs the open code findings.
The [hand-off](handoff.md) lists what was left after that pass. The [stride and turn follow-up](stride-and-cuts.md) covers the faster jog, the hip repair and changes to repeated cuts. Both readers passed the second round of 80 revised offscreen stills and 40 controls on Epic and Low. The final wall check failed in that revision.

The [sharp turns and arm swing review](turn-recovery.md) follows the opening sprint turn across the bridge, the recovery of the trailing leg and the timing of the hands. It records the new `HeroLegs.SlidesAlongWalls` result and the remaining blocked turns. Real-time playback, live HUD, a packaged build and owner acceptance remain open.

## What became of the notes

| Note | Outcome |
|---|---|
| Low: speckled shadows on her body, brown cheek, pale mark under the foot | Fixed by three settings, confirmed in round 2 |
| Low: red rims on her face in near views | Fixed, confirmed in round 3. Skin scattering reaches a third as far on Low |
| Low: black seam at the back, black soles | Open. The seam is in the approved model. The sky shade the city uses on Low darkens it and every surface that faces the ground. The owner decides whether to hide the seam |
| Low: a saw-toothed shadow edge on the thigh in some poses | Open, a limit of Low |
| Epic: hair nearly black in a dark room | Left. A matt ball of the same colour is just as dark there |
| Dusk: skin overbright | Left. A matt ball in her skin colour burns out more than she does. It belongs to the city's light |
| Hair folds at a sprint start | Fixed in round 2 (small hooked tips remained); hair streaming later reworked in the [reference match](reference-match.md), with lower-third bend still open in [technical debt](../../tech-debt.md) (`td:pr-120:hair-ends-bend`) |
| Arms, wrists, hands and knees | Fixed in the clips and in how the leg solver bends the knee |
| Jump from a stand looks weak | Better in round 3 (push still lacked drive); `JumpRiseStand` later rebuilt in the [running rework](running-rework.md) and [reference match](reference-match.md) (unpacked; owner judgment open) |
| She sinks in the frame on the way down stairs | Fixed, confirmed in round 3 |
| She leans out over the edge of a pier | Fixed, confirmed in round 3 ([EC-7](../../specs/v0.3.0.md#edge-cases)) |
| Hip corner when a leg is lifted high | On 28 December the owner allowed a local hip and upper-thigh skin-weight repair under [DEC-173](../../decisions.md#playable-hero) (`6,406` vertices in rig/FBX, `costume_proof.json` passed); both reviewers passed the hip contour on revised offscreen stills in the [stride and turn follow-up](stride-and-cuts.md#visual-review) (formal packaged and owner acceptance still open) |
| Line at the knee, orange inner thigh | Left. Both are painted in the approved map |
| Fine strands at the nape and hair ends | Open for the owner. The character standard asks for them, the approved mesh has none |
| Push-off foot meets the lower edge of the frame at a jog | Left. It follows from the 3.5 m of the [camera baseline](../../camera-baseline.md) |
