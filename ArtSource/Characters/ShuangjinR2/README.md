# Shuangjin residents and Hua Yan, second pass

> **Work in progress, paused on 27 December 2026.** All 25 models are here, finished or not. **12 of the 24 residents are accepted, 12 are unfinished.** The three accepted last (01, 12, 20) each passed two independent blind reviews in Blender, the first nine none. 07 passed both reviews too and has one small point open. None is in the game and none of these builds has been tested in Unreal. The [first pass](../Shuangjin/README.md) stays the reference.

**Taking over? Start with the [hand-off](HANDOFF.md).**

![All 24 residents, front](previews/cast.webp)

This picture is older than the eight models below, which were built again in the refinement of 27 December. Upper row before it, lower row now:

![Eight residents before and after the refinement](previews/refined.webp)

The same residents and Hua Yan, better built: new skirts, coats, aprons, sashes and armour, hair cards, eyes and mouths that move, hands that hold, and a stance per trade. The [character baseline](../../../docs/character-baseline.md) says how good the finished ones are and what they still lack.

## State of every person

**Accepted** means that every measured check of the team passed and the coordinator accepted the pictures. For 01, 12 and 20 it also means that two reviewers, each new and without sight of any other verdict, found no serious fault. It is no approval under the [character model minimum](../../../docs/character-model-standard.md).

**New model** marks the eight that were built again on 27 December. For the others the model is the one from before, and "in the settings" means that repairs exist but no model has them yet.

| No. | Person | Key | State | Known faults of this build |
|---|---|---|---|---|
| 01 | Freight porter | `Porter` | **Accepted**, new model | None serious. One closed and one open shoe. In the test twist of the load rope, which no clip uses, the rope opens |
| 02 | Lighter pilot | `Pilot` | Unfinished, new model | The wooden rope spike at the sash hangs from nothing: failed by both reviewers. Small: kinked straws at the right sleeve, a ragged colour edge on the left sandal. **Repaired in the settings, not built yet** |
| 03 | Shipwright | `Shipwright` | **Accepted** | None known |
| 04 | Den runner | `Runner` | Unfinished | A loose piece of fringe behind the hip, mantle through the right sleeve, the neckband ends on bare skin, a notch under the belt. The settings are far ahead, but the right hand is still an empty ring there |
| 05 | Tea factor | `TeaFactor` | **Accepted** | In long strides a leg shows through the skirt |
| 06 | Fish seller | `FishSeller` | **Accepted** | In long strides the legs show through the apron |
| 07 | Skein dyer | `Dyer` | Unfinished, new model. **Passed two blind reviews** | The yarn skeins on the back are loops with visible corners, one reviewer sees them at 2 m. In long strides some leg shows through the skirt |
| 08 | Dumpling cook | `Cook` | **Accepted** | In long strides a little leg shows |
| 09 | Scales inspector | `Inspector` | **Accepted** | Painted patch with a hard edge under the nose. The leg stands in the open front slit in two steps |
| 10 | Customs scribe | `Scribe` | Unfinished | None listed for this older build. The settings hold a better one that still fails: the left calf comes through the skirt in one walk step |
| 11 | Yamen constable | `Constable` | **Accepted** | None known |
| 12 | Guild broker | `Broker` | **Accepted**, new model | None serious. Small: the left sleeve bulges over its border, a band stands off the right sleeve. In long strides a leg shows |
| 13 | Teahouse host | `TeaHost` | Unfinished, new model | A ragged strip of skin colour on the rim of the inner collar, beside the face: failed by both reviewers. **Repaired in the settings, not built yet**, together with the skirt behind the heel |
| 14 | Lantern maker | `LanternMaker` | Unfinished | The inside of the raised left sleeve is painted as skin. **Much repaired in the settings, not built yet**: right shoulder, left cuff, tool pouch |
| 15 | Martial instructor | `Instructor` | **Accepted** | None known |
| 16 | Caravan escort | `Escort` | Unfinished, new model | A slot 6 cm wide stands open at the back of the under-skirt, and a small dark hole in the front slit: failed by both reviewers. **Repaired in the settings, not built yet.** The leg stands in the open front slit in the walk (983 mm², limit 300) |
| 17 | Orchard grower | `Orchard` | Unfinished | Skin colour inside the light collar. In the settings: a new collar that is still broken at the nape, and the right carrying rope off the shoulder |
| 18 | Weaver | `Weaver` | **Accepted** | In long strides the legs show through the skirt |
| 19 | Pot mender | `Mender` | Unfinished, new model | A scrap of strap colour on the left toes, **repaired in the settings, not built yet**. The tool case leans off the apron. This build has seen no reviewer |
| 20 | Water carrier | `WaterCarrier` | **Accepted**, new model | None serious. Two crumbs of cloth colour on the neck, old sculpted cords on the front of the left shoulder |
| 21 | Offering florist | `Florist` | Unfinished | **Fails the hair check:** two roots of the braid stand 1.1 and 1.3 mm off the skin (allowed: under 1 mm). **Repaired in the settings, not built yet** |
| 22 | Temple attendant | `Attendant` | Unfinished | The hanging sleeves cut through both arm bands, pale scraps at the tip of the right sleeve, a hard painted patch under the nose. All cured in the settings, but there both calves come through the under-skirt in the walk and a dark tuft of hair stands off the neck |
| 23 | Signal keeper | `SignalKeeper` | Unfinished | The leather cord runs through the rolled collar. Skin colour on the cape collar. **Repaired in the settings, not built yet** |
| 24 | Headland watchman | `Watchman` | **Accepted** | The leg stands in the open front slit in one step. In a long stride some of the coat lies over the lowest scales |
| 25 | Hua Yan | `HuaYan` | Built, reviews open | An older build showed dark spots at the inner eye corners in Unreal when her head turns. The cause is unknown, and this build has not been opened there |

![Faces of all 24 residents](previews/faces.webp)

## Not approved yet

These builds go past limits that only the owner can waive.

- **Hair roots** lie up to 8 mm under the skin (allowed: 1 mm). None of the first nine goes deeper than 6.0 mm. The eight new models keep the limit, at most 0.93 mm.
- **Extra joints:** 91 to 106 instead of 89, for hanging cloth and cords.
- **Hair shading** of our own instead of the engine's hair model.
- **Hua Yan's locked outfit** stretches more than allowed in the crouch and the reach, and her left sandal stands 1.9 mm off the ground. Both come from the approved source.
- **Legs that show** in long strides (among the new models 12 with 1,834 mm², 07 with 916 and 20 with 619), and the open slits of 09, 16 and 24 in the walk. The slit of 16 stays as cut by the coordinator's decision. The owner has not approved it by name.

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
- The settings under `tools/` are newer than the models of 02, 04, 10, 13, 14, 16, 17, 19, 21, 22 and 23. Those of 01, 07, 12 and 20 match their models.
- Cloth settles a little differently on another computer. To prove a rebuild equal, build on the computer that built the model. The [hand-off](HANDOFF.md#before-a-delivery) lists which one that was.
- 05, 10, 17, 18, 21 and 23 were built before the hair step had a fixed order. Building them again can cut skin and cloth differently at single places.
- In Hua Yan's `.blend` only leftover folder names were wiped after the checks. Her report carries the new hash.

## Rights

The models derive from the first pass. The owner confirmed the Tripo rights for these 24 residents and Hua Yan on 26 December 2026, as [recorded there](../Shuangjin/README.md#provenance-and-scope). This pass made no new Tripo request and used no outside download. The new geometry and textures were made in this project. *Phantom Blade Zero* frames were studied for finish only, and none is in the repository.
