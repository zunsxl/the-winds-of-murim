# Hua Yan · Stride and turn follow-up

28 December 2026 · [Previous hand-off](handoff.md) · [Running study](../../proposals/hua-yan-running.md) · [Movement baseline](../../movement-baseline.md)

## Scope

The owner’s quay recording shows a pause in the backswing and a stiff transfer of weight. The second recording shows the legs winding across each other on repeated changes of direction, particularly near 7.5 and 10 seconds. The comparison build was `714b5ce28`. Both recordings, study footage and working captures stay out of the repository.

Under [DEC-173](../../decisions.md#playable-hero) and [AC-001 to AC-005](../../specs/v0.3.0.md), keep the approved figure at rest, her skeleton, outfit, textures, speed and response times. The owner allowed two trials, a 3.3 step/s flat jog conditional on contact and turn checks, and a local hip and upper-thigh weight repair. The [running study](../../proposals/hua-yan-running.md) still calls for a small delay before the hands settle. No package, release or change of the owner’s current baseline is part of this pass.

## What changed

- The arms come through the back of the swing sooner. A small lead from the collarbone, a delayed turn of the palm and a looser grip keep the arm moving even as the elbow opens. The right arm still clears the armlet. The advancing hip leads the strike and takes the load as the opposite side drops.
- The right foot lands on frame 10 of the jog start. Frame 22 meets the left strike of the loop. Each foot has 35% of a stride on the ground. The 36-frame source cycle at 60 Hz covers 228 cm. Distance drives it at 3.3 steps/s in play. The stair jog stays at 3.0, the sprint at 3.75. Twenty of the 32 clips changed, including the starts, stops, pivots, running leaps and stairs that share the arm motion.
- The hips and chest now choose the next direction from the current facing. A reversal sheds the previous angular speed. The free leg tracks the turning body, leaves room for the planted heel and lowers into the next contact. Height prediction includes the distance still to brake. At a slant, both collision sweeps contribute to the estimate of stopping room.
- [Hip weights](../../../tools/dcc/hero/character/hip_weights.py) redistribute the local budget among the pelvis, the two thighs and their first twists. The [proof](../../../tools/dcc/hero/character/proof_rules.py) pins the repaired rows independently. Restoring those five columns must recover the entire previous playable skin.

## How to reproduce the checks

Follow the [rig rebuild](../../../tools/dcc/hero/character/README.md) and [clip rebuild](../../../ArtSource/Animation/HuaYan/README.md#rebuild-the-clips) in that order. The [FBX measurements](../../../Staging/Characters/HuaYan/Animations/report.json), [reopened clips](../../../Staging/Characters/HuaYan/Animations/unreal.json), [costume proof](../../../ArtSource/Characters/HuaYanHero/costume_proof.json) and [saved mesh verification](../../../Staging/Characters/HuaYan/unreal.json) travel with the branch.

Run `python tools/shuangjin/engine/build_cpp.py`, then `python tools/shuangjin/engine/tests.py "MurimCore.Hero+Murim.Runtime.Hero"`. For the reported cases, watch `HeroLegs.RunningStride`, `HeroLegs.RepeatedCuts`, `HeroLegs.TurnsBackOnTheRightFoot`, `Hero.T_ENG_41_CameraTurnsIntoTheWall` and `HeroAnim.ImportedAssets`. Keep the clearance, joint motion, sole drift, start and stop limits in force.
