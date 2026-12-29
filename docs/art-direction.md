# The Winds of Murim — Art Direction

**Wind over the fields, rain under the eaves** · 25 December 2026 · [DEC-164–165](decisions.md#world-art-direction-and-shuangjin-redesign) · [DEC-167](decisions.md#visual-production-contract) · [DEC-169](decisions.md#character-direction)

[Interactive comparison](references/art-direction/index.html) · [Field and street studies](#2-visual-thesis) · [Shuangjin plan](atlas/cities/shuangjin/README.md) · [Reference research](references/art-direction/research.md) · [Yunchuan atlas](references/Yunchuan-Map.png) · [Review criteria](#13-visual-review-criteria)

## 1. World direction

*Phantom Blade Zero* is the primary visual reference for the grounded world. The two owner-supplied views define the range. Give the player the solitude of a long journey and the tension of turning a blind corner. The [Vision](vision.md) and [Roadmap](scope.md) keep Yunchuan seamless, inhabited and open to exploration. The [Garden of Immortals](#garden-of-immortals) defines the Radiant Celestial Courts above Rime Peak.

Judge the world at shoulder height, with a 2–6 m view of the character. Carry the same identity into furnished rooms, rooftop routes and continental vistas. The [lighting standard](visual-fidelity.md) defines the stages of visual review.

### Production requirements

Use the two views below to judge relationships between shapes, light and movement. Carry those relationships across the entire walk, including the unplanned turn back. The [research and adoption map](proposals/phantom-blade-zero.md#what-is-binding) explains the choices.

- **Give the eye a path.** A near edge frames the traveller, a quieter band makes the next step legible and a distant shape gives direction. At a blind corner, reveal the safe turn before revealing the destination. Indoors, a lit work surface or a view through the next opening can take the place of the skyline.
- **Keep colour local.** In rain, leave shadow cool enough to separate wet stone from dry timber. Reserve warmth for a place someone uses. In open country, let grazing light catch a narrow strip of grain or water while the shaded earth keeps its own colour. Preserve the difference at neutral noon and when turning away from the light.
- **Let the place explain itself.** Tie the skyline, an ordinary building bay and a hand-sized detail to the same local work or custom. A port hoist, a loading recess and a rope-polished sill tell one story. Give each region its own evidence. Its identity must survive an unlit landmark, a change of season and the return approach.
- **Keep movement connected.** Show a gust arriving across exposed surfaces, then the delayed response of heavier cloth and reeds. Let walls break the gust and shelter stop the rain. In combat, protect the space around the weapon and the next foothold through the same changes of light and weather.

**Target baseline vs. current baseline.** This guide defines the **target baseline** for Yunchuan: the two *Phantom Blade Zero* grounded reference views ([ART-RULE-001](decisions.md#art-sourcing-rules)), the Garden of Immortals ([DEC-166](decisions.md#yunchuan-atlas)), Dark wuxia ([DEC-169](decisions.md#character-direction)), the Hollow Sun ([DEC-168](decisions.md#the-vermillion-deep)), and three-stage cultivation. No world or city build has locked a packaged **current visual baseline** yet; [visual fidelity](visual-fidelity.md) tracks matched build controls and open reviews. For human characters, the [character model minimum](character-model-standard.md) and [character baseline](character-baseline.md) separate the *Phantom Blade Zero* target baseline from the current non-regression baseline (`98285c04b` plus the 27 December 2026 raised floor). See [Target and current baselines](decisions.md#target-and-current-baselines).

## 2. Visual thesis

**The wind reaches you before you see where it came from.** A hem lifts, shutters tap, a strip of water turns silver. Round the corner and the harbor is suddenly in front of you. Use the same gust across cloth, reed heads, loose paper and the water surface. Let buildings interrupt it. At a sheltered desk a half-unrolled tally stays still.

### Open country · Goldrice after a shower

[Phantom Blade Zero · Low sun](references/visual-fidelity/field.webp) · [Lighting comparison](references/visual-fidelity/index.html#field)

![A traveller leaves the dark sluice for a wind-swept paddy. The path turns at a plank crossing and the port recedes into haze.](references/art-direction/goldrice-wind.png)

Keep a low, irregular field edge close enough to brush the traveller. A dry ridge cuts through the grain to a working crossing. Beyond it, let the horizon stay empty on either side of a single distant shape. Backlight catches seed heads and the thin waterline. Leave the underside of the crop cool. The warmth belongs to the hour and harvest. In spring, flooded terraces carry the same line.

### Enclosed city · Shuangjin in rain

[Phantom Blade Zero · Rain street](references/visual-fidelity/street.webp) · [Lighting comparison](references/visual-fidelity/index.html#street)

![A martial traveller approaches an open practice yard between wet tile roofs, a broken reflection and two red lamps at a dry doorway.](atlas/cities/shuangjin/images/shuangjin-rain.png)

Overlap dark eaves at unequal heights. Give the near wall enough weight to hide the next street, then cut it short so the player can see a pale way out. A scuffed practice wall gives a blade room to read. Water catches in the joints near the gutter. A pair of red lamps draws the eye to a recessed room where someone has stayed late. From inside, the brightest shape is the way back out.

These original **concepts** use a traveller for scale. They leave character design, tower construction and exact sightlines to the production team. [Image notes](references/art-direction/prompts.md)

## 3. Cultural and stylistic foundation

- Follow [DEC-016](decisions.md#vision-decisions): an original fictional martial world with the historical-China visual influence established in the Vision. Do not introduce real dynasties, historical figures, named historical places, or another game's factions and stories.
- Express martial and urban society through credible Song/Jiangnan-inspired port and valley timber joinery, courtyards, training halls, tea culture, disciplined clothing, and recognizable faction motifs. The title's *Murim* identity does not authorize substituting Korean architectural or costume traditions for the approved visual foundation.
- Grounded environments use credible construction, naturalistic material response, and inhabited wear visible at arm's length—mortise-and-tenon joinery, damp masonry near canals, worn floorboards, stacked tea chests, hanging signboards, and lantern soot. Stylization serves atmosphere and readability rather than turning the world into caricature.
- Avoid generic European castles, unrelated fantasy armor, and undifferentiated mixtures of cultural motifs. Reference research must identify what a motif contributes before incorporating an original interpretation.
- Buildings, costume details, and symbolic marks in concept images are illustrative until developed and reviewed as original designs.

## 4. Camera and visual hierarchy

The active gameplay view is **third-person over-the-shoulder eye level (`2–6 m` behind the protagonist)**, supplemented by close interior navigation, rooftop *qinggong* lines, waterway travel, and high-altitude vistas ([DEC-093](decisions.md#open-world-pivot-decisions-v020)). Exact FOV, spring-arm tuning, and rendering settings belong to version technical specs.

| Viewing context | What should read first | Supporting detail |
|---|---|---|
| Street & over-the-shoulder (`2–6 m`) | Protagonist silhouette/costume, street depth, shopfronts and open doorways, NPC posture/role, navigable alleys and stairs | Material wear, joinery, hanging banners, damp stone, wet/dry material response, props |
| Walk-in interiors (`1.5–5 m`) | Room purpose (teahouse, guildhall, dock warehouse, residence), light pools from windows/lanterns, stairs and sightlines, clear movement lanes | Furnishing craft (screens, tables, tea sets, scrolls, shelves, textiles), interior soot/wear, warm bounced light |
| Rooftop & *qinggong* lines | Traversable roof ridges, eaves, bridges, balconies, canals, and vertical landmarks guiding line-of-sight | Glazed/clay tile rhythm, courtyard gardens below, distant city districts and waterfronts |
| Continental & celestial vistas | Regional landforms (river delta, terraces, karst spires, alpine peaks), city skylines (**Shuangjin**, **Lantern Ward**, **Danyang**), and suspended pale-stone Celestial Courts | Atmospheric perspective, valley mist, seasonal foliage shifts, subtle celestial gold geometry |

Compose signage, eaves, foliage, and interior props so doorways, staircases, alleys, and combat sightlines stay immediately legible. Broad form and value separation still govern before micro-detail; eye-level craftsmanship enriches close inspection without turning frames into visual clutter.

Celestial structures must remain intelligible both when gazed up at from mortal streets and when traversed up close. Overlapping floating terraces need clear spatial separation; luminous effects must never wash out the player, enemies, or walkable surfaces.

## 5. Landscape, cities, and settlement composition

The [Yunchuan atlas](references/Yunchuan-Map.png) follows **The River That Climbs** from the delta ports and terraced paddies to the alpine passes. A winding river crosses the wooded foothills between Danyang and Reedmere. Above Snowmelt Abbey and Rime Peak, the floating gardens share the same cloud banks as the mountains ([DEC-166](decisions.md#yunchuan-atlas)).

### Build a journey in both directions

1. **Show a destination early.** Pick a silhouette that belongs here and can be reached. Show part of it from a bend or saddle. Keep the ground ahead readable even when cloud hides the skyline.
2. **Give the player a choice.** Let the ridge show the plan, the street show who controls it and the water expose the foundations. Rejoin at a recognizable feature. Protect continuous travel outside the composed view.
3. **Change the scale.** Pass through a short shadow or a fold in the ground and emerge into room for a duel, a crowd or a long view. Offset the exit when the next destination would otherwise be visible for the entire walk. Save long straight approaches for a deliberate show of power.
4. **Give the return a different landmark.** Turn at the destination. The ferry sail, split pine or kiln smoke should now lead home. Never depend on a scripted camera, a permanent sunset or a single approach.

| Region | What closes the view | What opens it |
|---|---|---|
| Goldrice, Reedmere, Plum Ferry | Sluice, reed bank, ferry shed | A low crossing and reflected sky. Distinguish cultivated rows, irregular marsh and working pier. |
| Foxglove Wood, Peach Vale | A shaded river bend or orchard wall | A cool forest clearing or blossom above a cut bank. |
| Shuangjin, Lantern Ward, Danyang | Freight sheds, stacked waterfront galleries or successive gates | Two crossings around the island market, harbor lights across open water or a formal court aligned through the capital. |
| Mulebell, Bellwater, Saltwind Fort | Pack train cut, millrace wall or windbreak | A saddle, a broad water basin or a single bastion above bleached flats. Let dust replace coastal mist. |
| Thread Pass, Widow’s Span, Heaven’s Lock | A rock shoulder, bridgehead or narrow stair | A slit of sky, a glimpse of water far below or the first clear view of the upper pass. |
| Rime Peak, Snowmelt Abbey, Redleaf Hall | Snow shelf, cloister shadow or dark wet rock | Cool light across a cornice, a warm inhabited threshold in snow or copper leaves against falling water. |
| Cloudstep Hall, Mirror Pools, Sunken Court | Karst pillar, low bank or chasm rim | A sky bridge in profile, a still doubled skyline or a descending sequence of roofs below the player. |
| Radiant Celestial Courts | A low gallery under flowering branches | A moon bridge crosses the lotus pools. Beyond its parapet, waterfalls disappear into cloud above the snow. |

Use the [20 selected directions](atlas/area-studies/README.md#selected-directions) for the dominant silhouette, material and movement at each destination outside [Shuangjin](atlas/cities/shuangjin/README.md). The [visual index](atlas/area-studies/index.html) shows the selected compositions and preserves two alternatives per place. Take dimensions and circulation from the [measured plans](atlas/README.md).

Use the [micro-life study](atlas/micro-life/README.md) to carry each composition into ordinary work, animal behaviour and weather. At [Thread Pass](atlas/micro-life/index.html#TP.D1), a shoulder cuts off the last daylight. The rope lifts when the far carrier steps off. Even with the crossing empty, a fresh lining in the worn notch tells you what passes through.

In Lantern Ward, workaday shadows on translucent doors lead to the puppet screen at [Tide Stage](atlas/area-studies/index.html#LW/D2). In Danyang, a dark roof edge repeats in the lines of a copyist’s shelves on [Petition street](atlas/area-studies/index.html#DY/D2). High above them, [Rime Peak](atlas/area-studies/index.html#RP/H3) and the [Radiant Celestial Courts](atlas/area-studies/index.html#RC/H4) share a sightline. Look up along a rising blossom and back down between two strands of falling water.

## 6. Architecture, interiors, and materials

Grounded architecture uses weathered timber, earthy mineral plaster, grey clay roof tile, and hand-dressed stone foundations. Civic guildhalls, teahouses, imperial *Yamen* compounds, and sect halls elevate this vocabulary through broader curved roof profiles, heavier dougong bracketed eaves, formal courtyards, raised stone plinths, and restrained cinnabar lacquer accents.

### Seamless interiors (DEC-088)

Every standing building opens into furnished rooms without a loading transition. Align doors, shutters, stairs, galleries and balconies so daylight, weather and lamp light respond to the same openings. Give landmarks unique plans and furnishings. Vary modular rooms by trade, household and use.

Leave at least 1.6 m at doorways, 2 m across main corridors and stairs, and 3.2 m of ceiling height. Test the shoulder camera and a weapon sweep indoors. Continue *qinggong* lines over eaves and roofs.

| Material | Visual role | Eye-level & distance treatment |
|---|---|---|
| Timber | Structure, piers, joinery, furniture | Credible wood grain, mortise joinery, salt/rain weathering near docks, warm oil sheen on interior beams and tables |
| Plaster | Quiet wall planes and daylight bounce | Earthy off-white and mineral limewash; damp tide-marks, peeling edges, and subtle soot near hearths/lanterns |
| Roof tile | City skyline and *qinggong* ground plane | Grey clay tile families with crisp ridge silhouettes up close and coherent massing across vistas |
| Stone | Embankments, bridges, flagstones, plinths | Dressed ashlar, moss in damp joints, worn footstep polish on steps and canal bridges |
| Cloth & paper | Character garments, awnings, lattice windows, banners | Readable weave and layered folds at `2–6 m`; warm translucent glow on oiled-paper screens and lanterns at dusk/night |
| Bronze & iron | Hardware, shrine braziers, weapons, ritual craft | Aged patina, forged edge contrast, deliberate ritual inscriptions; selective specular response rather than uniform chrome |
| Cinnabar lacquer | Formal pillars, guild/sect trim, shop sign accents | Muted weathered vermilion on focal timber elements; restrained so streets stay grounded rather than uniformly red |
| Pale stone | Harbor shrine foreshadowing & celestial courts | Broad warm-ivory limestone/marble planes with carved relief, credible weight, and subtle weathering |
| Gold accents | Celestial ornament and focal emphasis | Selective aged metal ornament; clearly distinct from emitted amber-jade/gold formation light |

Show the load path from roof to ground. Let light catch a dressed corner and fall into a joint. Place wear where hands, wheels, rain or repairs would leave it. Check the same surface dry, wet and drying. Grain, weave and tile seams must resolve into stable masses as the player backs away. Reject uniform edge damage, repeating stains and sparkling detail that hides the tread.

Increasing sect and celestial grandeur preserves recognizable roof profiles and timber construction while expanding formal terraces and pale-stone court architecture. Celestial pavilions remain unmistakable descendants of grounded halls.

## 7. Palette, light, weather, and seasons

Use the [lighting and atmospheric depth standard](visual-fidelity.md) for grounded world lighting. The [measured reference board](references/visual-fidelity/index.html) pairs each Phantom Blade Zero screenshot with its Murim concept. It includes the sampling tool for new low-sun and rain-street views.

Use **dark against light outdoors and light inside dark at shelter**. In rain let the broadest light come from the sky. Soft silver edges pick out wet tiles, shoulders and stair noses. Keep the background mountains lighter and less detailed than the nearest roofs. Localise bright rain streaks against shadow. Vary stone roughness with drainage and traffic. Only depressions hold a mirror. Reserve red paper for consequential thresholds, with a dimmer amber source inside. Dry midday should still show the composition with every lamp off.

Preserve continuous Dawn, Day, Dusk, and Night lighting plus dynamic seasonal variation (`Spring`, `Summer`, `Autumn`, `Winter`) with regional/altitude climate bias across Yunchuan ([DEC-092](decisions.md#open-world-pivot-decisions-v020)).

Daylight should illuminate street depth, interior thresholds, and waterfront reflection clearly. Night and bad weather shift mood dramatically while maintaining playable third-person readability via moonlight, skylight bounce, brazier/lantern pools, and wet-surface specular cues. Mist, rain, and snow frame vistas and deepen atmosphere without blinding close-range navigation or combat.

## 8. People, characters, and faction identity

**Dark wuxia** governs every human character ([DEC-169](decisions.md#character-direction); Hua Yan's `v0.3.0` costume stays locked unchanged under [DEC-173](decisions.md#playable-hero)). Take the mood from the situation, the dyes from dark matte cloth, and wear from the person's work. Follow the [character guide](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md) for acting, palette and costume. Judge the finish against the [character target baseline](character-model-standard.md#target).

Human characters use **realistic human proportions** built for **eye-level third-person inspection (`2–6 m`)** with credible layered tailoring, readable cloth folds, hair cards/strands, and clean martial silhouettes ([DEC-093](decisions.md#open-world-pivot-decisions-v020)).

- **Every role.** Apply the [character model minimum](character-model-standard.md) (the current non-regression baseline) to every new model, revision and variant. Even a passer-by must hold up beside the repaired Shuangjin residents at close range. For a playable character, principal or featured close-up, also compare the face, hair, costume and attachments with the repaired Hua Yan. The proportions here apply to people. Non-human designs retain their approved anatomy and meet the same standard of finish.
- **Protagonist:** Keep daylight between elbow and weapon, separate the head from roof edges and break up the back with a different cloth weight. In shadow, let a wet shoulder seam catch the sky. In silhouette, keep the feet and weapon hand visible through the turn. Hero-grade layered *Jianghu* attire (starting grounded practical traveler/martial robes, expanding across origins, faction attire, and high-realm ceremonial vestments), retaining full close-up cloth/hair/surface fidelity.
- **Port folk & townspeople:** Dockworkers, boatmen, merchants, teahouse hosts, and artisans in practical shorter layers, hemp/indigo/earth-tone dyes, straw hats, aprons, and lived-in wear.
- **Imperial *Yamen* constables & guards:** Disciplined dark slate/iron-trimmed tunics, distinctive headgear, waist tokens, and formal polearms/sabers that read instantly during street chases.
- **Port syndicates & *Jianghu* wanderers:** Distinct regional silhouettes, sashes, weapon wraps, and restrained guild emblems rather than neon color-coding.
- **Sect disciples & elders:** Coherent faction livery (such as cream, muted cinnabar, and warm-ivory layers for standard orthodox courts, varying organically across Snowmelt Abbey, Redleaf Hall, Cloudstep Hall, and Sunken Court). Rank reads through cut, layering, tailoring, and bearing—never glowing gear or universally elderly faces.

Check the unfamiliar figure from behind and in profile. The cut of the coat, carried load, weapon position and bearing must distinguish a worker from a fighter before a badge or colour becomes visible. Keep this distinction in a crowd and as the figure crosses a bright opening into shade.

### Sea demons of the Vermillion Deep

Sea demons are **non-humanoid**. Avoid starting with a human figure and adding marine features. The body plan should read as non-humanoid in a distant silhouette, a crowd and a close encounter.

Under [DEC-168](decisions.md#the-vermillion-deep), species and distribution remain open. Use the [Hollow Sun studies](atlas/south/art.md) for light, depth and scale. Leave body dimensions, movement, tools and the fit of a dwelling to its occupants open until the inhabitants are chosen. Then test an unadorned silhouette turning, communicating and completing an ordinary task underwater. Its anatomy should explain the movement with costume, captions and effects hidden.

## 9. Three-stage cultivation language

Under [DEC-179](decisions.md#cultivation-systems-expansion) ([world presentation and VFX](cultivation/world-presentation-and-npcs.md)), visual escalation introduces unmistakable *xuanhuan* spectacle from Realms 3–4+ while preserving grounded readability, reduced-effects clarity, and dark-doorway exposure balance ([DEC-167](decisions.md#visual-production-contract), [visual fidelity](visual-fidelity.md)).

### Stage 1 — Grounded *wuxia* (Realms 1–2)

Martial life is expressed through athletic posture, steel weapons, clothing motion, timber architecture, and physical environment interaction. Grounded *qi* and *qinggong* effects emphasize crisp wind-streaks, dust/water ripples, taut muscle, labored breath, and blade-flash readability without continuous glowing auras.

### Stage 2 — Visible *xuanhuan* cultivation (Realms 3–4+)

At a shrine let the wind fall away, then let a single ribbon pull upstream against the flow. A carved bronze channel catches that reversal in a line of light. From **Realms 3–4 onward**, clear *xuanhuan* spectacle enters active combat and rituals: localized amber-jade markings and controlled lines of light tied directly to practitioner, weapon, or ritual object; visible qi shrouds and armor; glowing resonance halos and rings; elemental shrouds; hardened metallic body mantles; and crisp Dao Domain boundaries. Stone, timber, and cloth remain clearly visible beneath the light, and attack telegraphs, exits, and Phantom Art physical clues stay legible on Epic and Low with reduced effects and across dark doorways.

### Stage 3 — Celestial *xianxia* / *xuanhuan* (Realms 7–9)

#### Garden of Immortals

The **Radiant Celestial Courts** occupy a floating garden above Rime Peak. From below, recognize the spreading crown of an ancient peach tree on one side and the swept roofs of the main hall on the other. Leave a band of air under the island. Let waterfalls from its lotus pools disappear into the clouds that wrap the summit.

On the island, follow a shaded gallery onto a pale stone moon bridge. Keep the tread edge visible against the water and the gaps between pavilion terraces. Use sage roof tiles, dusty pink blossom, warm ivory stone and blue-green water. Pick out ridge ornaments in aged gold. Keep the strongest light at the sanctuary doors. In ordinary weather, let the stone, falling water and cloud catch daylight without glowing outlines, constant rays or glitter.

From **Realms 7–9**, radiant formations escalate into organized celestial gold geometry with controlled amber-jade continuity from Stage 2. Sky-splitting breakthroughs, 6- and 9-wave heavenly tribulations, and peak *xuanhuan* phenomena follow this luminous language while keeping exits, attack timing, and foreground silhouettes legible with effects reduced. Cosmic-ink vapor and constellation-covered dark crags remain excluded. No external game is approved as the celestial style target ([ART-RULE-004](decisions.md#art-sourcing-rules)).

## 10. Combat, traversal, and motion

Third-person combat and traversal retain the same naturalistic material and lighting grammar as street exploration:

- **Grounded *wuxia* motion:** Crisp footwork, readable weapon arcs, sparks and micro-hitstop on timed deflections/parries, reactive cloth and hair physics, and athletic *qinggong* rooftop leaps and wall-runs.
- **Water & mount motion:** Credible riverboat wakes and motion on canals and clean rider-mount silhouettes along coastal and mountain roads.
- **Escalating *xuanhuan* spectacle:** Flying-sword arrays, spirit relics, tribulation lightning, and celestial techniques scale dramatically in spectacle while preserving clear combat telegraphs and foreground readability—higher cultivation never reduces the screen to opaque particle noise.

**Read the exchange at playing speed.** Show the weight shift before the strike, the planted foot at contact and the recovery into the next choice. A deflection redirects the weapon. An evade moves the body clear. Both must read with effects reduced. Cloth and hair follow the change of direction without covering the hand. With effects restored, time a flash, spray or spark to contact and clear it before the next cue. Keep control through the exchange, including near a wall or low lintel.

## 11. Interface appearance

Preserve the approved **translucent sumi-ink lacquer (`#1E1C1A`) and Song xuan-paper** visual language (`Kaisei Tokumin` display + `Source Sans 3` body typography, restrained cinnabar seal accents, non-color accessibility states; [DEC-042](decisions.md#v010-decisions), [DEC-064](decisions.md#v014-decisions)), reshaped into a minimal open-world third-person HUD ([DEC-093](decisions.md#open-world-pivot-decisions-v020)):

- **Hero view** uses [Lotus Guard](specs/p2-2-cultivation-paths.md#art-requirements) in the lower left, with no minimap or compass. Eight ivory petals and a fine outer rim show health. A drop, spark and eye distinguish the red Blood Essence, blue Essence and purple Soul Essence tracks. The guard stays visible through movement and stops, even at full health.
- **Inspection view** retains the calendar and weather badge and the compass ribbon. Combat controls and martial arts slots belong to later work.
- **World-space & modal UI:** Crisp `[E]` interaction prompts (`Open Door`, `Speak`, `Board Boat`), clean fullscreen Yunchuan atlas map, and `F10` HUD-off photo mode.

Keep body text legible and reserve decorative calligraphy for display headers and title marks. Check the live HUD over pale sky, wet paving and a dark interior. Prompts and combat state must remain readable without covering the opponent, weapon hand or step. Use HUD-free views to diagnose composition. Judge play with the actual HUD visible.

## 12. References and ownership

- Use the [field and street research](references/art-direction/research.md) for grounded spatial design, light, weather and material response.
- Study *Grand Theft Auto* and *Cyberpunk 2077* for street density, navigation and transitions between city and wilderness. Keep architecture and dress grounded in Yunchuan.
- Use the [atlas](references/Yunchuan-Map.png) for the Courts’ silhouette, palette and relationship to the peaks. The [earlier study](references/art-direction/radiant-celestial-courts.png) still informs stone carving, joinery and architectural scale. See the [image notes](references/art-direction/prompts.md#garden-of-immortals).

Follow the [art sourcing rules](decisions.md#art-sourcing-rules) and record shipping rights in the [art ledger](../ArtSource/ART_README.md).

![Yunchuan atlas showing 20 continental locations and the Radiant Celestial Courts floating above Rime Peak.](references/Yunchuan-Map.png)

<a id="14-visual-review-criteria"></a>

## 13. Visual review criteria

Use the [staged lighting checks](visual-fidelity.md#required-visual-checks) for each location. Test form and air first, then materials and shelter. Final acceptance requires the playable camera, motion and independent packaged review. Pixel measurements are diagnostic only.

Review the following at [both required presets](decisions.md#performance-requirements).

- Hide the HUD and remove colour. Can the viewer find the route, the next choice and a distant anchor? Walk the reverse route, then try it from the highest accessible line. Does each reveal something different?
- Compare the open and enclosed views in rain and in clear daylight. Can a viewer locate the shelter, trace the runoff and read the wind without relying on the sky or on particles? Check a dark costume against both polished stone and deep shade.
- Inspect a weak approach, an ordinary room and a working edge in every zone. Check construction, repair and interrupted activity at 3, 2, 1 and 0.5 m. Independent packaged review remains necessary. See the [city life contract](city-life-contract.md).
- Do streets, doorways, stairs, furnished interiors, and rooftop lines read clearly from the `2–6 m` third-person camera across Dawn, Day, Dusk, Night, weather, and seasons?
- Do seamless walk-in interiors feel genuinely inhabited and architecturally consistent with their exteriors—with zero lighting leaks, floating props, or cramped camera-clipping rooms?
- Can you read a person's role from behind with colour removed and the prop put down? Does every model meet the [matched-view checks](character-model-standard.md#matched-views) on its own and in its group? Record failures per character and view.
- With effects turned down, can you still identify the Courts by the peach canopy, terraced halls and falls above the ridge? Do bridge edges and moving figures remain clear against the clouds?
- Does the sumi-ink HUD support exploration and combat without obstructing the world?
- Are all new assets within the approved inventory, with original or documented commercial-licensed provenance?

[Approval and ownership](decisions.md#standing-rules)
