# Shuangjin · Working surfaces

[Handoff and next steps](handoff.md) · [Brief](../../specs/v0.2.22.md#follow-up-study--working-surfaces) · [Controls](../../specs/v0.2.22-technical-spec.md#follow-up-study--working-surfaces) · [Independent readings](readings.md) · [Earlier findings](../shuangjin-crossing-return/closing.md)

**Source study only.** The new art is in the generators and exports. The Unreal packages still show the starting city. The session ended before import, shader compilation, new captures or independent review of the revision. Stages A and B remain open, Stage C is deferred and there is no new approved baseline.

## Starting city

The control is `ad3ab72d210300b47487f7c20780c22117908208` on Crossings and its detail level. The local archive under `Saved/Patina/before` holds 1,348 registered stills and indexes 24 walks with 18,632 frames. Unreal Editor game captures used native Epic 2560 × 1440 and Low 1920 × 1080 at 100% scale. The time series use 30 Hz. The two readers each received a separate anonymous order of 80 stills and eight complete walks. Their [timeline and hashes](readings.tsv) record when the keys were released.

Both readers found the falling rain difficult to distinguish and the sheltered work unclear. They could follow the signal more easily than the water beside it. In the Low rain walk the façade appears suddenly between gate frames 590 and 591. The Epic rain walk and the later Low neutral walk without haze showed an intact façade at the same turn. The cause remains open. The remaining weather and air controls were stopped at wrap-up.

## Changes ready for import

- The [mesh inventory](meshes.tsv) covers joinery, doors, warehouse and Customs risers, the practice wall, a tea seller’s balance, work tools, plants, the D6 bank joint and three distant ridges. The two stair repairs close 42 small gaps below risers without moving the treads.
- The [texture inventory](textures.tsv) covers mineral, timber, craft and plant maps. The material sources address wear, damp lime, moss in stone pores, wet reflections, paper transmission, leaf motion and rain against nearby surfaces.
- The [group totals](groups.tsv) count unique source triangles and the change multiplied by placement count. Unique triangles increased by 141,854. This is not a frame-time measurement. Source checks found unchanged slot and collision contracts and matching vertex sets on 2,786 simple collision hulls. The city texture checker passed for 48 slots, two extras and six shared maps.

No level, placement, character, gameplay, simulation, lighting profile or configuration files changed. Private regeneration of the original dressing produced different outdoor rows and two extra lights. Those results were excluded. The original cargo sweep still reported an 18.3 cm lift on D5-05_R2. The warehouse pinch and existing leaf placement warning remain open.

## Verification still required

Import only the listed FBXs and changed maps through the existing city tools. Rebuild the affected material masters, the city rain material and the shelter mask. Check the saved assets after reload, including contact, traversal, cargo and shoulder controls. Keep the same levels, cameras and weather. Repeat the paired captures and both anonymous reviews on that build before judging visual gains or approving the work.
