# Shuangjin residents and Hua Yan, second pass

> **Work in progress.** These 24 residents and Hua Yan are a separate art study. The [first pass](../Shuangjin/README.md) remains the pinned comparison cast. The nine residents accepted on 27 December supply the [raised floor](../../../docs/character-model-standard.md#raised-floor) of the current baseline. The [character baseline](../../../docs/character-baseline.md) measures the gap to the *Phantom Blade Zero* target. [Open approvals](#not-approved-yet) stay open.

The [hand-off](HANDOFF.md) records each build and the scope of its reviews.

![All 24 residents, front](previews/cast.webp)

The eight pairs below document the first refinement on 27 December, with each earlier model above its revision.

![Eight residents before and after the first refinement](previews/refined.webp)

The study covers clothing, hair, eyes, mouths, hands and work poses. The models remain outside the game.

## State of every person

**Reviewed** means the packed model passed technical checks and two independent Blender readings at ordinary viewing distance in the 28 December round. Earlier acceptance refers to the team’s 27 December record. Open production requirements remain in the [character model standard](../../../docs/character-model-standard.md).

![Four reviewed models in the previous pose, revised pose and at rest](previews/face-study.webp)

[All 25 face readings and matched Unreal evidence](FACES.md) · [Rebuild queue](HANDOFF.md)

| No. | Person | Key | State | Known faults of this build |
|---|---|---|---|---|
| 01 | Freight porter | `Porter` | Accepted on 27 December | None serious. One closed and one open shoe. In the test twist of the load rope, which no clip uses, the rope opens |
| 02 | Lighter pilot | `Pilot` | Previous delivery, settings ahead | The wooden rope spike at the sash hangs from nothing: failed by both reviewers. Small: kinked straws at the right sleeve, a ragged colour edge on the left sandal. **Repaired in the settings, not built yet** |
| 03 | Shipwright | `Shipwright` | Previous delivery, settings ahead | None known |
| 04 | Den runner | `Runner` | Previous delivery, settings ahead | A loose piece of fringe behind the hip, mantle through the right sleeve, the neckband ends on bare skin, a notch under the belt. The settings are far ahead, but the right hand is still an empty ring there |
| 05 | Tea factor | `TeaFactor` | Previous delivery, settings ahead | In long strides a leg shows through the skirt |
| 06 | Fish seller | `FishSeller` | Previous delivery, settings ahead | In long strides the legs show through the apron |
| 07 | Skein dyer | `Dyer` | **Reviewed** | Rounded hanks and separated paddles. Close up, the bindings pinch and the fingers compress the silk. The long stride exposes trousers |
| 08 | Dumpling cook | `Cook` | Previous delivery, settings ahead | In long strides a little leg shows |
| 09 | Scales inspector | `Inspector` | Previous delivery, settings ahead | Painted patch with a hard edge under the nose. The leg stands in the open front slit in two steps |
| 10 | Customs scribe | `Scribe` | **Reviewed** | The calf clears the coat on all six steps. A stiff shoulder, limited pleat motion and a narrow painted band inside the left collar remain |
| 11 | Yamen constable | `Constable` | Previous delivery, settings ahead | None known |
| 12 | Guild broker | `Broker` | Accepted on 27 December | None serious. Small: the left sleeve bulges over its border, a band stands off the right sleeve. In long strides a leg shows |
| 13 | Teahouse host | `TeaHost` | **Reviewed** | Balanced eyelids and gaze, repaired collar and hem, thumbs on the rim and fingers underneath. Close up, the left cuff puckers and temple locks look too even |
| 14 | Lantern maker | `LanternMaker` | **Reviewed** | Restored brow coverage, repaired shoulder and cuff and seated the tool pouch. A wrist mark and blunt knot roots remain up close. Long right stride exposes trousers |
| 15 | Martial instructor | `Instructor` | Previous delivery, settings ahead | None known |
| 16 | Caravan escort | `Escort` | Previous delivery, settings ahead | A slot 6 cm wide stands open at the back of the under-skirt, and a small dark hole in the front slit: failed by both reviewers. **Repaired in the settings, not built yet.** The leg stands in the open front slit in the walk (983 mm², limit 300) |
| 17 | Orchard grower | `Orchard` | Previous delivery, settings ahead | Skin colour inside the light collar. In the settings: a new collar that is still broken at the nape, and the right carrying rope off the shoulder |
| 18 | Weaver | `Weaver` | Previous delivery, settings ahead | In long strides the legs show through the skirt |
| 19 | Pot mender | `Mender` | Previous delivery, settings ahead | A scrap of strap colour on the left toes, **repaired in the settings, not built yet**. The tool case leans off the apron. This build has seen no reviewer |
| 20 | Water carrier | `WaterCarrier` | Previous delivery, settings ahead | None serious. Two crumbs of cloth colour on the neck, old sculpted cords on the front of the left shoulder |
| 21 | Offering florist | `Florist` | Previous delivery, settings ahead | **Fails the hair check:** two roots of the braid stand 1.1 and 1.3 mm off the skin (allowed: under 1 mm). **Repaired in the settings, not built yet** |
| 22 | Temple attendant | `Attendant` | Previous delivery, settings ahead | The hanging sleeves cut through both arm bands, pale scraps at the tip of the right sleeve, a hard painted patch under the nose. All cured in the settings, but there both calves come through the under-skirt in the walk and a dark tuft of hair stands off the neck |
| 23 | Signal keeper | `SignalKeeper` | Previous delivery, settings ahead | The leather cord runs through the rolled collar. Skin colour on the cape collar. **Repaired in the settings, not built yet** |
| 24 | Headland watchman | `Watchman` | Previous delivery, settings ahead | The leg stands in the open front slit in one step. In a long stride some of the coat lies over the lowest scales |
| 25 | Hua Yan | `HuaYan` | Built, reviews open | An older build showed dark spots at the inner eye corners in Unreal when her head turns. The cause is unknown, and this build has not been opened there |

Earlier cast study, before the 28 December changes

![Faces of all 24 residents](previews/faces.webp)

## Not approved yet

These builds go past limits that only the owner can waive.

- **Hair roots** must stay under 1 mm on both sides of the body. The four reviewed revisions meet this limit. Other deliveries include deeper roots, including Hua Yan’s separate hair cards.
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
- The [hand-off](HANDOFF.md) distinguishes settings ahead of their packed models from reviewed deliveries.
- Cloth settles a little differently on another computer. To prove a rebuild equal, build on the computer that built the model. See the [delivery checks](HANDOFF.md#before-a-delivery) for how to verify the rebuild.
- Some earlier builds predate the fixed order of hair operations. Rebuilding them can shift individual skin and cloth cuts.
- In Hua Yan's `.blend` only leftover folder names were wiped after the checks. Her report carries the new hash.

## Rights

The models derive from the first pass. The owner confirmed the Tripo rights for these 24 residents and Hua Yan on 26 December 2026, as [recorded there](../Shuangjin/README.md#provenance-and-scope). This pass made no new Tripo request and used no outside download. The new geometry and textures were made in this project. *Phantom Blade Zero* frames were studied for finish only, and none is in the repository.
