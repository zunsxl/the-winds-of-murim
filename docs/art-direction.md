# The Winds of Murim — Art Direction

**Wind over the fields, rain under the eaves** · 24 December 2026 · [DEC-164–165](decisions.md#world-art-direction-and-shuangjin-redesign)

[Interactive comparison](references/art-direction/index.html) · [Field and street studies](#2-visual-thesis) · [Shuangjin plan](shuangjin-art-direction.md) · [Research and game captures](references/art-direction/research.md) · [Yunchuan atlas](references/Yunchuan-Map.png) · [Review criteria](#14-visual-review-criteria)

## 1. Authority and decision status

*Phantom Blade Zero* is the primary visual reference for the grounded world. The two owner-supplied views define the range. Give the player the solitude of a long journey and the tension of turning a blind corner. The [Vision](vision.md) and [Roadmap](scope.md) keep Yunchuan seamless, inhabited and open to exploration. Its high realms retain the original *Radiant Celestial Courts*.

| Topic | Selected direction |
|---|---|
| Coverage | Full grounded-to-celestial visual arc across Yunchuan's 21 locations and suspended Celestial Courts |
| Camera & scale | Third-person over-the-shoulder (`2–6 m`), 100% enterable furnished interiors, rooftop *qinggong* lines, and panoramic vistas ([DEC-088](decisions.md#open-world-pivot-decisions-v020), [DEC-093](decisions.md#open-world-pivot-decisions-v020)) |
| First city (`v0.2.0`) | **Shuangjin** — grounded Song/Jiangnan multi-tier canal-port across 6 districts, weathered timber wharves, stone embankments, arch bridges, guildhalls, teahouses, courtyard lanes, and harbor shrine ([DEC-089](decisions.md#open-world-pivot-decisions-v020)) |
| Architecture & interiors | Grounded timber, plaster, grey tile, stone foundations, restrained cinnabar lacquer; 100% seamless zero-loading walk-in interiors (bespoke landmarks + varied modular furnished room kits) ([DEC-088](decisions.md#open-world-pivot-decisions-v020)) |
| Palette and light | Cold slate, wet timber and pearl sky with small red or amber lights under cover. In open country, copper light grazes straw and water above cool earth. |
| Characters | Realistic human proportions with close-up hero cloth/hair/surface fidelity; grounded port folk, constables, guild/syndicate members, sect disciples, and elders |
| Mystical cultivation | Ordered amber-jade inscriptions and localized formations embedded in stone and bronze ritual craft |
| Celestial world | Pale-stone floating courts and terraces, familiar pavilion roofs, selective gold ornament, radiant geometry, and soft cloud |
| Interface | Translucent sumi-ink lacquer (`#1E1C1A`) & Song xuan-paper third-person open-world HUD (ink-wash minimap, heat seal, auto-fading combat bars, compass, interaction prompts) ([DEC-093](decisions.md#open-world-pivot-decisions-v020)) |
| Seasons and weather | Dynamic Dawn/Day/Dusk/Night, 4 seasons with regional/altitude climate bias, and 4 weather states across open streets, waterways, and vistas ([DEC-092](decisions.md#open-world-pivot-decisions-v020)) |

Approved defaults: realistic human proportions, readable typography without decorative body text, identity/status never communicated by color alone, and eye-level + interior + vista visual review at the `Epic` `2560×1440` sign-off preset ([DEC-093](decisions.md#open-world-pivot-decisions-v020), [DEC-161](decisions.md#performance-requirements)).

## 2. Visual thesis

**The wind reaches you before you see where it came from.** A hem lifts, shutters tap, a strip of water turns silver. Round the corner and the harbor is suddenly in front of you. Use the same gust across cloth, reed heads, loose paper and the water surface. Let buildings interrupt it. At a sheltered desk a half-unrolled tally stays still.

### Open country · Goldrice after a shower

![A traveller leaves the dark sluice for a wind-swept paddy. The path turns at a plank crossing and the port recedes into haze.](references/art-direction/goldrice-wind.png)

Keep a low, irregular field edge close enough to brush the traveller. A dry ridge cuts through the grain to a working crossing. Beyond it, let the horizon stay empty on either side of a single distant shape. Backlight catches seed heads and the thin waterline. Leave the underside of the crop cool. The warmth belongs to the hour and harvest. In spring, flooded terraces carry the same line.

### Enclosed city · Shuangjin in rain

![A martial traveller approaches an open practice yard between wet tile roofs, a broken reflection and two red lamps at a dry doorway.](references/art-direction/shuangjin-rain.png)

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

The continental setting is **Yunchuan ("The River That Climbs")** ([docs/references/Yunchuan-Map.png](references/Yunchuan-Map.png), [DEC-087](decisions.md#open-world-pivot-decisions-v020)), spanning coastal delta ports, terraced paddies, bamboo foothills (`Home Valley`), a walled inland capital (`Danyang`), alpine snow peaks (`Snowmelt Abbey`, `Rime Peak`), autumn waterfall cliffs (`Redleaf Hall`), arid mesas (`Saltwind Fort`), and western karst spires and chasms (`Cloudstep Hall`, `Sunken Court`).

### Build a journey in both directions

1. **Show a destination early.** Pick a silhouette that belongs here and can be reached. Show part of it from a bend or saddle. Keep the ground ahead readable even when cloud hides the skyline.
2. **Give the player a choice.** Let the ridge show the plan, the street show who controls it and the water expose the foundations. Rejoin at a recognizable feature. Protect continuous travel outside the composed view.
3. **Change the scale.** Pass through a short shadow or a fold in the ground and emerge into room for a duel, a crowd or a long view. Offset the exit when the next destination would otherwise be visible for the entire walk. Save long straight approaches for a deliberate show of power.
4. **Give the return a different landmark.** Turn at the destination. The ferry sail, split pine or kiln smoke should now lead home. Never depend on a scripted camera, a permanent sunset or a single approach.

| Region | What closes the view | What opens it |
|---|---|---|
| Goldrice, Reedmere, Plum Ferry | Sluice, reed bank, ferry shed | A low crossing and reflected sky. Distinguish cultivated rows, irregular marsh and working pier. |
| Home Valley, Foxglove Wood, Peach Vale | Bamboo, a shaded river bend or orchard wall | A pool below the spring, a cool forest clearing or blossom above a cut bank. Keep Home Valley unsettled. |
| Shuangjin, Lantern Ward, Danyang | Freight sheds, stacked waterfront galleries or successive gates | Two arms of a tideway, a band of harbor lights or a formal court aligned through the capital. |
| Mulebell, Bellwater, Saltwind Fort | Pack train cut, millrace wall or windbreak | A saddle, a broad water basin or a single bastion above bleached flats. Let dust replace coastal mist. |
| Thread Pass, Widow’s Span, Heaven’s Lock | A rock shoulder, bridgehead or narrow stair | A slit of sky, a glimpse of water far below or the first clear view of the upper pass. |
| Rime Peak, Snowmelt Abbey, Redleaf Hall | Snow shelf, cloister shadow or dark wet rock | Cool light across a cornice, a warm inhabited threshold in snow or copper leaves against falling water. |
| Cloudstep Hall, Mirror Pools, Sunken Court | Karst pillar, low bank or chasm rim | A sky bridge in profile, a still doubled skyline or a descending sequence of roofs below the player. |

### Shuangjin Port City Composition

[Rebuild Shuangjin around a freight island and two unequal crossings](shuangjin-art-direction.md). Approach from the estuary. A sheltered market on the island splits the view of the high bank. Cross north toward Customs or south toward the shrine and the martial quarter. A skiff goes underneath both. Lantern Ward remains across the channel. Establish the land and the views before placing individual lots.

## 6. Architecture, interiors, and materials

Grounded architecture uses weathered timber, earthy mineral plaster, grey clay roof tile, and hand-dressed stone foundations. Civic guildhalls, teahouses, imperial *Yamen* compounds, and sect halls elevate this vocabulary through broader curved roof profiles, heavier dougong bracketed eaves, formal courtyards, raised stone plinths, and restrained cinnabar lacquer accents.

### Shuangjin architectural variation

Use the [earlier craft studies](decisions.md#shuangjin-architectural-variation) as a palette. Mix surface treatments A–C (Fine Upkeep, Daily Trade, Canal Exposure) with frontage treatments D–F (Timber Arcade, Lime and Stone, Canvas Market). These letters belong to the material and frontage studies and are independent of the DEC-151 street views.

Keep regional joinery, roof profiles, material response and lighting consistent. Vary the frontage, ornament, furnishings and upkeep according to the occupants’ means and trade, the building’s age and repairs, and each surface’s exposure. A merchant can polish a counter daily while the canal stains the plinth below it.

| District | Suggested mix | Variation along the street |
|---|---|---|
| Twin-Ford Wharves & Timber Docks | Canal Exposure, Canvas Market, Daily Trade | A dry packing bench sits above tide-marked stone beside a repaired freight awning. |
| Canal Market & Arch Bridges | Canvas Market, Daily Trade, Timber Arcade | A cloth-covered stall shares a loading edge with a shaded timber shop. |
| Guild & Maritime Customs Quarter | Timber Arcade, Fine Upkeep, Lime and Stone | A carefully dressed exchange entrance leads to a worn dispatch counter. |
| Lantern & Grand Teahouse Street | Timber Arcade, Lime and Stone, Fine Upkeep | A polished staff rack sits under the eaves beside a band of practice wear. |
| Terraced Residential Lanes | Lime and Stone, Daily Trade, Canal Exposure | An irrigation channel darkens the garden wall below a dry ledge of sliced fruit. |
| Harbor Shrine & Signal Tower | Lime and Stone, Fine Upkeep, Timber Arcade | Wind wears the shelter posts smooth beside a freshly repaired watch shutter. |

These combinations are starting points. Any district can use all six treatments where local conditions support them.

### Seamless Walk-In Interiors & Furnishings (`DEC-088`)

- **Every standing building is walk-in ready:** Zero loading screens. Exterior doors, shutters, interior thresholds, stairs, upper galleries, and balconies align seamlessly between exterior shells and interior spaces so daylight, weather, and lantern bounce flow credibly across openings.
- **Bespoke landmarks + modular furnished archetypes:** Hero landmarks (Port Guildhall, Grand Teahouse/Inn, Martial Hall, Customs House, Canal Warehouse, Harbor Shrine & Signal Tower, Black-Market Den) receive unique architectural layouts and custom centerpiece props. Everyday merchant shophouses, dockside tenements, and residential courtyards are assembled from rich modular timber/plaster structural kits paired with varied furnished room presets (shop counter, tea parlor, study, bedroom, kitchen/hearth, storage loft) so every entered room feels genuinely lived-in.
- **Traversal & combat-ready metrics (`DEC-088`, `DEC-089`):** Every city structure enforces continuous *qinggong*-ready rooftop/eave lines and generous interior clearances (`>= 1.6 m` doorways, `>= 2.0 m` primary corridors/stairs, `>= 3.2 m` ceiling heights) so third-person over-the-shoulder camera framing and indoor martial combat never clip or demand geometry rebuilds.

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

Increasing sect and celestial grandeur preserves recognizable roof profiles and timber construction while expanding formal terraces and pale-stone court architecture. Celestial pavilions remain unmistakable descendants of grounded halls.

## 7. Palette, light, weather, and seasons

Use the [lighting and atmospheric depth standard](visual-fidelity.md) for grounded world lighting. The [measured reference board](references/visual-fidelity/index.html) compares measurements from the two owner-supplied frames with packaged game captures. It includes the sampling tool for new low-sun and rain-street views.

**Shuangjin canal streets** ([DEC-152](decisions.md#shuangjin-canal-lighting)). Keep the traveller, route past the cart, bridge arch and open counter legible as light and weather change.

- **Dawn** sets Shuangjin’s signature mood. Let low golden sunlight catch cloth and rope above cool paving. Keep silver mist low over the water so the arch stays visible.
- **Midday** is the material benchmark. Judge timber, flax, plaster and jade water in natural light. Preserve surface detail in sunlit stone and shaded shop interiors.
- **Rain** darkens exposed paving and breaks up reflections across the slabs. Show runoff at awning edges and a visibly dry strip beside the sheltered counter.
- **Night** uses cool moonlight for the route and selective amber lanterns at occupied entrances. Keep dry paving matte with soft highlights. Reserve sharp reflections for wet stone.

Use **dark against light outdoors and light inside dark at shelter**. In rain let the broadest light come from the sky. Soft silver edges pick out wet tiles, shoulders and stair noses. Keep the background mountains lighter and less detailed than the nearest roofs. Localise bright rain streaks against shadow. Vary stone roughness with drainage and traffic. Only depressions hold a mirror. Reserve red paper for consequential thresholds, with a dimmer amber source inside. Dry midday should still show the composition with every lamp off.

Preserve continuous Dawn, Day, Dusk, and Night lighting plus dynamic seasonal variation (`Spring`, `Summer`, `Autumn`, `Winter`) with regional/altitude climate bias across Yunchuan ([DEC-092](decisions.md#open-world-pivot-decisions-v020)).

Daylight should illuminate street depth, interior thresholds, and waterfront reflection clearly. Night and bad weather shift mood dramatically while maintaining playable third-person readability via moonlight, skylight bounce, brazier/lantern pools, and wet-surface specular cues. Mist, rain, and snow frame vistas and deepen atmosphere without blinding close-range navigation or combat.

## 8. People, characters, and faction identity

All characters use **realistic human proportions** built for **eye-level third-person inspection (`2–6 m`)** with credible layered tailoring, readable cloth folds, hair cards/strands, and clean martial silhouettes ([DEC-093](decisions.md#open-world-pivot-decisions-v020)):

- **Protagonist:** Keep daylight between elbow and weapon, separate the head from roof edges and break up the back with a different cloth weight. In shadow, let a wet shoulder seam catch the sky. In silhouette, keep the feet and weapon hand visible through the turn. Hero-grade layered *Jianghu* attire (starting grounded practical traveler/martial robes, expanding across origins, faction attire, and high-realm ceremonial vestments), retaining full close-up cloth/hair/surface fidelity.
- **Port folk & townspeople:** Dockworkers, boatmen, merchants, teahouse hosts, and artisans in practical shorter layers, hemp/indigo/earth-tone dyes, straw hats, aprons, and lived-in wear.
- **Imperial *Yamen* constables & guards:** Disciplined dark slate/iron-trimmed tunics, distinctive headgear, waist tokens, and formal polearms/sabers that read instantly during street chases.
- **Port syndicates & *Jianghu* wanderers:** Distinct regional silhouettes, sashes, weapon wraps, and restrained guild emblems rather than neon color-coding.
- **Sect disciples & elders:** Coherent faction livery (such as cream, muted cinnabar, and warm-ivory layers for baseline orthodox courts, varying organically across Snowmelt Abbey, Redleaf Hall, Cloudstep Hall, and Sunken Court). Rank reads through cut, layering, tailoring, and bearing—never glowing gear or universally elderly faces.

## 9. Three-stage cultivation language

### Stage 1 — Grounded *wuxia*

Martial life is expressed through athletic posture, steel weapons, clothing motion, timber architecture, and physical environment interaction. Grounded *qi* and *qinggong* effects emphasize crisp wind-streaks, dust/water ripples, and blade-flash readability without continuous glowing auras.

### Stage 2 — Grounded mystical cultivation

At a shrine let the wind fall away, then let a single ribbon pull upstream against the flow. A carved bronze channel catches that reversal in a line of light. Ordered inscriptions and ritual craftsmanship introduce the supernatural through stone, bronze, talismans, and inner-qi formations. Localized amber-jade markings and controlled lines of light establish formal visual geometry tied directly to practitioner, weapon, or ritual object—stone, timber, and cloth remain clearly visible beneath the light.

### Stage 3 — Celestial *xianxia* / *xuanhuan*

A mortal bridge arch becomes a gap between suspended terraces. Pass under a dark tiled roof and step out above moving cloud. Keep the tread edge visible against the void. The *Radiant Celestial Courts* retain pale-stone terraces, suspended pavilion courts, broad familiar tiled roofs, selective golden ornament, and soft white cloud. Grandeur comes from formal architectural hierarchy, impossible elevation, clear silhouette, and built celestial order rather than floating jagged rocks.

Radiant formations use organized gold geometry with controlled amber-jade continuity from Stage 2. Sky-splitting breakthroughs, heavenly tribulations, and peak *xuanhuan* phenomena follow this luminous language. Cosmic-ink vapor and constellation-covered dark crags remain excluded. No external game is approved as the celestial style target ([ART-RULE-004](decisions.md#art-sourcing-rules)).

## 10. Combat, traversal, and motion

Third-person combat and traversal retain the same naturalistic material and lighting grammar as street exploration:

- **Grounded *wuxia* motion:** Crisp footwork, readable weapon arcs, sparks and micro-hitstop on timed deflections/parries, reactive cloth and hair physics, and athletic *qinggong* rooftop leaps and wall-runs.
- **Water & mount motion:** Credible riverboat wake/bobbing on Shuangjin's canals and clean rider-mount silhouettes along coastal and mountain roads.
- **Escalating *xuanhuan* spectacle:** Flying-sword arrays, spirit relics, tribulation lightning, and celestial techniques scale dramatically in spectacle while preserving clear combat telegraphs and foreground readability—higher cultivation never reduces the screen to opaque particle noise.

## 11. Interface appearance

Preserve the approved **translucent sumi-ink lacquer (`#1E1C1A`) and Song xuan-paper** visual language (`Kaisei Tokumin` display + `Source Sans 3` body typography, restrained cinnabar seal accents, non-color accessibility states; [DEC-042](decisions.md#v010-decisions), [DEC-064](decisions.md#v014-decisions)), reshaped into a minimal open-world third-person HUD ([DEC-093](decisions.md#open-world-pivot-decisions-v020)):

- **Bottom-left:** Clean ink-wash minimap with subtle cinnabar **Heat / Wanted seal** and compact time-of-day/weather glyph.
- **Bottom-center/left:** Compact Health, *Qi*, Posture, and slotted Martial Arts strip that fades unobtrusively during calm exploration.
- **Top-center:** Subtle horizontal compass ribbon (evolving `MurimCompassWidget`).
- **World-space & modal UI:** Crisp `[E]` interaction prompts (`Open Door`, `Speak`, `Board Boat`), clean fullscreen Yunchuan atlas map, and `F10` HUD-off photo mode.

Body text stays readily legible; decorative calligraphy stays strictly on display headers and title marks; large ornate borders never crowd the third-person camera.

## 12. Roadmap application

| Milestone | Art-direction application |
|---|---|
| `v0.1.0`–`v0.1.6` *(Shipped)* | Grounded Jiangnan valley (`Home Valley`), water, PCG vegetation, sky/seasons/weather, sumi-ink UI shell |
| `v0.2.0` — Shuangjin Port City | Original canal-port scope across 6 Shuangjin districts, 100% seamless furnished walk-in interiors (7 paired landmarks + 6×2 modular room presets), dusk/night lantern lighting, sheltered-interior weather masking, Lantern Ward distant vista, lean sumi-ink exploration HUD & `Pass Time` modal (zero character assets; inspected via bounded ghost camera per [DEC-097](decisions.md#v020-decisions)); `Epic` `2560×1440` visual sign-off; `Low` `1920×1080` visual completeness check |
| `v0.3.0` *(Tentative)* — Third-Person Protagonist, Grounded Movement & Camera | Locked default hero protagonist silhouette, layered grounded *Jianghu* attire, eye-level cloth/hair/surface fidelity, grounded locomotion animations, and `2–6 m` over-the-shoulder camera framing ([DEC-097](decisions.md#v020-decisions)) |
| `v0.4.0` *(Tentative)* — *Qinggong*, Riverboats & Mounts | Athletic *qinggong* wind/water feedback, Song-inspired drivable sampans/riverboats, mounts, ink-wash minimap & expanded sumi-ink 3P HUD |
| `v0.5.0` *(Tentative)* — Living Shuangjin | Port citizens, merchants, and patrons with realistic eye-level costume variety and day/night interior warmth |
| `v0.6.0` *(Tentative)* — Grounded *Wuxia* Combat | Crisp steel weapon craft, deflection sparks, posture feedback, grounded martial motion & restrained *qi* VFX |
| `v0.7.0` *(Tentative)* — *Jianghu* Sandbox | *Yamen* constables, bounty hunters, faction emblems/banners, cinnabar heat seals, and street-hustle props |
| `P2-1`–`P2-4` *(Tentative)* — Yunchuan Expansion & Cultivation | Coherent regional material shifts across Lantern Ward, Danyang, alpine/autumn/arid/karst biomes, the 4 Sect Seats, plus Stage 2 amber-jade cultivation & tribulations |
| `P2-5`–`P2-6` *(Tentative)* — Celestial Courts & Character Creator | Stage 3 pale-stone suspended Celestial Courts, selective gold radiance, and full protagonist customization options |

## 13. References, ownership, and illustrative boards

### Reference roles

- [Phantom Blade Zero research and the two owner references](references/art-direction/research.md) guide grounded spatial design, light, weather, clothing and material response. Use the original field, court and harbor studies for production discussions.
- **Open-world urban density & living-city craft (*Grand Theft Auto* / *Cyberpunk 2077*):** spatial reference for layered street life, enterable interior immersion, navigation readability, and seamless city-to-wilderness transitions—never their modern/sci-fi visual styles ([DEC-084](decisions.md#open-world-pivot-decisions-v020)).
- **Selected celestial reference — Option C, *Radiant Celestial Courts*:** historical board retained for its high-realm language at [docs/references/art-direction/radiant-celestial-courts.png](references/art-direction/radiant-celestial-courts.png) ([DEC-029](decisions.md#art-direction-decisions)). Style reference only; never ships.
- **Canonical World Atlas — *Yunchuan ("The River That Climbs")*:** owner-approved continental geography and 21-location biome reference at [docs/references/Yunchuan-Map.png](references/Yunchuan-Map.png) ([DEC-087](decisions.md#open-world-pivot-decisions-v020)). Reference only; never ships.
- *(Historical note: Manor Lords served as the pre-pivot top-down framing reference for `v0.1.0`–`v0.1.6` and is retired for `v0.2.0+`.)*

Shipping assets must be original or properly licensed for commercial use with licenses recorded in `ArtSource/ART_README.md`. Never extract, copy, or trace external game assets, landmarks, character designs, or UI layouts ([ART-RULE-003](decisions.md#art-sourcing-rules)).

![Yunchuan — The River That Climbs. Canonical continental atlas reference; not production art.](references/Yunchuan-Map.png)

### Board review notes

Use Option C for the final ascent. Earlier street paintings document the former city. Evaluate play from in-engine captures under the current direction.

## 14. Visual review criteria

Use the [staged lighting checks](visual-fidelity.md#required-visual-checks) for each location. Test form and air first, then materials and shelter. Final acceptance requires the playable camera, motion and independent packaged review. Pixel measurements are diagnostic only.

These are art-review checks evaluated at the `Epic` `2560×1440` sign-off preset (alongside `Low` `1920×1080` visual completeness verification; [DEC-161](decisions.md#performance-requirements)):

- Hide the HUD and remove colour. Can the viewer find the route, the next choice and a distant anchor? Walk the reverse route, then try it from the highest accessible line. Does each reveal something different?
- Compare the open and enclosed views in rain and in clear daylight. Can a viewer locate the shelter, trace the runoff and read the wind without relying on the sky or on particles? Check a dark costume against both polished stone and deep shade.
- Inspect a weak approach, an ordinary room and a working edge in every zone. Check construction, repair and interrupted activity at 3, 2, 1 and 0.5 m. Independent packaged review remains necessary. See the [city life contract](city-life-contract.md).
- Do streets, doorways, stairs, furnished interiors, and rooftop lines read clearly from the `2–6 m` third-person camera across Dawn, Day, Dusk, Night, weather, and seasons?
- Do seamless walk-in interiors feel genuinely inhabited and architecturally consistent with their exteriors—with zero lighting leaks, floating props, or cramped camera-clipping rooms?
- Do hero and NPC garments, silhouettes, and faction identities read cleanly at eye level without relying on color alone?
- Does mystical cultivation stay embedded in grounded stone/bronze craft, while Celestial Courts clearly ascend into pale-stone architectural order without washing out readability?
- Does the sumi-ink HUD support exploration and combat without obstructing the world?
- Are all new assets within the approved inventory, with original or documented commercial-licensed provenance?

Inspect across **eye-level street framing (`2–6 m`)**, **seamless walk-in furnished interiors**, **rooftop / skyline perspectives**, and **sweeping regional vistas**.

## 15. Approval and amendments

Current visual direction under [DEC-164–165](decisions.md#world-art-direction-and-shuangjin-redesign). The original direction was approved under [DEC-029](decisions.md#art-direction-decisions) and amended for the third-person open-world pivot under [DEC-087](decisions.md#open-world-pivot-decisions-v020)–[DEC-089](decisions.md#open-world-pivot-decisions-v020) and [DEC-093](decisions.md#open-world-pivot-decisions-v020) (with Section 12 milestone timing amended by [DEC-097](decisions.md#v020-decisions) to defer hero character assets from `v0.2.0` to `v0.3.0`, and performance requirements removed by [DEC-161](decisions.md#performance-requirements)). Amendments follow the Designer profile (`agents/designer.md`): resolve new visual questions with the owner, obtain explicit approval, and update this document and [docs/decisions.md](decisions.md).

The Product Manager owns `ART-XXX` scope inventories, the Software Architect owns technical delivery contracts, the Designer owns look-dev and 2D source art within this direction, the Technical Artist executes environment/architecture/interior/world pipelines, and the Character Artist executes skeletal hero/NPC character pipelines (`PROC-001`, `PROC-003`).
