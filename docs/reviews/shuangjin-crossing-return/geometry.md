# Crossing and return · Form and clearance

Compare the same named assets in the [source register](../../../ArtSource/ART_README.md) at `85dbeb27f` and in the working city. The central problem was what happens as the traveller leaves the court. On the original walk the plaster face continued past the pool of light for several seconds before giving a reason to turn. The lower wall, covered ledge and distant ground must give the eye a next stop while keeping the practice floor hidden from the bridge.

## From the bridge to the carrying poles

The [bank wall and slip screen](../../../tools/shuangjin/infra/walls.py) use the established coping, roof and joinery families. At three of the recessed seats the lower curve of the eaves comes forward on corbels. Leave the intervening exposed seat open. The wall drops on the inlet side of the turn. There is a ledge for a carrier and two poles with an empty cradle. Timber protects the plaster where a load rounds the corner. On the other bank sailcloth shades the packing work. The leading edge can move with the wind. Its fastenings stay on their spars.

The first export changed five rays across the end of the gate wall. A flush plaster return over a recessed core and a fitted toe put the original cutoff back. The revised FBX was then reloaded and tested against the original masks. These are geometric samples before lighting or fog.

| Check | Observed in the revised meshes |
|---|---|
| Walking approach | All 42,336 lines from 98 eye positions to 432 targets matched the starting city. |
| Crown and landing | Zero of 1,296 targets visible at each station and each tested height, 1.6 and 2.2 m. |
| Raised view on the return | The new opening admits 23 of 40 sampled lines beyond the wall. |
| Court gate | All 432 floor targets visible at each of E281.8 and E282.0 looking into the court. |
| Rectangular water opening | The original 176 of 231 sampled lines remain clear. |
| Separate moon opening | The original 395 of 429 sampled lines remain clear. |
| Signal across the court | Five of five targets visible at E291. None at E285 or E282. |

The [composition tests](../../../tools/shuangjin/infra/test_composition.py) cover the jamb, four-metre bank walk, loaded route, eave limits, window and sightlines. The unobstructed signal strip extends four metres each side. The south and north bridge decks measure 5.02 and 6.02 m between their edges. The eight-metre skiff channel remains open. The [camera collision check](../../../tools/shuangjin/engine/solids.py) gave zero obstructions in 5,635 registered samples, including the supplemental stair study.

## Clearance under timber

The former station sampling missed a low point under the west gallery. The [new check](../../../tools/shuangjin/infra/check.py) includes the edges of the central three metres, changes of grade and the actual paving. The [joinery repair](../../../tools/shuangjin/infra/works.py) moves 90 timber vertices across five ties and two purlins. At the posts there is 3.04 m between the seats and supports.

| Source | Minimum over survey | Minimum over paving | Highest detail |
|---|---:|---:|---:|
| Original west | 3.1967 m | 3.1912 m | 13.9929 m |
| Revised west after FBX reload | 3.2124 m | 3.2130 m | 13.9929 m |
| Tea gallery, unchanged | 3.4350 m | 3.4274 m | 15.7542 m |

The west gallery clears the [art direction](../../art-direction.md) minimum of 3.2 m. Its roof stays below 14 m. **O-3 remains open** in the [earlier specification](../../specs/v0.2.21-technical-spec.md). The drawn 3.4 m clearance would require a further 18.8 cm. This study keeps the roof limit and grants no exception.

## What carries the jar

On the left of the climb at SJ-05 the camera passes a jar, a small timber stand and a bucket. The bucket behind the stand sometimes looks attached to the jar. The old stand also had a construction fault. A loose plank, with 4 mm gaps on either side, had no bearing at either end. The jar was less than a millimetre above this board. Lowering the jar or darkening the floor would still leave the board in the air.

Two 30 × 32 mm rails now connect the two legs at each end of the [existing stand](../../../tools/shuangjin/dressing/props/masses.py). The [regression test](../../../tools/shuangjin/dressing/test_water_set_support.py) probes the actual faces where each board meets a rail and where each rail enters a leg. The exported FBX reloaded with all six seats engaged by 1.16–3.62 mm. Its 3,558 triangles include the original 3,470. The single hull, five material slots, outer bounds and all four placements remain the same, including both uses in the Martial Hall.

Review frames 65–74 and 164–176 in the rain walk, where the rail overlaps the bucket. Further up the kerb, a flowerpot and a second bucket align. Three staves project at least 31 mm above the lower side of the paving. The vessel bears on the higher side within the one-centimetre construction tolerance. Check the visible gap as the two objects separate.

## A seat with an owner, a drain with a throat

In the second round the Designer still found the seat near the start of the bank lane [empty](designer2-assessment.md). A straw rain cape and a bamboo hat now hang behind it, inside the recess and clear of the four-metre walk. The seven drain mouths in the same wall were flush dark panels that caught the wet sky. Four stones now surround a recessed dry throat. The [composition tests](../../../tools/shuangjin/infra/test_composition.py) check both. The three bank sections gain their triangles here and keep their hulls, bounds and outlets.

