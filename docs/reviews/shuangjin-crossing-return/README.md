# Shuangjin · Crossing and return

[Brief](../../specs/v0.2.22.md#follow-up-study--crossing-and-return) · [Technical study](../../specs/v0.2.22-technical-spec.md#follow-up-study--crossing-and-return) · [Art direction](../../art-direction.md) · [Visual standard](../../visual-fidelity.md)

**Visual acceptance remains open.** Six independent readers over three rounds would keep this direction over the starting city, on Epic and Low. The last two call it clearly more mysterious and inviting to cross. None of the six cleared it. The [last round](closing.md) lists what still fails and what to do first.

The study starts from `85dbeb27fd147bce63f117f360c6d360cd8b6ecd`. The map, placements, routes, lamp positions, lamp hours and clock are unchanged.

## What changed on the walk

- **The return.** The turn out of the court used to face a blank wall. It now opens over a lower parapet onto a lantern, a twisted tree and a single peak, with a pole rack in shelter beside it.
- **The bank lane.** Hoods and awnings break the long wall. One bay holds a hauling line and another a porter's rain cape and hat. The drain spouts run from real stone mouths to the paving.
- **The distance.** Storm cloud has form and a pale break. Ridges stand behind the hall and Lantern Street. The air cools and thins the far roofs, so near timber, middle roofs and the tower separate.
- **The ground.** Puddles follow the fall of the street and carry the warm doorways. The white outline around every slab is gone.

## Before and after

Matched frames from the continuous rain walks at 18:30, reduced to 1280 × 720 for viewing. The [frame list](frames/frames.tsv) gives each run and the SHA-256 of the native frame. Judge from the native frames.

| | Starting city | This study |
|---|---|---|
| Turning back · Epic | ![Turning back before, Epic](frames/return-epic-before.webp) | ![Turning back after, Epic](frames/return-epic-after.webp) |
| Turning back · Low | ![Turning back before, Low](frames/return-low-before.webp) | ![Turning back after, Low](frames/return-low-after.webp) |
| The hall · Epic | ![The hall before, Epic](frames/hall-epic-before.webp) | ![The hall after, Epic](frames/hall-epic-after.webp) |
| The hall · Low | ![The hall before, Low](frames/hall-low-before.webp) | ![The hall after, Low](frames/hall-low-after.webp) |
| Lantern Street · Epic | ![Lantern Street before, Epic](frames/street-epic-before.webp) | ![Lantern Street after, Epic](frames/street-epic-after.webp) |
| Lantern Street · Low | ![Lantern Street before, Low](frames/street-low-before.webp) | ![Lantern Street after, Low](frames/street-low-after.webp) |
| The first shelter · Epic | ![The first shelter before, Epic](frames/shelter-epic-before.webp) | ![The first shelter after, Epic](frames/shelter-epic-after.webp) |
| The first shelter · Low | ![The first shelter before, Low](frames/shelter-low-before.webp) | ![The first shelter after, Low](frames/shelter-low-after.webp) |
| Leaving the hall · Epic | ![Leaving the hall before, Epic](frames/exit-epic-before.webp) | ![Leaving the hall after, Epic](frames/exit-epic-after.webp) |
| Leaving the hall · Low | ![Leaving the hall before, Low](frames/exit-low-before.webp) | ![Leaving the hall after, Low](frames/exit-low-after.webp) |

## The record

| Round | What changed | Read blind | Read with the key |
|---|---|---|---|
| Starting city | | [Reading](original-first.md) | [Assessment](original-assessment.md) |
| [First](pilot.md) | Light, air, cloud, eaves, gallery, ridges, wet stone | [Designer](designer1-first.md) · [Art](art1-first.md) | [Designer](designer1-assessment.md) · [Art](art1-assessment.md) |
| [Second](revision.md) | Bank bays, brick return, spout, softened rock, broken pools | [Designer](designer2-first.md) · [Art](art2-first.md) | [Designer](designer2-assessment.md) · [Art](art2-assessment.md) |
| [Third](closing.md) | Calm roofs, uneven rain marks, drain mouths, cape and hat | [Designer](designer3-first.md) · [Art](art3-first.md) | [Designer](designer3-assessment.md) · [Art](art3-assessment.md) |

Every blind reading was saved and hashed before its reader saw the key. In the keyed assessments, links to local captures were shortened to paths. Nothing else in them was edited.

The studies behind the changes cover [walls and ridges](geometry.md), [stone and tile](surfaces.md), [rain, leaves and light](weather.md) and the [capture method and controls](controls.md).

## Limits

The captures come from the Unreal editor at a 1.6 m inspection eye, not from a packaged game or a player camera. Readers judged ordered frames, not real-time playback. Frame cost is unmeasured. The lossless captures stay on the review machine under `Saved/Cinematic`.
