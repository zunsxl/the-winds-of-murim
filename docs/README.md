# The Winds of Murim

Yunchuan is the human continent. Its [atlas](references/Yunchuan-Map.png) follows the river from Shuangjin’s island market to the Radiant Celestial Courts above Rime Peak. Far south and deep beneath the ocean lie [the sea-demon realms of the Vermillion Deep](atlas/south/index.html).

## World design

| Question | Start here |
|---|---|
| What can the player do, and where? | [Vision and geography](vision.md) · [World atlas](references/Yunchuan-Map.png) |
| Where are the routes, rooms and surrounding areas? | [Yunchuan field guide](atlas/README.md) · [Interactive plans](atlas/index.html) · [Printable atlas](../output/pdf/Yunchuan-Field-Atlas.pdf) |
| What lies deep beneath the far southern sea? | [The Vermillion Deep · The Hollow Sun](atlas/south/README.md) · [Proposed geography](atlas/south/index.html) · [World scroll and field sheets](../output/pdf/Yunchuan-The-Vermillion-Deep.pdf) |
| What exists today, and what comes next? | [Roadmap](scope.md) · [Build version](../VERSION) |
| What must every new character model pass? | [Character model minimum](character-model-standard.md) · [25 reference models](../ArtSource/Characters/Shuangjin/index.html) · [Review record](character-model-standard.md#review-record) |
| How should people look, and how close are ours to *Phantom Blade Zero*? | [Character baseline](character-baseline.md) · [Dark wuxia guide](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md) |
| How should a place look and feel? | [Art direction](art-direction.md) · [Grounded studies and Garden of Immortals](references/art-direction/index.html) |
| Which visual direction leads at each location? | [20 selected directions](atlas/area-studies/README.md#selected-directions) · [Visual index](atlas/area-studies/index.html) · [Print edition](../output/pdf/Yunchuan-Visual-Studies.pdf) · [Existing Shuangjin design](atlas/cities/shuangjin/README.md) |
| What identifies a place when the signs are hidden? | [Micro-life design study](atlas/micro-life/README.md) · [Browse every stop and crossing](atlas/micro-life/index.html) · [Recognition test](atlas/micro-life/index.html#recognise) · [Print edition](../output/pdf/Yunchuan-Micro-Life.pdf) |
| How should the hero move and fly, and how should the camera follow? | [Movement baseline](movement-baseline.md) · [Flight baseline](flight-baseline.md) · [Flight look and feel](flight-feel.md) · [Playable flight sketch](references/flight-feel/index.html) · [Camera behaviour baseline](camera-baseline.md) · Flight feel approved in [DEC-170](decisions.md#flight-feel). The rest is proposed, awaiting owner approval |
| How do we judge light, weather and depth? | [Visual fidelity](visual-fidelity.md) · [Reference measurements](references/visual-fidelity/index.html) |

### Phantom Blade Zero references

| [Low sun · open country](references/visual-fidelity/field.webp) | [Rain street · shelter](references/visual-fidelity/street.webp) |
|---|---|
| ![Traveller among backlit grasses and distant ridges](references/visual-fidelity/field.webp) | ![Dark eaves and lanterns framing a pale ridge](references/visual-fidelity/street.webp) |
| Goldrice · backlight, wind and a distant landmark | Shuangjin · wet stone, an open sky gap and a warm doorway |

Both screenshots are from *Phantom Blade Zero* by S-GAME. Use them for visual reference only. Keep them out of game content.

The proposal [Where the light falls](proposals/phantom-blade-zero.md) compares these references with Murim concepts and archived game views. The [illustrated PDF](../output/pdf/Murim-Visual-Proposal.pdf) includes the proposed Shuangjin lighting study and Goldrice field test.

## Cities

[City designs](atlas/cities/README.md) hold local maps, architecture, images, data and camera routes. Start at the two crossings in [Shuangjin](atlas/cities/shuangjin/README.md), take the passenger boat to [Lantern Ward](atlas/cities/lantern-ward/README.md) or follow the grain trade inland to [Danyang](atlas/cities/danyang/README.md). The [v0.2.21-claude spec](specs/v0.2.21.md) describes the rebuilt port and its outstanding checks.

## Shared rules and evidence

- [Standing rules and decisions](decisions.md) cover approvals, release checks and art ownership. [City life](city-life-contract.md) covers surveyed streets, activity, rooms and independent review.
- [Versioned specifications](specs/) define each release. Use the matching product and technical files when reproducing a build. Older camera, art and performance targets apply only to their historical context.
- [Pull request validation](decisions.md#pull-request-validation) explains how a PR is checked, repaired and merged. The [quality gates guide](../quality-gates/README.md#release-pipeline) has the details. The [nightly verification](decisions.md#nightly-verification) audits each day's work on `main`.
- [Reviews](reviews/) contain test evidence. Track unresolved work in [district exceptions](reviews/district-exceptions.json) and [technical debt](tech-debt.md). Record asset rights in the [art ledger](../ArtSource/ART_README.md).
