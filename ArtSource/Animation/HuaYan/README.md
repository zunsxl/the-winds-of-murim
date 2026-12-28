# Hua Yan · captured takes

Eleven takes from the **Open Motion Project by ACCAD/The Ohio State University**, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), read on 26 December 2026 from the [project page](https://accad.osu.edu/research/motion-lab/mocap-system-and-data). [ledger.json](ledger.json) lists each file, its hash, its archive and the clips made from it. Credit ACCAD wherever the clips ship.

The three `Stand` takes only line up each performer with her bind pose. IdleShift, the four turns on the spot, JumpRiseStand, Fall and Land are keyed over Idle by script. JumpRunL and JumpRunR, the leaps off either foot, are keyed over the Jog clip. JogStopAirL and JogStopAirR begin with a tenth of a second of the Jog clip, with the named foot in the air, and JogPivotL and JogPivotR reverse out of a jog and run on into it. The arms of every clip are set by script as well, in [arms.py](../../../tools/dcc/hero/animation/arms.py): the takes give legs, hips and trunk, and [recipes.py](../../../tools/dcc/hero/animation/recipes.py) holds one carry per gait.

## Rebuild the clips

Run from the project root. `WORK` is a scratch folder under `Saved/`, and `RIG` is `ArtSource/Characters/HuaYanHero/SK_HuaYan.blend`.

```
python tools/shuangjin/common/dcc.py blender tools/dcc/hero/animation/dump_rig.py RIG WORK
python -I tools/dcc/hero/animation/build_clips.py --work WORK --facts
python tools/shuangjin/common/dcc.py blender tools/dcc/hero/animation/export_clips.py RIG WORK Staging/Characters/HuaYan/Animations
python -I tools/dcc/hero/animation/build_clips.py --work WORK --exported --sheets
python tools/ue_import/import_hero_animations.py
```

The fourth command measures the transforms read back from the FBX files. It writes `report.json` and `joints.json` beside them and draws a contact sheet of every clip in `WORK/sheets`. It needs NumPy, SciPy and Pillow. It fails if any clip breaks a limit in [check.py](../../../tools/dcc/hero/animation/check.py).

## How she runs

The acting pass follows the [running study](../../../docs/proposals/hua-yan-running.md). It works from what the study
says about the films it links to. Nobody watched or traced them for these clips.

| Clip | What the recipe sets |
| :--- | :--- |
| Jog | Trunk about 7° forward. Each hand passes beside the waist and the elbow opens as it does, 88° to 110° on the left. |
| Sprint | Trunk about 15° forward and the hips higher than before, so a knee no longer stays in a crouch. The upper arm drives further back than forward and the trailing heel folds up. |
| Starts | The rear elbow goes back on the first push. |
| Hands | The first two fingers are all but open at a jog and fold a little more at a sprint. The wrist trails the forearm at both ends of the swing. |
| Stops | Out of a sprint one foot brakes, the other catches her well ahead of her hips and the first closes up behind it. No step comes after that, so she comes to rest with her feet a little further apart than in Idle. The hands come to rest after her weight does. |
| Jump from a stand | Knees and ankles give, both hands swing back and then lift her. The toes stay down for 0.155 s of the rise, so the push costs no time. |
| Reversals | The outside arm opens for balance and the inside elbow draws back. |

Her own habit is a small difference between the arms: the right elbow opens wider on the way back to clear the armlet, and the
left hand comes through closer to her ribs. `Swing.uneven` holds it. `Swing.drive` makes an elbow go back faster than it
returns, and `Swing.bend` below zero opens it on the way back and folds it on the way forward.

## Checks

The running clips let each forearm open on the backswing. Each stride loop needs at least 8° of elbow travel per
side. Check the last key before each foot strike against the strike itself. The toe hinge may turn at most 3° in
that interval, including across a loop boundary. For the high kicks listed in `engine.LONG_KICKS`, also measure
the swinging ankle on the skinned mesh. Below 30 cm, a triangle edge longer than 0.5 mm at rest may stretch to
at most twice that length. This check covers the authored swing. Contact with a particular step and the pose
after foot placement still need checking in Unreal.
