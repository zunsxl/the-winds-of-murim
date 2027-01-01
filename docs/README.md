# The Winds of Murim

Yunchuan is the human continent. Its [atlas](references/Yunchuan-Map.png) follows the river from Shuangjin’s island market to the Radiant Celestial Courts above Rime Peak. Far south and deep beneath the ocean lie [the sea-demon realms of the Vermillion Deep](atlas/south/index.html).

## World design

| Question | Start here |
|---|---|
| What can the player do, and where? | [Vision and geography](vision.md) · [World atlas](references/Yunchuan-Map.png) |
| Where are the routes, rooms and surrounding areas? | [Yunchuan field guide](atlas/README.md) · [Interactive plans](atlas/index.html) · [Printable atlas](../output/pdf/Yunchuan-Field-Atlas.pdf) |
| What lies deep beneath the far southern sea? | [The Vermillion Deep · The Hollow Sun](atlas/south/README.md) · [Proposed geography](atlas/south/index.html) · [World scroll and field sheets](../output/pdf/Yunchuan-The-Vermillion-Deep.pdf) |
| What exists today, and what comes next? | [Roadmap](scope.md) · [Build version](../VERSION) |
| What must every new character model pass? | [Character model minimum (current baseline & target rules)](character-model-standard.md) · [25 pinned current-baseline models](../ArtSource/Characters/Shuangjin/index.html) · [Review record](character-model-standard.md#review-record) |
| How should people look, and how close are ours to *Phantom Blade Zero*? | [Character target vs. current baseline](character-baseline.md) · [Shuangjin face review](reviews/shuangjin-faces/README.md) · [Dark wuxia guide](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md) |
| How should a place look and feel? | [Art direction](art-direction.md) · [Grounded studies and Garden of Immortals](references/art-direction/index.html) |
| How do I read health and reserves? | [Lotus Guard and Unreal renders](references/hud/README.md) · [Interactive HUD studies](references/hud/index.html) |
| Which visual direction leads at each location? | [20 selected directions](atlas/area-studies/README.md#selected-directions) · [Visual index](atlas/area-studies/index.html) · [Print edition](../output/pdf/Yunchuan-Visual-Studies.pdf) · [Existing Shuangjin design](atlas/cities/shuangjin/README.md) |
| What identifies a place when the signs are hidden? | [Micro-life design study](atlas/micro-life/README.md) · [Browse every stop and crossing](atlas/micro-life/index.html) · [Recognition test](atlas/micro-life/index.html#recognise) · [Print edition](../output/pdf/Yunchuan-Micro-Life.pdf) |
| How should the hero move and fly, and how should the camera follow? | [Movement target & current baseline](movement-baseline.md) · [Camera target & current baseline](camera-baseline.md) · [Flight target baseline](flight-baseline.md) · [Flight look and feel](flight-feel.md) · [Playable flight sketch](references/flight-feel/index.html) · Flight feel direction approved in [DEC-170](decisions.md#flight-feel); `v0.3.0` on-foot movement and shoulder camera implemented as trials under [DEC-173](decisions.md#playable-hero) (editor-verified, unpacked). Remaining movement, camera and flight decisions are open |
| How do cultivators train, discover Daos and become immortal? | [Cultivation and Dao charter](cultivation-baseline.md) and [modular system guides](cultivation/README.md) (approved in [DEC-178](decisions.md#cultivation-baseline) & [DEC-179](decisions.md#cultivation-systems-expansion), numbers on trial; new code paused after PR #129 until Phase 1 ships) · Lotus Guard shows the reserves from the [three paths](specs/p2-2-cultivation-paths.md) ([DEC-177](decisions.md#cultivation-paths)) · [Implementation goals](proposals/cultivation-implementation.md) |
| How do people live, notice the hero and remember? | [NPC baseline](npc-baseline.md) (proposed) · [First residents and walking](specs/v0.4.0.md) · [The 250 residents](../tools/shuangjin/population/README.md) (homes, work and days in the data) · [Micro-life study](atlas/micro-life/README.md) · [City life contract](city-life-contract.md) |
| How do we judge light, weather and depth? | [Visual fidelity](visual-fidelity.md) · [Target reference measurements](references/visual-fidelity/index.html) · No packaged current visual baseline is locked yet |

## Target vs. current baselines

See [Target and current baselines](decisions.md#target-and-current-baselines) for the governing definitions.

| Domain | Target baseline (what we want to achieve) | Current baseline (verified non-regression floor today) |
|---|---|---|
| **Characters** | *Phantom Blade Zero* ([target frames](character-baseline.md#target-frames), [target rules](character-model-standard.md#target)) and Dark wuxia ([DEC-169](decisions.md#character-direction)) | Pinned `98285c04b` cast and Hua Yan ([reference cast](character-model-standard.md#reference-cast)) plus the 27 Dec [raised floor](character-model-standard.md#raised-floor) (R2 study: 24 residents isolated-UE-lab tested under fixed lighting and 12 refined, outside game; city lighting, PROC-004, owner exceptions and unreviewed `SK_SJ2_25_HuaYan` open); playable `v0.3.0` Hua Yan ([DEC-173](decisions.md#playable-hero) trial, editor-verified, unpacked) derived separately from the pinned study |
| **World art & lighting** | Two PBZ views ([ART-RULE-001](decisions.md#art-sourcing-rules)), [art direction](art-direction.md), [Garden of Immortals](decisions.md#yunchuan-atlas) (`DEC-166`), [Hollow Sun](decisions.md#the-vermillion-deep) (`DEC-168`), [visual fidelity](visual-fidelity.md) Stages A–C | No locked packaged current visual baseline yet (`L_ShuangjinCrossings` Stages A–B open, Stage C deferred; legacy `v0.2.20` and Home Valley kept off the cook list as controls) |
| **Cities & districts** | [City life contract](city-life-contract.md), Shuangjin Study 02 ([design](atlas/cities/shuangjin/README.md), [review route](atlas/cities/shuangjin/review.md)), [20 area](atlas/area-studies/README.md#selected-directions) and [micro-life](atlas/micro-life/README.md) studies, [Lantern Ward](atlas/cities/lantern-ward/README.md) and [Danyang](atlas/cities/danyang/README.md) | No locked district craft benchmark yet ([district exceptions](reviews/district-exceptions.json)); Shuangjin `L_ShuangjinCrossings` built across six districts with open visual acceptance; the other 20 destinations are unbuilt |
| **Hero movement** | [Movement baseline](movement-baseline.md) (PBZ response and weight plus Murim rules; proposed) | `v0.3.0` on-foot Hua Yan ([DEC-173](decisions.md#playable-hero) trial, editor-verified, unpacked; [current baseline](movement-baseline.md#current-baseline)); `v0.5.0` *qinggong* and `v0.6.0` combat unbuilt |
| **Hero camera** | [Camera baseline](camera-baseline.md) (PBZ framing plus Murim control, room and comfort rules; proposed) | `v0.3.0` shoulder camera ([DEC-173](decisions.md#playable-hero) trial, editor-verified, unpacked; [current baseline](camera-baseline.md#current-baseline)); `v0.5.0` roofs, boats and mounts and `v0.6.0` lock-on unbuilt |
| **Flight & *qinggong*** | [Flight baseline](flight-baseline.md) (proposed) and [flight look and feel](flight-feel.md) (direction approved in [DEC-170](decisions.md#flight-feel), numbers on trial) | None in-engine yet ([current baseline](flight-baseline.md#current-baseline); offline roof survey and browser sketch only) |
| **Cultivation** | [Three paths, Dao comprehension and ascension charter](cultivation-baseline.md) and [six modular system guides](cultivation/README.md) (approved P2-2 target in [DEC-178](decisions.md#cultivation-baseline) & [DEC-179](decisions.md#cultivation-systems-expansion), numbers on trial) | None locked. The [three paths](specs/p2-2-cultivation-paths.md) are implemented in code (Lotus Guard HUD, unpacked). Methods, Daos, techniques and everything else are unbuilt, and further code is paused after PR #129 until Phase 1 ships |
| **NPC behaviour** | [NPC baseline](npc-baseline.md) (proposed routines, reactions, memory, harm and law) | No locked current baseline. [24 residents](npc-baseline.md#current-baseline) have editor-verified attention and walking on request, unpacked. [DEC-180](decisions.md#character-direction) covers the standing cast only. The [east terrace](specs/v0.4.0.md#one-live-lane) runs five daily routes, including three permanent copies. Crowds remain unbuilt. |

### Phantom Blade Zero target references

| [Low sun · open country](references/visual-fidelity/field.webp) | [Rain street · shelter](references/visual-fidelity/street.webp) |
|---|---|
| ![Traveller among backlit grasses and distant ridges](references/visual-fidelity/field.webp) | ![Dark eaves and lanterns framing a pale ridge](references/visual-fidelity/street.webp) |
| Goldrice · backlight, wind and a distant landmark | Shuangjin · wet stone, an open sky gap and a warm doorway |

Both screenshots are from *Phantom Blade Zero* by S-GAME. Use them for visual reference only. Keep them out of game content.

The proposal [Where the light falls](proposals/phantom-blade-zero.md) compares these references with Murim concepts and archived game views. The [illustrated PDF](../output/pdf/Murim-Visual-Proposal.pdf) includes the proposed Shuangjin lighting study and Goldrice field test.

## Cities

[City designs](atlas/cities/README.md) hold local maps, architecture, images, data and camera routes. Start at the two crossings in [Shuangjin](atlas/cities/shuangjin/README.md), take the passenger boat to [Lantern Ward](atlas/cities/lantern-ward/README.md) or follow the grain trade inland to [Danyang](atlas/cities/danyang/README.md). The [v0.2.21-claude spec](specs/v0.2.21.md) describes the rebuilt port and its outstanding checks, and the [v0.2.22 spec](specs/v0.2.22.md) tracks the follow-up atmosphere, surface and lighting studies.

## Shared rules and evidence

- [Standing rules and decisions](decisions.md) cover approvals, release checks and art ownership. [City life](city-life-contract.md) covers surveyed streets, activity, rooms and independent review.
- [Versioned specifications](specs/) define each release. Use the matching product and technical files when reproducing a build. Older camera, art and performance targets apply only to their historical context.
- [Pull request validation](decisions.md#pull-request-validation) explains how a PR is checked, repaired and merged. The [quality gates guide](../quality-gates/README.md#release-pipeline) has the details. The [nightly verification](decisions.md#nightly-verification) audits each day's work on `main`.
- [Windows build and packaging guide](windows-build.md) documents Win64 build flags, mirror sync profiles, cache receipts, and debug-symbol environment overrides.
- [Reviews](reviews/) contain test evidence. Track unresolved work in [district exceptions](reviews/district-exceptions.json) and [technical debt](tech-debt.md). Record asset rights in the [art ledger](../ArtSource/ART_README.md).
