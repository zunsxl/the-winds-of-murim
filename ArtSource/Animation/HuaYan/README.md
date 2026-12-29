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

The fourth command measures the transforms read back from the FBX files. It writes `report.json` and `joints.json` beside them and draws a contact sheet of every clip in `WORK/sheets`. It needs NumPy, SciPy and Pillow. It fails if any clip breaks a limit in [check.py](../../../tools/dcc/hero/animation/check.py). For both running leaps, each forearm must roll less than 10° in every five consecutive intervals at 60 Hz. The report sums absolute changes so a quick reversal still counts.

## How she runs

The acting pass follows the [running study](../../../docs/proposals/hua-yan-running.md). On 28 December 2026 the lead
reference, Yue Qingshu's run in *Sword and Fairy: Together Forever*, was watched frame by frame and measured by eye for timing
and proportion: how long a foot stands, how far an elbow opens, how soon the feet close. It was not traced. No pose track was
taken from the film, and the clips are still built from the ACCAD takes and our own scores. Joint angles read that way are good
to about 10°.

Yue has one run, close to Hua Yan's jog in speed. The jog follows it. The sprint carries the same style further and is our own
judgement. Her level jog now takes 3.3 steps a second in play. The loop covers 228 cm in 36 frames at 60 Hz. The stair jog stays at 3.0 and the sprint at 3.75.

| Clip | What the recipe sets |
| :--- | :--- |
| Jog | Trunk about 11° forward, gaze level. The leading hip comes forward just before each strike, then takes the weight as the other side drops. The shoulders turn the other way. Each wrist travels about 48 cm. The arms hang low and long. The elbow is bent about 25° as the hand passes beside the thigh, 75° in front and 45° behind, so it opens twice a stride, and it stands out to the side as it goes back. As both hands pass her hips the upper arms come in a little (`Swing.waist`). The feet run almost on one line, 7 cm apart, and the push-off leg goes long behind her. |
| Sprint | Trunk about 16° forward. The same arms with a longer drive to the rear: about 30° at the thigh, 80° in front and 45° behind. The trailing heel folds up. |
| Stairs | She keeps the low arms of the flat run up and down. Uphill they swing a little further forward and the hands stay wider, clear of the rising knees. |
| Starts | The jog lands on the right at key 10 and meets the left strike on key 22. The rear elbow goes back and the other hand swings forward with the first push, from arms that still hang low. The fold of the run comes a little later. |
| Hands | The first two fingers are all but open at a jog and fold a little more at a sprint. Shoulder, elbow, forearm and wrist follow one another, the wrist last. |
| Stops | One foot brakes and the other closes beside it, within 3 cm of level. At a jog the feet meet 0.1 s sooner in the clip than before. In the game the timing is unchanged. Ankle, knee and hip give, the trunk leans back by no more than about 7°, and no step comes after that. Out of a sprint she is nearly upright again a tenth of a second after the feet meet, and they rest within 9 cm of their positions in Idle. The game leaves them there. The hands come to rest a beat after her weight. |
| Jumps | Both arms open sideways, one higher than the other. In a running leap the upper arms open to about 90° and 75° from hanging at the apex, with a soft bend at each elbow. In a jump from a stand they reach about 84° and 71°, with the forearms lifted once more at the top. In a leap they float up to the top and settle again while the front leg reaches for the ground. From a stand, knees and ankles give first and the toes stay down for 0.155 s of the rise, so the push costs no time. After landing she is upright again in 0.45 s. |
| Reversals | The outside arm swings round with the turn and the inside elbow draws back, both as low as in her run. Arms and trunk keep moving over the planted foot, and she leans into the new way before she leaves it. |

Her own habit is a small difference between the arms: the right elbow opens 2° further and is carried wider to clear the armlet,
and the left hand comes through closer to her ribs. `Swing.uneven` holds it. `Swing.twice` is the second fold of the elbow in each
stride. `Swing.drive` makes an elbow go back faster than it returns, and `Swing.bend` and `Swing.lag` say how late elbow and
forearm follow the upper arm. `Swing.early` brings the fold behind her forward, so the hand turns round on a bent elbow.

## Checks

In the running clips each forearm opens as the hand passes the thigh. Each stride loop needs at least 8° of elbow travel per
side. Check the last key before each foot strike against the strike itself. The toe hinge may turn at most 3° in
that interval, including across a loop boundary. For the high kicks listed in `engine.LONG_KICKS`, also measure
the swinging ankle on the skinned mesh. Below 30 cm, a triangle edge longer than 0.5 mm at rest may stretch to
at most twice that length. This check covers the authored swing. Contact with a particular step and the pose
after foot placement still need checking in Unreal.