## Looking through the openings

The [terrain generator](../../../tools/shuangjin/nature/vista.py) raises branching shoulders on existing high ground behind the east road and beyond the far shore. On the original registered ridge camera the first trial would have changed only about 0.14% of the image. The higher pair would reach across about 19% of the width while covering just under 1% of the whole Epic view. These are projected areas. Rain, leaves and mist decide how much of that shape can actually be seen. The [coastal tests](../../../tools/shuangjin/nature/test_vista.py) protect the estuary, flats, Lantern Ward and the opening between the beacon flanks.

At E291 the right-hand rectangle spans about 74 × 93 pixels on Low and 99 × 124 on Epic. The original geometry projects water into 53–54% of that space. The rest contains a distant ridge, a sail, trees, a near shelter and a sliver of land about 465 m away. No line through this rectangle ends directly on the sky. The circular opening is a separate sightline about 79° away, with water occupying only 10–13%. The staged ridge takes a portion of that opening's pale sky. Both water views need to be judged again in colour, in grayscale and in motion.

The original rainy 17:48 lateral walk contains 458 native frames per preset. Both traces run from tick 32,049 to 32,358 with zero lamp emission and spill throughout. The predicted water and sail masks at all 916 poses were unchanged by the new geometry. Watch the sail disappear, the water narrow and the posts take over. On returning, judge whether the inlet reads as water before studying a detail crop. The [controls](controls.md) explain why the lit 18:30 walk must also be retained.

## The signal tower at noon

At Low some narrow bands under the roof look like open joints. In 330,624 subpixel tests of the suspect region, every primary ray met boarding. All 10,720 sun-facing rafter samples in the bright pixels had a solid board and tile toward the sun. The bands align with the bevels of the upper rafter shoulders. The same region has no comparable bright lines on Epic. The exact renderer mechanism is unresolved. Keep the tower as built. A change to the bevels would also change the strong dawn and night chamber and would leave a similar response under the deck.

## After a fresh launch

All [19 mesh packages](reloaded-Geom1.tsv) reloaded with Nanite enabled. The editor checked the FBX signatures, axis conversion, material slots by name and order, collision hulls and materials actually attached to the 22 instances in the level. The 19 sources contained 1,941,908 triangles and 166 convex hulls, compared with 1,955,073 and 146 at the start. The water stand accounts for the three extra instances. No placement table changed. The map SHA-256 stayed `64ccfbd356873fa5eea3dfe9b82e077feaaff1ee627876c4949c85b3145fde1a`.

The 4,096 × 4,096 shelter bake included 4,988 actors. It found roofs above all 213 lots and open sky at 96% of 480 street points. Another editor launch read the [same 52 texture addresses](shelter.tsv) from the GPU in both builds. The value is the height of the highest substantial cover above the survey datum. It can include the wall cap. It does not give headroom beneath that cover.

| Sample | What changed in the saved texture |
|---|---|
| Recesses 1, 9 and 13, 76 cm from the bank wall | All nine readings now find cover. At the middle of each lip, the highest surface rose 3.13, 3.61 and 3.15 m. |
| Recess 5 and the lane | The middle of the exposed lip reads 7.525 m, the lane 7.53 m. All twelve lane samples remained open. |
| Porter’s ledge and paving | The three readings at the lip rose by 2.89–2.93 m. The three paving readings did not change. |
| Drying rail and road | The raised south eave at E291.13 S271.78 added 2.54 m over the rail. The road at S274.95 remained open. |
| Signal and floor | Both remained at 9.985 m. The hall and its threshold retained overhead cover. Their sampled heights changed by 4 and 3 cm respectively. |

Inspect the actual dry underside in the wet walk. The texture quantises the outline, so a crossing between a waterproof area and an uncovered edge still needs a visual check.

## Limits on reproducing the street

The six checked-in exterior placement tables remain the authority for these captures. An independent full street generation in a scratch area produced **8,072** rows, compared with **8,312** in use. Only 2,434 rows matched exactly, counting duplicates. Every district differed. All six interior pages reproduced, including their row order, for 21,437 pieces in 1,067 rooms. The [comparison](dressing.tsv) records the original and scratch hashes and decoded counts. No generated placement page replaced a shipped one. The cause of the street differences is unresolved.

The first dressing test run lacked the optional room and street caches. Rebuilding those caches in isolation allowed all 72 tests to pass. For that run, the two cache paths pointed at the scratch output and the staged placement files retained their original hashes. That result checks the generators and their test fixtures. It does not certify that dropping the street caches and rebuilding would preserve the city in these pictures. The published lighting table separately passed the checks for darkness, stale entries, leaks and faults. Of its 501 lights, 407 participate in the visibility checks. Across the three lighting tables 30 lights cast shadows.
