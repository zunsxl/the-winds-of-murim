# Hand-off · The first residents in Shuangjin

29 December 2026 · for whoever continues after [PR #131](https://github.com/zunsxl/the-winds-of-murim/pull/131) · Results per person are in the [review record](README.md), the design is in the [spec](../../specs/v0.4.0.md) and [technical spec](../../specs/v0.4.0-technical-spec.md)

If another blind review is planned, keep this file, the review record and the debt list from its readers until their first impressions are written down.

## Where it stands

All 24 residents stand in the city, breathe, blink and look at Hua Yan. **They have not passed as a whole.** The goal was that all 24 pass two independent reviewers. In the last look 10 pass both, 7 pass one and 7 pass neither.

The code, the import and the places work and are tested. What fails is almost always how one surface looks in the city's light. The two fix rounds agreed for this work are used up, so nothing more was changed after the last look.

The PR is a draft on purpose. The release pipeline skips drafts and picks up a PR once it is marked ready, so **do not mark it ready before the owner has decided**.

## Decisions for the owner

The spec lists [twelve questions](../../specs/v0.4.0.md#open-questions). These three decide what happens next:

1. **Is there another fix round for the 14 people below, and with what time limit?** Recommended: yes. The water carrier's cause is known, and the orchard grower may have no fault at all.
2. **Which faults in the delivered models are acceptable for passers-by?** The [list](README.md#exceptions-in-the-models) covers all 24. No model was changed. Whatever is not accepted goes back to the artist.
3. **Are the bright face maps of 15, 16 and 23 repainted?** Tuning the surface in the game cannot cure them, see below.

## The 14 that did not pass

| No. | Person | What the reviewers saw | Cause | Where to start |
|---|---|---|---|---|
| 20 | Water carrier | Shoulder leather nearly white at noon | Full sun on the only large piece outside his own shadow. The leather itself is dark brown | Turn or move him in `places.json`. Then take his leather values in `OWN[20]` back to the common ones |
| 22 | Temple attendant | Bronze crown like painted wood by day | The new light from PR #127 took away the reflections it had before | Another spot in the shrine, or the crown's metal values |
| 07 | Skein dyer | Very dark at noon, hair without strands. Toothed collar shadow at night | The room is 9% darker since PR #127. The collar is not explained | Another spot in the dye shop, nearer to daylight |
| 13 | Teahouse host | One closed lid darker than the other. Grainy tray at noon | The room is 27% darker since PR #127. The lid is not explained | Together with 05 and 15 |
| 05 | Tea factor | Closed lids red-brown | Not known | Compare the closed lid with the lid area of the delivered face map |
| 15 | Martial instructor | Ash-grey cheek from the side, dark closed lids | The cheek of the face map is 2.2 times as bright as the hands. The lids are not explained | Decision 3 for the cheek. Lids with 05 and 13 |
| 16 | Caravan escort | Pale marks on the forehead | Face map 1.4 times as bright as the hands | Decision 3 |
| 23 | Signal keeper | Pale, stained face and glaring eyes at noon | Bright face map, and 22% more light at noon since PR #127 | Decision 3, then turn him out of the sun |
| 08 | Dumpling cook | Pale spikes in a black chin beard | Not known. The separate blunt tufts are in the model | Look at the beard cards without the hair surface first |
| 10 | Customs scribe | Front hair breaks into dots at the edge | Not known. First seen after the merge with PR #127 | Compare still frames with the smoothing between frames on and off |
| 11 | Yamen constable | Dark teeth across the cap by day | Probably the 2 to 3 shadow rays per pixel that the city uses | One picture with more rays. It costs frame time that PR #127 won |
| 02 | Lighter pilot | Hat shadow hides the eyes at night | The lamp hangs behind the brim. No turn up to 45° helps | Another place, or accept it |
| 03 | Shipwright | Apron spots fade at 16 m | The delivered middle version lacks them | Repair that mesh, or accept it |
| 17 | Orchard grower | Eyes look past the player | **Possibly no fault.** Review pictures hold the eyes straight ahead of the head and do not follow the camera | Stand in front of him in the running game before changing anything |

**Suggested order:** 20 and 17 first, because they are quick to settle. Then 22, 07 and 13, which suffer from the new light. Then the three open causes: closed lids, the cook's beard and the scribe's hair. After that new pictures, and two fresh reviewers who see **all 24**, because every new pair of eyes has found new points.

## Tried and taken out

| Attempt | What happened |
|---|---|
| Toning the faces of 15 and 16 towards their hands | A torn pale edge on the forehead, where two maps meet. Only 23 keeps it |
| Darker, less rubbed leather on 20 | Hardly changed it. That led to the sun as the cause |
| Darkening the cook's beard like other black hair | It split into black and white chips |
| Detail levels changing at 5 and 8 m, as in the lab | Stitches, straw and armour changed visibly |
| Strong eye film as in the lab | Milky eyes when people look up, because the city's sky is twice as bright |
| The signal keeper on his tower | The fire burns out his face anywhere on the platform |
| The shipwright and the porter inside the den | Black at noon, because the lamps are off |
| Contact shadows off for the weaver | The grain on the forehead stayed |

## How to work on it

| To do | Command |
|---|---|
| Change a surface | Edit `TUNE` or `OWN` in `tools/ue_import/import_residents.py`, then run it with `prepare import verify --ids 20` |
| Move a person | Edit `tools/shuangjin/residents/places.json`, then `python -B -m tools.shuangjin.residents.build_data` and `python -B -m tools.shuangjin.residents.survey` |
| Build and test | `python tools/shuangjin/engine/build_cpp.py`, then `python tools/shuangjin/engine/tests.py Residents` |
| Take pictures | `python -B -m tools.shuangjin.residents.capture --ids 20 --presets epic --conditions noon,night --views portrait,figure,shoulder` |

**Things that cost time here:**

- **Do not commit, edit source or import while pictures are being taken.** The tool throws the whole launch away if the build, the data or the assets change under it.
- **The survey ends with exit code 3, not 0.** That is expected: the shipwright's light at night waits for the owner.
- **A trial import marks `game.json` as not valid.** Import normally and verify all 24 before a commit. The [debt list](../../tech-debt.md) names a case where a trial value survives that.
- **Everything with Unreal goes through the queue.** Other checkouts on the machine use it as well.
- **A change on `main` to light or shadows changes the cast.** PR #127 made several people fail who had passed before.
- **Never read the lux values of the survey as real light.** They leave out that the city dims its lamps to 0.24.

## Not checked

- Rain, snow, mist, dawn and dusk, and any packaged or Shipping build.
- The last look judged still pictures. Only one person, the caravan escort, was watched meeting Hua Yan in the running game.
- The merge of PR #132 came after the last look. It changes only the light of clear dusk and some verification scripts, so the cast was not built or photographed again.
- 28 deliberate faults for the later code were prepared and not run. An early set of 14 was noticed completely.
- The council's open findings are in the [debt list](../../tech-debt.md) under `td:residents`.

## Local files to keep

These are only in `Saved/Residents` of the checkout that built this PR, `t3-5835e4d9-f074340ef3163193`. They are not in the repository. **Do not remove that worktree before the work is finished.**

| Path | What it is |
|---|---|
| `captures-15dfc24ed`, `captures-327a00a91`, `captures-13539cddd` | The pictures of the three looks, 7.6 GB. Without them no before and after comparison is possible |
| `review/` | Briefs, the reviewers' verdicts, and the keys that say which alias was which person |
| `review_packets.py` | Makes the blind sheets for a new look |
| `lead/meet.py` | Puts Hua Yan in front of a person in the running game, for example 17. It changes `HeroMovement.json` for the run and puts it back |
| `ARCH-003/mutate.py` | The 28 deliberate faults. The run is switched off in the script since the merge with `main`. A check on 29 December still found every place in the code |
| `notes/DECISIONS.md` | Every decision with its reason and what was rejected |

`pbz/` in the same folder holds film stills of *Phantom Blade Zero*. They stay out of the repository under [ART-RULE-003](../../decisions.md#art-sourcing-rules).
