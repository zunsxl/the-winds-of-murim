# The Winds of Murim and Phantom Blade Zero

**24 December 2026 · Research for [the world direction](../../art-direction.md) and [new Shuangjin plan](../../cities/shuangjin/README.md)**

[Compare the game captures and new concepts](index.html). Switch to grayscale to judge silhouettes and the path through each frame.

The largest difference is how much of a place the player can see at once. In the archived port, a single look down a street can explain the whole block. Both supplied views withhold something. The field shows a destination without showing how to reach it. The street shows a safe patch of ground without revealing what is around the bend. Both invite the next step.

## What the reference contributes

- In [S-GAME founder Soulframe Liang’s account of worldbuilding](https://blog.playstation.com/2023/05/24/phantom-blade-zero-a-new-beginning-in-a-long-journey/), the team describes a semi-open structure of deliberately composed maps and a dark setting that makes individual acts of humanity stand out. The studio combines martial fiction, machinery and occult elements. For Yunchuan, apply that concentration of attention to a walk between destinations. Keep the seamless world and use a lit kitchen, a waiting porter or a dry seat to show human warmth.
- In [Alan Wen’s hands-on and interview with Liang](https://store.epicgames.com/news/phantom-blade-zero-interview-hands-on-soulslike), scars on cliffs and visible objects that cannot yet be reached hint at possible actions. Liang describes giving the player a sense of direction while preserving discovery. In Shuangjin, let tide marks lead to steps and a repaired ridge lead to a higher route. Make each clue correspond to a real path.
- [S-GAME’s description of the game](https://store.steampowered.com/app/4115450/Phantom_Blade_Zero/) follows a specific warrior under a time limit. Murim’s [vision](../../vision.md) gives a martial artist an open-ended life across 21 locations and a climb through cultivation realms. A street has to work after the dramatic encounter, when the player comes back to deliver goods, practise, or simply get home. Preserve everyday life, original factions and the celestial ascent.

### Reading the two supplied frames

The following observations are from the owner’s images. They describe visible relationships, with no assumptions about engine settings, lens metadata or map dimensions.

| Frame | Near | Middle | Far | Translation |
|---|---|---|---|---|
| Low sun · `1a1b0f395e056-screenshoturl_t815.960.webp` | Dark traveller to the left, individual stalks across the bottom | A low horizontal band of grass, bright water and a small isolated roof | One vertical silhouette on the right against progressively lighter ridges | Use the opening beyond a sluice in [Goldrice](goldrice-wind.png). Keep the crossing legible at ground height, the landmark small and the sky broad. |
| Rain street · `pbz5.jpg.webp` | Dark figure, broken flagstone edges and small puddles | Asymmetric eaves around an empty lane, points of warm red on one side | A pale gap in the roofs and mountains fading into cloud | Use the [Martial Hall approach](../../cities/shuangjin/images/shuangjin-rain.png). Keep the floor available for movement, put colour at the occupied edge and let the way out turn behind plaster. |

The field is as important as the street. A permanent blue-grey grade would lose the low sun. Permanent downpours would erase the difference between exposed and sheltered places. Use changing wind, sky, wetness and building section to create the range.

## What is actually in Murim

The checkout at `5241623cf` reports [v0.2.20](../../../VERSION). [Engine configuration](../../../Config/DefaultEngine.ini) selects Shuangjin. [Game mode](../../../Source/MurimGame/Private/Core/MurimGameMode.cpp) sets up the inspection camera. The [roadmap](../../scope.md) places the visible protagonist and shoulder movement in a later milestone. The two tracked maps are Shuangjin and Home Valley. The atlas describes future geography. Goldrice in the illustration is a design target.

The [city tables](../../../Content/Data/) and [placement pages](../../../Staging/City/) match the [v0.2.20 progress ledger](../../../ArtSource/Shuangjin/CITY_PROGRESS.md). Counts below exclude five open-air lots from standing buildings. For each district, count modular and landmark rows in `SJ_Lots`, filter open fronts by `apertureKind = OpenStorefront`, count the rows in every `SJ_Spaces` and `SJ_Stalls` page, and sum the numbered `Placement_Dn_*.json` pages without their index.

| District | Standing buildings | Open fronts | Rooms | Stalls | Placements |
|---|---:|---:|---:|---:|---:|
| Wharves | 71 | 34 | 126 | 46 | 2,710 |
| Market | 105 | 62 | 200 | 112 | 4,330 |
| Customs | 65 | 20 | 130 | 32 | 3,151 |
| Lantern Street | 72 | 41 | 143 | 52 | 3,237 |
| Terraces | 112 | 15 | 208 | 28 | 3,183 |
| Headland | 38 | 14 | 70 | 20 | 1,452 |
| **Total** | **463** | **186** | **877** | **290** | **18,063** |

The market and Lantern Street both open more than half their buildings onto the street. Use that similarity to distinguish them by the direction of activity. Market stalls face goods arriving from water. Teahouse galleries face the practice yard. A doorway count cannot make that distinction.

### What the captures show

These Shuangjin views come from **v0.2.15**. They predate the later district work. Home Valley uses the earlier high camera. These are visual comparisons, with no claim that a particular flaw persists in a fresh v0.2.20 build.

| Game evidence | What to keep | What the new design changes |
|---|---|---|
| [Wharf at dawn](../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-08-dawn.jpg) | An unmistakable sail edge, silver water and cool paving | The bare quay runs straight into the distance. Split the water around a low island. Frame the first skiff passage under an arch in the [arrival study](../../cities/shuangjin/images/shuangjin-arrival.png). |
| [Lantern Street at dusk](../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-08-dusk-lantern-street.jpg) | Lattice light and a clear route | Repeated bright rows send the eye to the last garland. Break the long axis. Group light around the entrance and let a yard open beyond shadow. |
| [Canal in rain](../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-09-rain.jpg) and [sheltered threshold](../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-19-rain-threshold-dry.jpg) | Wet pavement ends at a dry floor | Broad white streaks compete with the far bank. Show most of the rain in eave runoff, ripples and broken reflections. Separate the near dark roof from distant haze. |
| [Guild approach](../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-03-d3-guild.jpg) | Formal roof, measured bays, broad steps | The frontal approach hides the work. Cross the queue obliquely, see the scale, then discover the council court behind it. |
| [Home Valley at dusk, v0.1.5](../../../tests/playtest/baselines/v0.1.5/PT-08-dusk.png) | The river leads to the cut between hills | Test the shape again at foot height. Put seed heads near the lens and preserve a strip of water through the intervening bank. |

The [time and weather subsystem](../../../Source/MurimGame/Private/Core/MurimTimeWeatherSubsystem.cpp) already blends sun, sky, fog, exposure, seasonal tint and wetness. First test silhouettes and the dry route in flat daylight. Next compare sheltered and exposed materials under the same weather. Tune the lighting only once both views work. Keep [open district findings](../../reviews/district-exceptions.json) separate from any future assessment of the replacement.

[Concept provenance and prompts](prompts.md) · [Shuangjin craft studies](../../cities/shuangjin/studies/index.html)
