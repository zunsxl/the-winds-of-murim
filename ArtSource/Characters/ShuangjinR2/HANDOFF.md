# Shuangjin refinement hand-off

## 28 December 2026 ? draft checkpoint

Four revised residents are packed in this round. **07, 10, 13 and 14** passed two independent Blender reviews each. The earlier round accepted 01, 12 and 20. This leaves **eight of the original fifteen** awaiting acceptance. No production approval or waiver changed. Keep this study separate from the pinned first pass and the game.

Read the [face review and Unreal comparison](FACES.md) alongside the [delivery table](README.md#state-of-every-person). The following changes are in source only. The previous exported models remain in the repository until the corresponding builds pass the same checks and two new independent readings.

| Resident | Work to verify next |
|---|---|
| 02 Pilot | Rebuilt jaw, side locks, coil weights and sash tails. Inspect the cheek seam, both temples, the coil in rear views and sash clearance on steps 2 and 6. |
| 04 Runner | Verify the dispatch, right hand, mantle and side lock under the ear together. |
| 16 Escort | The trial closed the rear gap and measured zero leg exposure. A cheek pinch, closed-lid highlights and split scarf tails still need a clean review. Rebuild the latest cheek and lid settings. |
| 17 Grower | The trial buried half the chest tie. Recheck the new arc against both shoulder ropes and the extended cuff in all six steps. Inspect the closed lids and preserve the uneven open smile. |
| 19 Mender | Recheck the leaning tool case, feet, lip lining and fitted whisker roots. |
| 21 Florist | Verify braid attachments and the temple and neck edges. |
| 22 Attendant | The trial cleared the calves and reseated its roots. Inspect neck locks, moustache, collar and sleeves before accepting. |
| 23 Signal keeper | Check the cape collar, sash top, ear and skin tone from both sides. |

The first nine (03, 05, 06, 08, 09, 11, 15, 18 and 24) have new settings for review. Rebuild those files before claiming that their delivered roots, coat openings or faces are repaired. Water carrier 20 has additional shoulder and knot work in source. Heroine 25 remains the prior study. Her outfit, jewellery, hair ornaments and sandals stay locked.

The four new deliveries use the same packed rigs as the two-reader comparisons. Each reduced FBX was checked again after correcting invalid corner normals. Poses and level measurements were compared with those before the normal repair. Long strides, overhead reaches, helper joints and production lighting remain open as described below and in the current table. Never subtract an unapproved slit from the 300 mm? stance and walk limit.

## 27 December 2026 ? historical starting point

The remaining sections preserve the incoming task list and decisions. Use the checkpoint above for present status.

![Eight residents before and after](previews/refined.webp)

[What is left](#what-is-left) · [Decisions of the owner](#decisions-of-the-owner) · [How a round works](#how-a-round-works) · [What we learned](#what-we-learned) · [Before a delivery](#before-a-delivery) · [What is not in the repository](#what-is-not-in-the-repository)

## Where it stands

| | Residents |
|---|---|
| **Accepted.** Every check passes, two blind reviewers found no serious fault | 01, 12, 20 |
| **Passed review, one small point open.** New model here | 07 |
| **New model here, still unfinished.** Every check passes, one to three faults are left | 02, 13, 16, 19 |
| **Older model here.** The repairs are only in the settings under `tools/` | 04, 10, 14, 17, 21, 22, 23 |

No model has been opened in Unreal in this round. Everything below was judged on Blender stills: a stance, four walk steps from three sides, close views and test poses.

## What is left

Nearest to done first. "Built" means a finished build whose pictures were seen.

| No. | State of the settings | Next step |
|---|---|---|
| 07 | As the model. Passed two reviews | Round the four yarn skeins on the back, whose corners show at 2 m. The first try failed one check: the outline of LOD2 was off by 9.5 mm in the crouch (limit 7.2). Perhaps fewer sections, or `hold_outline` in `rig.json`. Then compare the rest with the present model and have one reviewer look at the skeins |
| 13 | Collar paint, left thumb and the skirt behind the heel repaired, not built | Build, look, two reviews. Only the collar failed the last ones |
| 02 | Rope spike tied to the sash, straws at the right sleeve laid down, not built | Build, look, two reviews. Two checks are close: stretch in step 1 (0.193 of 0.2 %), inner sides of LOD2 (0.67 of 1.0 %) |
| 16 | Slot at the back of the under-skirt closed, front slit narrowed, not built | Build, look from 180°, 160° and 150°, two reviews. The hand holds the sword in every step now |
| 19 | Toes repainted, not built | Lay the leaning tool case on the apron (18° in the stance, 27° in the walk), then build and review |
| 23 | Skirt tops led under the sash hem, not built. The build before it passed every check | Build. Look at the bare patch at the left ear |
| 21 | Cut skin edge at the neck, slit in the right sleeve and the last hair root repaired, not built | Build. The neck edge must come under 25 mm (it was 30.5) |
| 10 | Built. Fails one check: the left calf comes 2,092 mm² through the skirt in step 5 (limit 300) | Give the skirt more hold or room behind the calf. A tried value (hold 0.61, hem 42 mm wider) gives 11 mm² but lifts the rear hem from 119 to 149 mm in step 5 |
| 14 | Right shoulder, left cuff and tool pouch repaired, not built | Build and look at the whole outline beside the old one. A faint fold line may show where a smear was painted out |
| 22 | Built. Both calves come through the under-skirt (3,789 mm²). A dark tuft of hair stands off the neck at the front left, a dark band runs across the hair at the collar | A hold of 0.5 instead of 0.3 frees the calves, but 0.6 was the old bag over the heel. For the hair: shorter left locks above the collar, with the old clay sunk as it is now |
| 17 | Built. The collar is broken at the nape, the right rope stands off the shoulder, both sash ends sink into the cloth in the walk | Lower, smooth collar at the back, then fit the tied hair to it. The cuff paint is done, not built |
| 04 | Never built in this state. Hood lining, mantle front and hip were repaired after two failed reviews | Give the right hand something to hold: the brief wants it inside the coat at the dispatch. Then build and compare the whole figure |

After that, two tasks for the whole cast:

- **Test the accepted models in Unreal**, in motion and under the game's light. No Blender still can replace that.
- **Raise the first nine to the same proof.** They have had no independent review, and their hair roots lie deeper than the limit.

## Decisions of the owner

Given on 27 December 2026 during this round:

1. The search for folder and user names may leave out packed number arrays of an FBX (`check_names.py`). A chance pattern there had failed 12. Every text is still searched.
2. A resident passes with small faults, old or new, if **both** reviewers rate them as visible only up close. Whatever shows at 2 m goes back.
3. "Stop asking me questions and just do it."

Decided by the coordinator after that, **not approved by name**:

- The open front slit of 16 stays as cut (983 mm² of leg in the walk, limit 300).
- Legs that show in long strides stay on 07, 12 and 20, because no clip uses such a stride.
- The hairpins of 12 stay bronze.

Older rules that still hold: Hua Yan's costume, jewellery and textures are locked. The pinned first pass is never written to. A limit is never loosened to let a model pass.

## How a round works

1. **Repair** in `tools/dcc/shuangjin_r2/cast/<No.>/`. One person at a time for each kind of work: clothes, paint, hair.
2. **Build** from a clean start with all stages of `build.py`, then the exports, both detail levels and every check. One build takes 5 to 15 minutes.
3. **Look** before anybody else does: the whole figure in all walk steps first, then the outline beside the old model, then every close view in quarters.
4. **Review blind.** Two new reviewers get the new pictures, the old ones, the pinned first pass and the measured numbers, but no list of known faults. They weigh each finding: seen at 2 m, only up close, or only in a test pose.
5. **Accept** when both pass the same build. Lock the folder and keep a copy.

## What we learned

- **Most failed reviews after the first came from our own repairs.** Take the smallest cure that works, and compare the whole figure with the old one afterwards.
- **The checks miss what a player sees.** From the sixth of 16 review waves on, every build we sent out had passed all measured checks, and most failed all the same. A leg in an open slit is left out by design, so look at the slits yourself.
- **Old paint is as bad as old shape.** Look at the rim of every collar and cuff, in front of both ears and on headgear.
- **Gear must be held by something visible**, hang plumb and lie on the cloth.
- **A hand on a sword at the belt moves with the hips.** Set `on_hips` for the walk and the idle in `pose.json`.
- **When a skirt hangs freer behind, test the calves** in all six steps and all directions before a full build. `check_seen.py` runs without Blender.
- **Some residents borrow steps from others** through `core.hook`: 01 from 16, 12 from 22 and 16, 20 from 16 and 07. The code number of a build does not cover them. Do not change a borrowed function. Write a new one beside it.

## Before a delivery

- Build each resident once more from the final tools and compare every point with the accepted model. Cloth settles a little differently on another computer. 07, 16 and 20 were built on the workstation of this checkout, 01, 02, 12, 13 and 19 on the second computer.
- Search all files for names and folders. The repository is public.
- Run the [quality gates](../../../quality-gates/README.md). Steps that several residents share belong in `costume_press.py` or `costume_cloth.py`, not in each folder.
- Update [the table of every person](README.md#state-of-every-person).

## What is not in the repository

These lie in `Saved/ShuangjinR2` on the workstation that did this round. Git ignores that folder.

| Place | Content |
|---|---|
| `maps/`, `hair/`, `costume/` | Baked maps, solved hair and settled cloth. A build reads them. Without them every stage has to run anew |
| `team/ACCEPTED.md`, `team/notes/` | Every verdict with its build, and the notes of each artist |
| `review_1/` to `review_33/` | The full reports of all reviewers |
| `team/accepted/` | Builds of 01, 07, 12 and 20 with their settings and map hashes |
| `team/costume_c/draft_round_skeins/` | The settings of the round skeins of 07 that failed the LOD2 check |
| `team/costume_b/draft/`, `team/costume_c/var/`, `team/hair/draft22/` | Untested cures for 10, 22, 17 and 19 |
| `team/fresh.sh`, `ev.py`, `samegeo.py`, `borrowed.py` | Picture sheets of a new build, comparison of two builds, and the check of borrowed steps |
