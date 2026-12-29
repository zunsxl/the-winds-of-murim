# The Winds of Murim · Roadmap

[Vision](vision.md) · [City designs](atlas/cities/README.md) · [Release rules](decisions.md#standing-rules)

## Current build

[VERSION](../VERSION) identifies the build (`0.3.0`). Shuangjin (`L_ShuangjinCrossings`), rebuilt on the [two-crossing city](specs/v0.2.21.md) plan in `v0.2.21-claude`, is the active city map. Final art, packaged evidence and visual acceptance remain open, so no packaged visual [current baseline](decisions.md#target-and-current-baselines) is locked yet. Legacy `v0.2.20` and Home Valley stay in the project off the cook list as earlier controls, while the [world atlas](references/Yunchuan-Map.png) shows the eastern foothills as woodland with a river running toward Reedmere. On top of that city, [v0.3.0](specs/v0.3.0.md) adds playable Hua Yan on foot with a shoulder camera as the current editor-verified working baseline (unpacked; visual acceptance and open questions remain open under [DEC-173](decisions.md#playable-hero)). The bounded free inspection camera stays available on F9 in development builds. See the [city progress record](../ArtSource/Shuangjin/CITY_PROGRESS.md).

## Phase 1: Shuangjin Living-City Blueprint

Prove one city before expanding across the continent. The [two-crossing design](atlas/cities/shuangjin/README.md) is built as `L_ShuangjinCrossings` (with streamed `L_ShuangjinCrossings_Detail`) in `v0.2.21-claude`, iterated through the [v0.2.22](specs/v0.2.22.md) atmosphere, surface and lighting studies, and awaits post-remediation visual acceptance under [PROC-004](decisions.md#standing-rules) and [DEC-167](decisions.md#visual-production-contract). Judge the [south crossing, court and room](atlas/cities/shuangjin/architecture.md#02a--south-crossing-to-the-practice-yard) first. Preserve the v0.2.20 map, tests and [open findings](reviews/v0.2.21-claude/finding-map.md).

The following milestones are tentative and sequential. [DEC-175](decisions.md#roadmap-order) sets the order of v0.4.0 and v0.5.0. Confirm scope in the [versioned specs](specs/) before implementation.

| Milestone | Player experience |
|---|---|
| v0.3.0 | Control the default hero on foot with a third-person shoulder camera. |
| v0.4.0 | Follow crowds and daily routines through streets and interiors. See the proposed [NPC baseline](npc-baseline.md). |
| v0.5.0 | Cross roofs with *qinggong*, ride mounts and pilot boats. |
| v0.6.0 | Fight grounded duels and martial encounters across the city. |
| v0.7.0 | Take jobs, earn faction standing and face both law enforcement and vendettas. Trial sect ranks. |

## Phase 2 · Regional expansion and ascent

These are planning slots. Their order can change once the city systems work together.

| Slot | Goal | Depends on |
|---|---|---|
| P2-1 | Connect Shuangjin, Lantern Ward and the eastern foothills. Keep open water between the ports. | Phase 1 |
| P2-2 | Introduce cultivation realms, tribulations and sword flight. | Phase 1 |
| P2-3 | Open Danyang and the central heartland. | P2-1 |
| P2-4 | Reach the outer biomes and four sect seats. | P2-1 / P2-3 |
| P2-5 | Ascend to the Radiant Celestial Courts above Rime Peak and explore the [Garden of Immortals](art-direction.md#garden-of-immortals). | P2-2 |
| P2-6 | Create a character and choose a martial origin. | Phase 1 |

The [three cultivation paths](specs/p2-2-cultivation-paths.md) of P2-2 and [their methods](specs/p2-2-cultivation-methods.md) are implemented in code ahead of their slot under [DEC-177](decisions.md#cultivation-paths) and [DEC-180](decisions.md#cultivation-methods). The Lotus Guard HUD shows health and trained reserves. The work has no version number. The rest of P2-2 and the order of this roadmap are unchanged.

## Deferred work

Audio and dialogue production await scoping. Revisit owned enterprises and a player stronghold after the core city systems are playable. Both phases remain single-player. See [scope boundaries](vision.md#out-of-scope--deferred).
