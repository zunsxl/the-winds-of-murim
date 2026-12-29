# Hand-off · Hua Yan's movement

28 December 2026 · for whoever continues after [PR #120](https://github.com/zunsxl/the-winds-of-murim/pull/120) · Numbers and reviews are in the [reference match](reference-match.md)

**Follow-up.** The owner has since approved a trial at 3.3 steps per second and a local hip and thigh weight repair. See [Stride and turn follow-up](stride-and-cuts.md) for the checks and remaining differences. This hand-off records the earlier build.

## Where it stands

The owner asked for movement that is 99% identical to the lead reference, Yue Qingshu. **That is not reached.** Of 41 quantities read from the film, 30 match, 15 before. 252 of 253 tests passed in the final run. The other one tripped over a saved camera setting and passes with the default. The last council review ended two to one for approval, one of the two on conditions that have since been met.

The owner has not played this build. The Designer and Art Reviewer have not seen it, and there is no package.

## Decisions for the owner

1. **May she jog at 3.3 steps a second, as Yue does?** The [study](../../proposals/hua-yan-running.md) fixes 3.0. Without a yes, row 1 below cannot match.
2. **May her hands settle together with her feet after a stop?** The study wants them a beat later. Yue's settle at about the same time.
3. **Does her movement replace the [current baseline](../../movement-baseline.md#current-baseline)?** Play her first.

## The 11 that do not match

| # | Quantity | Yue | Now | Where to start |
|---:|---|---|---|---|
| 1 | Steps per second, jog | 3.3 | 3.0 | Decision 1. Then `HeroMovement.json`, the Jog recipe and every clip that joins it |
| 2 | Share of a stride on the ground | 0.37 | 0.32 | With 1. At 3.0 steps, 0.34 already failed, see below |
| 3 | Share of a stride in the air, per step | 0.13 | 0.18 | Follows from 2 |
| 4 | First foot down in a jog start | 0.10–0.18 s | 0.32 s | `JogStart` in `moves.py` needs one more step. It then ends on another phase of the stride, which the movement model and `MurimHeroAnimDirector` have to expect |
| 5 | The next foot after that | 0.20 s | 0.35 s | With 4 |
| 6 | Elbow bend in the first quarter second | under 30° | 40° | Arm timing in `starts`, `moves.py`. Keep the rear elbow driving back |
| 7 | Feet apart sideways at rest | 0–8 cm | 16 cm | The stance of Idle. Stops, starts, turns on the spot and the landing all join it |
| 8 | Hands at rest after the feet meet | within 0.17 s | 0.26 s | Decision 2. `braced` in `moves.py` |
| 9 | Hair at its highest in a corner | 80–90° | 57° | `MurimHeroHair.cpp`. The solver needs another way of bending |
| 10 | Hair ends from side to side | 20 ± 7 cm | 12 cm | With 9 |
| 11 | Arms to the side in a running leap | 90 ± 15° | 58° | `leaping` in `moves.py`, after the raised-arm fault below |

**Suggested order:** 4 to 7 first. A player sees them and they do not go against the study. Then 9 and 10, then 11.

## Open faults

All of them are in the [debt list](../../tech-debt.md) under PR #120. The three to know about:

- **Crossed ankles** for 0.13 to 0.18 s after a sprint turned sharply to a wall 4 to 30 cm away.
- **A slanted turn to a wall** about 63 cm away may depend on the frame rate. It was calculated and not seen. Widen the sweep in `T-ENG-41` to 65 cm first.
- **A raised arm is drawn towards a wall instead of away from it** (`ArmTurn` in `MurimHeroAnimPoser.cpp`). It blocks row 11.

## Tried and taken out

| Attempt | What happened |
|---|---|
| Jog contact of 0.34 with 3.0 steps a second | She crouched as she turned back, and her hips jerked in curves |
| Jog feet 3.5 cm further back and more head bob | Feet floated by 7 cm and slid 20 cm at a wall |
| Higher arms in the running leap, three versions | A hand 6 cm in a wall, or forearms that rolled 26° in one frame |
| Drawing a raised arm back about the axis across its reach | Cured the leap, but put hands 7 cm into slanted walls |
| Turning on the spot at a wall without a second start | She came round in 0.55 s and not in 0.35, with her ankles crossed for longer |
| Jog corners at 600° a second | Hips dropped 5.01 cm, limit 5. 580 holds |
| Softer hair ends | Broke the settling and smoothness checks |

## How to work on it

- **Clips:** the steps are in the [clip guide](../../../ArtSource/Animation/HuaYan/README.md#rebuild-the-clips). A build of all 32 takes about 35 seconds.
- **Tests:** `python tools/shuangjin/engine/build_cpp.py`, then `python tools/shuangjin/engine/tests.py "MurimCore.Hero+Murim.Runtime.Hero"`. The hero tests take about five minutes.
- **If `CaptureSidecarTelemetry` fails,** set `bHeroLeftShoulder=False` in `Saved/Config/WindowsEditor/GameUserSettings.ini`.
- **Play every change in the game.** Clips and tests missed four faults that only the game run showed: hands in the thighs, a hip jerk in curves, the slow turn at a wall and the rolling forearms.

**The game rig is not in the repository** ([DEC-171](../../decisions.md#automated-playtests-retired)). It plays 226 routes, measures the pose and films it beside the reference. It exists only on the machine that built this PR, in `D:\hy-run\rigtree`, with its guide in `D:\hy-run\notes\rig.md`. The analysts' readings of the film are in `ref-gait.md` and `ref-moves.md` beside it. **Do not delete that folder before the work is finished.** The rig of the pass before was lost with its worktree and had to be rebuilt from transcripts.

`python Saved/HuaYanRig/go.py <new name> --no-film`, run in `rigtree`, copies the current checkout, builds, plays and measures in about four minutes. With films it takes six to ten. A name that is used again deletes the earlier run.

The folder also holds the study copy of the film and stills from it. They stay out of the repository under [ART-RULE-003](../../decisions.md#art-sourcing-rules).
