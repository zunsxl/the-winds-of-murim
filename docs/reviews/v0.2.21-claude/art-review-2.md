# Shuangjin v0.2.21-claude · Independent art review 2

**PROC-004 · 25 December 2026 · 30 Epic editor stills of `f87072ab7`**

The reviewer's text follows unchanged, apart from heading levels. The last column of the defect table was **added by the records owner on 26 December 2026**. It lists what changed in the city by the second assembly (`7f25a3e56`) and what still needs looking at. It comes from the build sources, not from a new look at the pictures. No defect is cleared. Only a [new independent review](README.md) can do that.

[Art review 1](art-review-1.md) · [Form review](form-review.md) · [Acceptance checklist](../../specs/v0.2.21-technical-spec.md#release-acceptance-checklist)

## Step 2 · Review

**Verdict: FAIL at Stage B for this set.** Stage A stays BLOCKED (no parallax walk, no haze-off pair). Stage C stays DEFERRED (no playable character or packaged view). The buildings, layout and warm-against-cool rain light are a sound base. The surfaces do not yet respond to rain, lamps and noon as real materials do, and several stops show no life or wear.

- Evidence: 30 offscreen editor captures of f87072ab7 (noon, rain, night). Diagnostic only; they cannot give final approval. The checkout HEAD was 608ff3ddc while I reviewed, with another worker's edits to the wall tools, which I did not touch.
- Regions are native pixels, x1-x2, y1-y2. Y is the median display brightness, 0-255, of a small flat patch. Measurements illustrate what I saw; they are not pass marks.
- Independence: `1-blind.md` was finished first (SHA-256 8443adb3...). The required reading (city README, spec, decisions) then told me that an earlier review failed Stages A and B. I did not open that review, any other reviewer's file, the issue audit, the finding map or the capture JSON. No specific earlier finding reached me.
- Correction to the blind notes: the "bright gap" under the hall skirting is plaster showing below a raised board. It is not leaking light.
- Governing rules: visual-fidelity.md "Required visual checks", art-direction.md sections 6, 7 and 13, Shuangjin review.md (noon is the material benchmark; rain darkens exposed paving; a visibly dry strip by the sheltered counter), PROC-004.

### Required checks by camera

PASS covers only the part a still can show. It never clears the full row.

| View | Depth | Occupation | Shadows | Shelter | Rain and drying | Light sources |
|---|---|---|---|---|---|---|
| SJ-02-5-back | FAIL: no route, far layer or anchor | FAIL: no task or use | BLOCKED | BLOCKED | BLOCKED | BLOCKED: no source in view |
| SJ-03-centre | PASS: tower reads unlit and in grayscale | FAIL: yard shows no practice | BLOCKED | BLOCKED | BLOCKED: puddles good, sequence missing | PASS rain, night |
| SJ-03-water | PASS noon, rain | FAIL: a place to sit, no sign of use | BLOCKED | FAIL: walk floor has no clear dry edge | FAIL: broken joint lines | BLOCKED: no source in view |
| SJ-04-court | n/a (facade) | PASS | BLOCKED | PASS: porch dry, lower steps wet | FAIL: hard gold flakes | PASS rain, night |
| SJ-04-hall | n/a (room) | PASS | BLOCKED | BLOCKED: possible roof gaps | n/a | FAIL: lamp lights a corner, not the focus |
| SJ-04-open-exit | PASS | PASS | BLOCKED | FAIL noon (court washes out); PASS rain, night | BLOCKED | PASS |
| SJ-04-south | n/a (room) | PASS | BLOCKED | BLOCKED: exposure crossing not shown | n/a | PASS |
| customs-canopy | PASS | PASS | BLOCKED | FAIL: dry and wet slabs look the same | FAIL: awning changes colour | PASS |
| market-lane | PASS: best of the set | PASS | BLOCKED | PASS: dry shop floor against wet lane | FAIL: frost-like patches | PASS rain, night |
| wharf-quay | PASS | PASS: storage and sail work read | BLOCKED | BLOCKED: no clear covered floor | BLOCKED: puddle good, sequence missing | PASS |

- **Action:** BLOCKED at all ten. No figure, dark sleeve, weapon or HUD. Characters are outside this release.
- **Motion and weather:** BLOCKED at all ten.
- **Open ground:** not applicable; no field view.
- **Shadows** need the raised-prop and high/low sun tests. Noon eave shadows on SJ-02-5-back, SJ-03-water and customs-canopy look credible.
- **Water at SJ-03-centre (AC-006):** it is on the right through the low opening, about 115 x 75 pixels (2165-2280, 830-905). At noon it reads as water. In rain and at night I first read it only as a bright cut-out. Marginal at noon, not proven in rain or at night.
- **Low 1920x1080:** BLOCKED. No frames supplied.

### Ranked defects I can see

| # | Severity | Frame and region | What is wrong | Why a player cares | Owner | Changed since, and what to check |
|---|---|---|---|---|---|---|
| 1 | Critical | customs-canopy__rain, floor 500-1850, 820-1330. Also SJ-03-water__rain, 260-1900, 880-1100 | Outside the puddles, rain leaves stone pale and matte. Covered slab Y 109, open slab Y 108. At the garden walk the open slab (106) is brighter than the covered one (83). | You cannot see where it is dry. Shelter is the main promise of this city in rain. | materials | Open paving now soaks and darkens. Porosity of the street slabs rose from 0.45 to 0.92, and the shine is limited to polished edges and small patches. **Check** covered against open slab at both named spots in rain, on both presets. |
| 2 | Critical | SJ-02-5-back__noon/rain/night, 400-1780, 90-1000 | A return stop on the protected walk shows only a blank wall corner. No way on, task, worn line or anchor. | A player turning back here is lost and has nothing to look at. | infrastructure, dressing | The stones at the turn were relaid so a worn band leads round the corner. A tiled beam at S261.78 and one small paper lantern mark the way on. **Check** the return in motion and unlit. Confirm the beam does not reveal the yard from `SJ-02-3-out`. |
| 3 | Major | market-lane__noon, 1660-1870, 0-1250 and 1990-2560, 150-740. wharf-quay__noon, 1300-1720, 590-790. SJ-04-court__noon, 540-1500, 710-870 | Noon shade crushes to charcoal: column Y 27, shop wall 29, shed front 26, against sunlit lane 164. Timber loses its brown and grain. Window paper then stands out as flat cream board. | Noon is the material benchmark. The shop stock and the shed's work space vanish in daylight. | lighting, materials | Dark timber was lightened towards brown and given grain. The noon tone curve now holds more detail in shade. **Check** the three named noon views on both presets. |
| 4 | Major | SJ-04-hall__night, 1420-2190, 580-900 against 60-590, 250-580. Also SJ-04-hall__rain | One lamp overlights the left corner (wall Y 170) and leaves the calligraphy and dais dim (40). 82% of the night frame is below 64. | The heart of the martial school disappears and its corner becomes the subject. A dark sleeve would probably be lost. | lighting | A lantern was added over the front edge of the dais and a small one in the robe room. The corner lamp is still 420 lm. **Check** the hall in rain and at night for the calligraphy, the corner and a new hot spot. |
| 5 | Major | customs-canopy__night, 500-1850, 780-1130. SJ-03-water__night, whole frame | Outdoor night is one even blue-grey wash under a blank sky. No moon direction or cast shadow; table, stool and sacks barely press on the ground. | Night has no mood or shape, and the ground gives no footing cue. | lighting | Clear night has a brighter moon (0.07 to 0.42 lux) and half the sky light. Rain and mist nights keep the old moon. **Check** direction, cast shadow and contact under the desk and sacks. |
| 6 | Major | SJ-03-centre__noon, 0-2560, 900-1440. Also SJ-03-water__noon, 0-2560, 1040-1440 | Large clean slabs with one repeated blotch and even, sharp edges. No scuffs, staff marks, traffic path, litter or silt. | This is a practice yard, but nobody seems to have trained here. It fills over a third of the view. Keep it clear; make it worn. | materials, dressing | The repeated blotch was reduced. Slabs now carry worn lanes, scuffs and silt in the joints. **Check** both noon views for wear, repetition and a clear floor. |
| 7 | Major | customs-canopy__noon against __rain, 705-1860, 380-515 | Awning goes from saturated ochre (203,168,115) to pale pink-grey (130,125,126) in rain. The post beside it halves in brightness; the cloth does not. | Wet cloth should darken and keep its dye. It looks like a different object. | materials | Cloth, straw and rope no longer take a surface film and reflect less when wet. **Check** the awning in matched noon and rain frames. |
| 8 | Major | market-lane__rain, 1660-1870, 0-1250. Also __night; SJ-04-court__rain, 540-1500, 710-870 | Lamp light reveals giant fish-scale tool marks on posts and fine door panels. They are absent at noon. | It is the nearest object in the best rain view and looks like dragon hide, not planed joinery. | materials | Tool marks were cut from about 1.1 mm to 0.2 mm deep and made sparse. **Check** the same post and door panels under lamp light. |
| 9 | Major | SJ-02-5-back__noon, 870-1550, 680-840. Also SJ-03-centre__noon, 370-520, 825-955 and SJ-03-water__noon, 380-710, 730-805 | Exposed brick is far too small and noisy, has cut-paper edges, no plaster thickness and no fallen debris. The one double-hump patch is in sight from three stops (SJ-02-5-back, SJ-03-water, SJ-04-open-exit); SJ-03-centre shows the same treatment on another wall. | The damage looks like a sticker, and it is the main feature on the court's far wall. | infrastructure, materials | Each modelled brick now shows one drawn brick, and the plaster breaks at a slope. No fallen debris was found in the change. **Check** brick scale and orientation on one damaged wall, then the repeated patch from all four stops. |
| 10 | Major | SJ-03-centre__noon, 1480-1690, 660-950 | Rubble stones are pulled into tall, narrow vertical strips. | It is a false surface right beside the line to the signal tower. | infrastructure, materials | The wall beside the sightline is now long level ashlar courses in place of rubble. **Check** the same region at noon. |
| 11 | Moderate | SJ-04-court__rain, 880-1290, 1165-1290. market-lane__rain, 1000-1170, 1040-1130. customs-canopy__rain, 1700-1890, 960-1140 | Wetness breaks into hard-edged flakes: gold leaf on steps, frost on gravel, peeling film on slabs. | Rain reads as snow or damaged paint, at foot level. | materials | The speckle that broke up the drip line on floors was reduced, and moss tufts now soak. **Check** all three rain regions. |
| 12 | Moderate | SJ-04-open-exit__noon, 1035-1525, 690-845 | Court paving seen through the door is almost white (Y 239) with little stone left, against a flat grey floor (116). | The way out is clear, but the next foothold and any pale opponent would wash out. | lighting | No change to the bright court was found. A highlight compression trial was reverted. The noon tone curve affects the shaded hall. **Open.** Check the door view at noon. |
| 13 | Moderate | SJ-03-water__night, 1245-1330, 730-785. SJ-03-centre__night, 2175-2275, 835-905 | Night water is far brighter than the sky it reflects: 109 against 70, and 97 against 66. | Water looks lit from inside and pulls the eye for no reason. | materials, lighting | The night sky and moon changed (see 5). No change to the water shader was found in its source. **Check** water against sky in both night views. |
| 14 | Moderate | SJ-04-south__noon, 1290-1885, 1135-1310. SJ-04-hall__noon, 0-760, 960-1240. SJ-04-court__noon, 2350-2490, 560-755 | Mats have smeared brown blotches instead of weave. The hung jacket is a stiff flat cut-out. | Rooms are seen at arm's length. Cloth and straw should carry the human touch. | materials, dressing | Mats are drawn as tied rushes. The hanging robe was remodelled with folds, bent sleeves and a lapped front. **Check** the mats and jacket at arm's length. |
| 15 | Moderate | wharf-quay__noon, 1890-2130, 730-1125; 1770-2560, 700-960. customs-canopy__noon, 60-410, 630-810 and 1810-2370, 640-830 | Barrels stand three high on their sides on two small blocks. Bales are soft blank cubes. The same strapped box, cart and sack repeat. | Cargo is the story of the port. This stack would roll, and repeats look like stock. | dressing | Casks now stand on their heads with a second tier only at the back. Bales have cords, sewn ends and owners' marks. The inspection yard follows one consignment. **Check** the quay stack and how often the box, cart and sack repeat. |
| 16 | Moderate | customs-canopy__noon/rain/night, 920-1700, 1370-1430 | A row of grass grows from the solid faces of two slabs, not from their joints. | Plain placement error at the player's feet in all three conditions. | nature, dressing | Joint plants are now seated in real joints and `nature/check.py` passes. **Check** the named slabs. |
| 17 | Moderate | market-lane__rain, 2010-2510, 510-750. market-lane__noon, 1480-1600, 890-1045 | Ceramics have cloudy camouflage patches and visible polygon edges. Black squiggles on the dish read as cuts. The counter holds very little stock. | This is the shop's whole trade and the closest thing to inspect. | dressing, materials | The glaze is more even and its dark crackle lighter. Shops have goods set out by trade. No change to the polygon edges was found. **Check** the counter close up. |
| 18 | Moderate | SJ-03-water__rain, 2000-2420, 960-1120 | Wet slab joints break into dashed bright lines. | Likely to crawl as the camera moves. The breakup itself is visible in the still. | engine, materials | The bevels between flooded slabs now count as under water. **Check** the still and a moving camera over wet joints. |
| 19 | Minor | SJ-04-hall__noon, 0-560, 880-980. SJ-04-south__noon, 1920-2380, 1120-1180 | Skirting boards hover, with a strip of plaster under them. | The wall looks detached from the floor in a room meant to show good joinery. | landmarks | The hall skirtings were let into the floor. **Check** both noon regions. |
| 20 | Minor | wharf-quay__noon, 930-1900, 0-420 | Clouds are dragged into radial smears. | The open sky here is large and looks motion-blurred while still. | engine, lighting | The cloud layer was reshaped to be rounder and less sheared. **Check** open sky at noon. |

### Suspicions, not counted as defects

- SJ-04-hall__rain, 760-1260, 0-60: broken blue-white lines between roof boards may be sky or rain through the roof.
- SJ-04-open-exit__night, 530-572, 465-520: a small bright square on the screen may be a paper repair, or a light error.
- customs-canopy__rain, 1080-1330, 910-970: pooling reaches the stool at the back edge of the canopy. I cannot tell whether that point is covered.
- Rain runoff: I could not identify a drip line at the customs awning or flow in the market gutter (770-1000, 850-1440). Thin runoff may need motion to show.
- Night hills in SJ-03-centre and SJ-03-water look green and crisp, with little loss of contrast in air. Needs the haze on/off pair.
- SJ-04-hall__noon: pale floor joints brighter than the boards may be dust fill, or a wrong colour in the gaps.

### Against the two reference views

| | Reference street and low-sun views | These frames |
|---|---|---|
| Composition | A heavy near edge, one clear middle path, one pale distant shape. A figure sets scale. | market-lane gets close. SJ-03-centre has the tower but a wide empty floor and shrubs across the ground route. SJ-02-5-back has no composition. |
| Light | A bright cloud opening shapes the street. Red is small and set against near-black. Low sun rims grass and shoulders. | Rain at customs, market and wharf uses warm and cool well. The rain sky is a flat grey card, noon shade is dead and night is even. |
| Air | Roofs, trees and cliffs fall away in several softer steps. Mist lies low at the street end. | Rain gives one or two steps. Noon and night are nearly clear, so far roofs and near roofs share the same sharpness. |
| Materials | Wet stone is dark first, with thin silver on raised edges. Roofs are black with bright lips. Cloth is heavy and torn. | Wet stone and entire roofs turn pale blue-grey. Timber changes character between noon and lamp light. Cloth is stiff. |
| Detail | Uneven, lifted slabs, leaf litter, vines, silt and weeds in joints. Detail gathers at edges and leaves a path. | Good tile, brackets and lattice. The ground and plaster between them are broad, clean and evenly blotched. |
| Evidence of use | Goods at a wall, worn path, neglected edges, many small irregularities. | Props name each trade. Few show handling, dirt, repair or a job stopped halfway. |

The measured rain-street reference has 41% of pixels below 64 and a bright end of 218. The outdoor rain frames range from 19% to 36% below 64, with bright ends of 103 to 190. That supports "flat", but darkening the whole picture would not fix it: the reference has both deeper shelter and a brighter sky.

The biggest gap is ground and wetness, then light in shade, then lived-in irregularity. Building form is the smallest gap.

### Protect these

1. SJ-03-centre: the signal tower's clear outline, readable unlit at noon and by its fire in rain and at night.
2. market-lane: the near post, bent lane, stepped bridge and tower; warm shop against cold rain. Fix the timber without losing this frame.
3. SJ-04-open-exit in rain and at night: the lit threshold, lattice shadow and door-shaped light on the boards.
4. wharf-quay__rain: lantern shadow and its broken puddle reflection, 490-920, 1130-1440.
5. SJ-04-court: symmetrical steps, deep brackets and unmistakable entrance; warmth kept at the occupied door.
6. SJ-03-centre__rain: broken warm reflection crossing slab seams, 380-920, 1130-1420.
7. Customs desk, stool, notices and waiting cargo: the job is clear without a sign.
8. Drying cloth seen through the SJ-03-centre opening at noon and night is gone in rain. The life rule works here.
9. Tile roofs, bracketed eaves and varied lattice; the Martial Hall's staves, striking posts and two practice staves left on the floor.
10. The practice yard's clear floor and the headland view. Add wear, not obstacles.

### Evidence still needed

1. The same ten views at Low 1920x1080, plus dawn.
2. A continuous walk out and back through SJ-02 to SJ-03, including the turn at SJ-02-5-back, to show whether the exit is just outside this frame.
3. Haze on/off pairs with sideways movement at SJ-03-centre, market-lane and wharf-quay.
4. One slab crown, joint, basin and covered slab followed from dry through natural rain to clearing at customs-canopy and SJ-03-water; also with rain sprites hidden.
5. Fixed-exposure rain pairs for awning, timber, tile and stone, wet and dry.
6. Lamp emission, spill and bloom isolated at SJ-04-hall and market-lane, then noon with lamps off.
7. The raised-prop shadow test at SJ-04, and a night contact test at customs-canopy.
8. A moving camera over wet joints, foliage and tiles to judge shimmer.
9. Door crossing in both directions with a 1.6 m scale figure in dark and pale cloth, at 2 m and 6 m.
10. Close studies at 3, 2, 1 and 0.5 m of the practice wall, near shop post, mat, ceramics and customs desk.
11. Later, the packaged player view with real action and HUD. Only that can support final acceptance.

## Step 1 · Blind reading

Written after viewing all 30 native frames and unscaled crops from them, before opening any project document, JSON, contact sheet or other reviewer's file. The two repository instruction pointers (CLAUDE.md, git status) were already in my session context; they name the city and say nothing about these views.
Pixel regions are native 2560x1440, written x1-x2, y1-y2.

#### Across all ten positions
- No person, animal, boat or moving thing is in any of the 30 frames. Everything reads as a set after closing.
- Midday looks grey and dim. Shade goes blue-black, timber loses its brown, and sun does not feel warm or strong.
- Rain changes the light well in the distance and in puddles, but wet things outside puddles become paler instead of darker.
- Dark timber, grey tile, grey plaster, grey slab: one narrow value and colour range carries almost every exterior.

#### SJ-02-5-back
- Place: a blank corner of a walled paved yard, seen past a timber post.
- People: nothing tells me. No door, seat, tool or worn line.
- Next: nowhere. The frame offers no exit. I would turn round.
- Light: noon sun from upper right/behind, clear tile-edge shadow on the right wall. Rain: flat sky. Night: even blue light from nowhere, no lamp.
- Wrong: two exposed-brick patches (870-1550, 680-840) use tiny, noisy, nearly square bricks, far too small beside the plinth stones, with cut-paper edges and no plaster thickness or debris. The same cracks and hand-sized blotches recur across the plaster. The wall is big and empty.

#### SJ-03-centre
- Place: open paved court between a two-storey galleried inn or shop, a garden wall and a covered walk.
- People: drink, trade or lodge at the building; cargo boxes at its front.
- Next: the lit building at left, or the watchtower on the hill. The tower pulls strongly, but shrubs (1080-1490, 780-920) close the ground route to it, so I do not know how to go there.
- Light: noon sun high from the left/behind. Rain: warm building against cool sky, very clear. Night: lantern on the building and tower.
- Wrong: the paved foreground is over a third of the picture and holds nothing. The rubble wall (1480-1690, 660-950) has stones pulled into tall vertical strips. Two loose dark dashes sit on the left plaster (70-130, 795-860). The brick patch at left has the same tiny brick. Some window papers at night stay cold white beside warm ones (430-510, 370-470). The hole in the right wall shows a bright cut-out of water and a stand.

#### SJ-03-water
- Place: covered garden walk with a round window towards water.
- People: stroll, sit, look out.
- Next: right, through the end of the walk to the garden and bridge; the round window makes me want the water.
- Light: noon sun from the left/behind with a clear roof shadow. Rain: grey sky and good puddle reflections. Night: no source at all.
- Wrong: the rails and a post cross the round window, spoiling the one picture the place was built for. The same pair of broken plaster patches. The pale tapered tub at right (2145-2175, 700-805) looks unfinished and is the brightest object in the garden. In rain the sheltered strip is about as pale as open ground. Wet slab joints break into dashed white lines (2100-2400, 1010-1110). Night has no lamp, so no reason to enter.

#### SJ-04-court
- Place: front steps and closed doors of a formal hall, clearly a martial school (staves, training jackets).
- People: arrive, hang coats, train.
- Next: up the steps through the centre doors. Unmistakable.
- Light: noon under deep eaves; rain and night from two hanging lanterns. The lanterns are where the light is.
- Wrong: at noon the building is nearly black-brown while window papers are flat bright cream, as if they were boards or lit from inside. In rain, gold flakes with hard edges sit on the steps (900-1290, 1165-1290). Lamp light brings out large scalloped gouges on joinery panels (540-1500, 710-870) that vanish at noon. The hanging jacket (2350-2490, 560-755) is a stiff cut-out. The steps show little wear in the centre.

#### SJ-04-hall
- Place: training hall with calligraphy, drum, staves, mats, incense.
- People: practise, bow, rest. Two staves and sashes left on the floor suggest a pause.
- Next: to the calligraphy dais; no exit is visible from here.
- Light: noon from high barred windows; rain and night from one lantern at left.
- Wrong: the lantern favours a corner and leaves the calligraphy, the subject, in the dark at night. Mats (0-760, 960-1240) have smeared brown blotches, not a woven surface. At noon the floor joints are pale lines, brighter than the boards. A thin bright gap runs under the left skirting (0-560, 880-980). In rain, broken blue-white lines show between roof boards (760-1260, 0-60). Sashes are flat ribbons. The calligraphy backing has a cloud-like repeated stain.

#### SJ-04-open-exit
- Place: the same hall from inside, looking out through sliding or hinged doors.
- Next: straight out into the court. The strongest composition in the set.
- Light: noon from outside; rain and night from porch lanterns, with believable door shadows on the boards.
- Wrong: at noon the court is nearly white and thin, while the hall is grey. The court view ends on the broken wall and a walk post, with the round window cut off by the jamb. At night one small square on the left screen glows alone (530-572, 465-520). Porch lamps light the inside more than the inside lights itself. The wide bare floor has no training marks.

#### SJ-04-south
- Place: another side of the training hall, with wooden dummy, striking post, tea and staves.
- People: hit posts, drink tea, rest. Clear.
- Next: the doorway at far right; at night it is black.
- Light: high louvres at noon, two sun flecks on the floor; one lantern later.
- Wrong: dummy and striking post stand clean and unworn at contact points. Mat texture smeared. Gap under the skirting at the right (1920-2380, 1120-1180). The post stands close in front of a bench and blocks it. Plaster is again large and evenly blotched. Night leaves a third of the frame near black.

#### customs-canopy
- Place: official weighing or registry table in front of a large public building, cargo waiting.
- People: queue, declare goods, read notices. The best explained work place.
- Next: to the desk, then to the lit doors in rain and at night.
- Light: noon sun from upper left/behind; rain and night from porch lanterns.
- Wrong: the awning is saturated yellow at noon and turns pale pink-white in rain (705-1860, 380-515). Wet cloth should darken. The cloth is a thick stiff shell with a few poly-line waves. A line of grass blades grows out of the face of solid slabs (920-1700, 1370-1430). The same strapped box, cart and sack repeat across the frame. The big slab field at right has a mechanical stagger. No records, coins, scale or open ledger can be read on the desk. The canopy desk has no lamp at night.

#### market-lane
- Place: shop-front selling green ceramics beside a paved lane, leading to a stepped bridge and houses on a rock terrace.
- Next: down the lane and over the bridge to the watchtower. Very clear and inviting.
- Light: noon sun from the right/behind; rain and night from inside the shop. Rain is the most beautiful frame here.
- Wrong: in lamp light the near column (1660-1870, 0-1250) grows huge fish-scale gouges that were invisible at noon. The ceramics have cloudy patches like painted stone and visible polygon edges; the dish has black squiggles like cuts. Only six kinds of stock for a whole counter. In rain the gravel has white frost-like patches (1000-1170, 1040-1130). Broken slabs lie on the gravel like loose biscuits. A market lane has one shop, one stall edge and no trade. Bottom frame edge cuts a large broom bundle.

#### wharf-quay
- Place: warehouse quay with barrels, bales, sheds and a drying sail or matting.
- People: unload, store, stand guard.
- Next: up the middle between goods to the big shed, with the tower beyond.
- Light: noon from the left/behind; rain and night from one hooded wall lamp with a believable shadow and puddle reflection.
- Wrong: no boat, mast, crane or water is readable, so it is a storage yard more than a quay. Clouds are dragged into radial smears (930-1900, 0-420). Barrels are stacked three high on their sides on two little blocks and would roll. Bales are one flat colour, soft and blocky. A fresh orange-brown wall post at top left (305-350, 0-215) does not match any other timber. Hanging mats at left look like padded, mottled board. Big shed front is a black mass at every hour.
