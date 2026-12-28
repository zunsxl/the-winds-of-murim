# Shuangjin residents and Hua Yan, second pass

> **Work in progress, 27 December 2026.** All 25 models are here at the owner's request, finished or not. **9 of the 24 residents are accepted, 15 are unfinished.** None is in the game, none of these builds has been tested in Unreal, no independent reviewer has seen them, and open owner-only exceptions remain unwaived ([Not approved yet](#not-approved-yet)). The [first pass](../Shuangjin/README.md) stays the **pinned current baseline** comparison cast ([target and current baselines](../../../docs/decisions.md#target-and-current-baselines)); the 9 accepted residents here supply the evidence for the [raised floor](../../../docs/character-model-standard.md#raised-floor) added to the current baseline on 27 December 2026.

![All 24 residents, front](previews/cast.webp)

The same residents and Hua Yan, better built: new skirts, coats, aprons, sashes and armour, hair cards, eyes and mouths that move, hands that hold, and a stance per trade. The [character baseline](../../../docs/character-baseline.md) holds the *Phantom Blade Zero* **target baseline** and measures the gap these builds still have to close.

## State of every person

**Accepted** means that every measured check of the team passed and the coordinator accepted the pictures. It is no approval under the [character model minimum](../../../docs/character-model-standard.md).

| No. | Person | Key | State | Known faults of this build |
|---|---|---|---|---|
| 01 | Freight porter | `Porter` | Unfinished | A spot of linen colour on the skin of the chest, left. Skin colour on the left shoe |
| 02 | Lighter pilot | `Pilot` | Unfinished | Part of the red sash lies over the straw in front. With raised arms a strip of old cloth shows in the right armpit |
| 03 | Shipwright | `Shipwright` | **Accepted** | None known |
| 04 | Den runner | `Runner` | Unfinished | A loose piece of fringe behind the hip, mantle through the right sleeve, the neckband ends on bare skin, a notch under the belt. **Repaired in the settings, not built yet** |
| 05 | Tea factor | `TeaFactor` | **Accepted** | In long strides a leg shows through the skirt |
| 06 | Fish seller | `FishSeller` | **Accepted** | In long strides the legs show through the apron |
| 07 | Skein dyer | `Dyer` | Unfinished | A small notch in the painted edge of the inner collar. **Repaired in the maps, not built yet** |
| 08 | Dumpling cook | `Cook` | **Accepted** | In long strides a little leg shows |
| 09 | Scales inspector | `Inspector` | **Accepted** | Painted patch with a hard edge under the nose. The leg stands in the open front slit in two steps |
| 10 | Customs scribe | `Scribe` | Unfinished | None known. The pictures of this build still need the close look |
| 11 | Yamen constable | `Constable` | **Accepted** | None known |
| 12 | Guild broker | `Broker` | Unfinished | Brown lining shows through the left sleeve in two places. The sleeves bulge over the trim of both arm bands |
| 13 | Teahouse host | `TeaHost` | Unfinished | A scrap of old cord, 1 cm, beside the towel at the left hip. **Repaired in the settings, not built yet** |
| 14 | Lantern maker | `LanternMaker` | Unfinished | The inside of the raised left sleeve is painted as skin |
| 15 | Martial instructor | `Instructor` | **Accepted** | None known |
| 16 | Caravan escort | `Escort` | Unfinished | **Fails one check:** the left thumb stops 2.6 mm above the pommel. The left elbow comes through the back of the mantle, old scarf shows at the neck, a bit of the coat shows under the belt |
| 17 | Orchard grower | `Orchard` | Unfinished | Skin colour inside the light collar |
| 18 | Weaver | `Weaver` | **Accepted** | In long strides the legs show through the skirt |
| 19 | Pot mender | `Mender` | Unfinished | The apron comes through the left sash end. A tip of the jacket skirt stands over the sash |
| 20 | Water carrier | `WaterCarrier` | Unfinished | Skin colour inside the shirt opening. **Repaired in the maps, not built yet** |
| 21 | Offering florist | `Florist` | Unfinished | **Fails the hair check:** two roots of the braid stand 1.1 and 1.3 mm off the skin (allowed: under 1 mm). **Repaired in the settings, not built yet** |
| 22 | Temple attendant | `Attendant` | Unfinished | The hanging sleeves cut through both arm bands, pale scraps at the tip of the right sleeve, a hard painted patch under the nose |
| 23 | Signal keeper | `SignalKeeper` | Unfinished | The leather cord runs through the rolled collar. **Repaired in the settings, not built yet**. Skin colour on the cape collar |
| 24 | Headland watchman | `Watchman` | **Accepted** | The leg stands in the open front slit in one step. In a long stride some of the coat lies over the lowest scales |
| 25 | Hua Yan | `HuaYan` | Built, reviews open | An older build showed dark spots at the inner eye corners in Unreal when her head turns. The cause is unknown, and this build has not been opened there |

![Faces of all 24 residents](previews/faces.webp)

## Not approved yet

These builds go past limits that only the owner can waive.

- **Hair roots** lie up to 8 mm under the skin (allowed: 1 mm). None of the accepted nine goes deeper than 6.0 mm.
- **Extra joints:** 91 to 106 instead of 89, for hanging cloth and cords.
- **Hair shading** of our own instead of the engine's hair model.
- **Hua Yan's locked outfit** stretches more than allowed in the crouch and the reach, and her left sandal stands 1.9 mm off the ground. Both come from the approved source.
- **Legs that show** in long strides, and the open slits of 09, 16 and 24 in the walk.

## Files

Names follow `SK_SJ2_<No.>_<Key>`. Fetch them with Git LFS, about 8 GB in all. `git lfs pull --include "*SJ2_24*"` gets one person.

| Place | Content |
|---|---|
| [`rig/`](rig/) | One packed Blender 5.2 file per person |
| [`checks/`](checks/) | The report of every measured check, with the SHA-256 of the files it measured |
| [`seen.json`](seen.json) | How much leg shows through the clothes, per pose and direction |
| [`Staging/…/ShuangjinR2`](../../../Staging/Characters/ShuangjinR2/) | `GLB`, `FBX`, `LOD1`, `LOD2`, `Clips` and `Textures` |
| [Tools](../../../tools/dcc/shuangjin_r2/README.md) | The scripts and the settings of every person |

- The clips are test clips: standing, walking, raising the arms. The watchman and Hua Yan also have a short acting clip.
- The settings under `tools/` are newer than some models, because repairs marked "not built yet" are already in them.
- 05, 07, 10, 16, 17, 18, 21 and 23 were built before the hair step had a fixed order. Building them again can cut skin and cloth differently at single places.
- In Hua Yan's `.blend` only leftover folder names were wiped after the checks. Her report carries the new hash.

## Rights

The models derive from the first pass. The owner confirmed the Tripo rights for these 24 residents and Hua Yan on 26 December 2026, as [recorded there](../Shuangjin/README.md#provenance-and-scope). This pass made no new Tripo request and used no outside download. The new geometry and textures were made in this project. *Phantom Blade Zero* frames were studied for finish only, and none is in the repository.
