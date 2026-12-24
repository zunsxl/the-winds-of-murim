# The Winds of Murim — Art Direction

> **Status:** Approved ([DEC-029](decisions.md#art-direction-decisions); amended for third-person open-world eye-level presentation by [DEC-087](decisions.md#open-world-pivot-decisions-v020)–[DEC-089](decisions.md#open-world-pivot-decisions-v020), [DEC-093](decisions.md#open-world-pivot-decisions-v020), milestone timing by [DEC-097](decisions.md#v020-decisions), and performance removal by [DEC-161](decisions.md#performance-requirements))
> **Direction:** Radiant Celestial Courts
> **Coverage:** Full grounded-to-celestial visual arc across **Yunchuan** from third-person eye level, walk-in interiors, rooftops, and vistas
> **Owner:** Designer, with the project owner

For Shuangjin expansions, use the [city life contract](city-life-contract.md) and the [visual review criteria](#14-visual-review-criteria). Test ordinary eye-level travel and the weakest places across five distances, from skyline through hand-scale detail. Build each location in three layers. Show construction, age and repair, then the evidence of an interrupted human activity. Inspect micro-detail and weathering independently at 0.5, 1, 2 and 3 metres. A district stays visually unaccepted until every zone clears independent review in the packaged game.

> **Selected illustration:** [Option C — Radiant Celestial Courts](references/art-direction/radiant-celestial-courts.png)
> **World Atlas:** [Yunchuan — The River That Climbs](references/Yunchuan-Map.png)

## 1. Authority and decision status

This direction follows the approved [Vision](vision.md), [Roadmap](scope.md), and [Decisions Log](decisions.md) ([DEC-024](decisions.md#roadmap-decisions), [DEC-029](decisions.md#art-direction-decisions), [DEC-093](decisions.md#open-world-pivot-decisions-v020)).

The owner retains **Radiant Celestial Courts** as the governing visual direction across all three cultivation stages, shifting the evaluation camera from the pre-pivot top-down view (`v0.1.0`–`v0.1.6`) to **third-person eye-level (`2–6 m` over-the-shoulder framing), seamless walk-in furnished interiors, and sweeping open-world vistas** for `v0.2.0+` ([DEC-093](decisions.md#open-world-pivot-decisions-v020)).

| Topic | Selected direction |
|---|---|
| Coverage | Full grounded-to-celestial visual arc across Yunchuan's 21 locations and suspended Celestial Courts |
| Camera & scale | Third-person over-the-shoulder (`2–6 m`), 100% enterable furnished interiors, rooftop *qinggong* lines, and panoramic vistas ([DEC-088](decisions.md#open-world-pivot-decisions-v020), [DEC-093](decisions.md#open-world-pivot-decisions-v020)) |
| First city (`v0.2.0`) | **Shuangjin** — grounded Song/Jiangnan multi-tier canal-port across 6 districts, weathered timber wharves, stone embankments, arch bridges, guildhalls, teahouses, courtyard lanes, and harbor shrine ([DEC-089](decisions.md#open-world-pivot-decisions-v020)) |
| Architecture & interiors | Grounded timber, plaster, grey tile, stone foundations, restrained cinnabar lacquer; 100% seamless zero-loading walk-in interiors (bespoke landmarks + varied modular furnished room kits) ([DEC-088](decisions.md#open-world-pivot-decisions-v020)) |
| Palette and light | Warm earth tones, grey tile, cream plaster, jade water, selective cinnabar accents, natural sunlight and cool shadows; warm lantern pools inside interiors and harbor nightscapes |
| Characters | Realistic human proportions with close-up hero cloth/hair/surface fidelity; grounded port folk, constables, guild/syndicate members, sect disciples, and elders |
| Mystical cultivation | Ordered amber-jade inscriptions and localized formations embedded in stone and bronze ritual craft |
| Celestial world | Pale-stone floating courts and terraces, familiar pavilion roofs, selective gold ornament, radiant geometry, and soft cloud |
| Interface | Translucent sumi-ink lacquer (`#1E1C1A`) & Song xuan-paper third-person open-world HUD (ink-wash minimap, heat seal, auto-fading combat bars, compass, interaction prompts) ([DEC-093](decisions.md#open-world-pivot-decisions-v020)) |
| Seasons and weather | Dynamic Dawn/Day/Dusk/Night, 4 seasons with regional/altitude climate bias, and 4 weather states across open streets, waterways, and vistas ([DEC-092](decisions.md#open-world-pivot-decisions-v020)) |

Approved defaults: realistic human proportions, readable typography without decorative body text, identity/status never communicated by color alone, and eye-level + interior + vista visual review at the `Epic` `2560×1440` sign-off preset ([DEC-093](decisions.md#open-world-pivot-decisions-v020), [DEC-161](decisions.md#performance-requirements)).

## 2. Visual thesis

**A warm, lived-in *Jianghu* continent—from bustling timber canal-ports and misty foothills to disciplined mountain sect seats—whose ordered mortal stonework ascends into radiant celestial courts.**

The grounded world targets the look, lighting, and lived-in craftsmanship of *Where Winds Meet* at **third-person eye level** (`2–6 m` behind the player), inside fully furnished walk-in buildings, and across sweeping vistas. Everyday port streets, merchant shophouses, formal guildhalls, and mountain sect seats share one coherent historical-China architectural lineage. Cultivation extends that architectural order: inscriptions in weathered stone and bronze develop into luminous geometry among suspended pale-stone pavilion courts.

The three cultivation stages share recognizable roof profiles, timber joinery, and terraced court composition. Celestial development increases the prominence of pale stone, vertical elevation, formal symmetry, and selective gold radiance, while mortal cities and valleys retain weathered everyday materials and intimate human scale below.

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

### Shuangjin Port City Composition

**A · The working harbor** ([DEC-163](decisions.md#shuangjin-environment-direction)). At dawn, lead the eye from sunlit sails and hoists past a complete bridge arch to climbing roofs and a single beacon. The [Shuangjin environment guide](shuangjin-art-direction.md) applies the six choices below to all 22 local areas without overrides. The [comparison board](references/shuangjin/index.html) preserves the other studies for reference.

**Canal streets at player height** ([DEC-151](decisions.md#shuangjin-canal-street-direction)). Use **B, Tea Market**, for everyday working frontages. Group goods by activity so a player can follow a delivery from boat to counter. Leave breaks between awnings for views of the canal and keep the walking route clear. At landings and bridge approaches, open the view to **A, Canal Landing**, with low steps and an unobstructed view of the arch. Reserve **C, Tea Gallery**, for short sheltered entrances where timber posts frame a furnished room or the return to daylight.

**Shuangjin** (*"Twin Fords"*) anchors the eastern river-delta bank directly across the channel from **Lantern Ward** ([DEC-089](decisions.md#open-world-pivot-decisions-v020)). Its visual composition transitions naturally from active timber waterfronts up stone embankments into denser civic and terraced quarters:

1. **Twin-Ford Wharves & Timber Docks · A · Freight in motion.** Set the diagonal of a timber hoist against a long low quay. Align a sling, slatted chest and waiting cart across a clear path from the boat.
2. **Canal Market & Arch Bridges · A · Tea at the arch.** Break the canvas at the landing for a complete view of the arch. Follow straw packing and blue porcelain into a shaded tea shop.
3. **Guild & Maritime Customs Quarter · A · The measured court.** Align a public balance, raised slate plinth and restrained cinnabar gate. Reveal a second, quieter court beyond the waiting benches.
4. **Lantern & Grand Teahouse Street · C · The martial court.** Frame a swept practice floor against cool plaster. Keep the warm galleries of the Grand Teahouse visible on the return to the lantern crossings.
5. **Terraced Residential Lanes · C · Orchard crest.** Step family gardens and fruit trees above dense tiled roofs toward Goldrice. Leave the downhill side open to glimpses of sails and a continuous rooftop route.
6. **Harbor Shrine & Signal Tower · C · The keeper’s walk.** Follow windworn shelters and watch cottages past drying sandalwood and plum tea to the beacon. Preserve the formal shrine approach and the pale stone and bronze that foreshadow the Celestial Courts.

Across the river mouth, **Lantern Ward** reads as an atmospheric distant harbor skyline until built out in full. Elsewhere in Yunchuan, **Home Valley** preserves the fertile Jiangnan valley composition established in `v0.1.0`–`v0.1.6`.

## 6. Architecture, interiors, and materials

Grounded architecture uses weathered timber, earthy mineral plaster, grey clay roof tile, and hand-dressed stone foundations. Civic guildhalls, teahouses, imperial *Yamen* compounds, and sect halls elevate this vocabulary through broader curved roof profiles, heavier dougong bracketed eaves, formal courtyards, raised stone plinths, and restrained cinnabar lacquer accents.

### Shuangjin architectural variation

Under [DEC-153](decisions.md#shuangjin-architectural-variation), mix surface treatments A–C (Fine Upkeep, Daily Trade, Canal Exposure) with frontage treatments D–F (Timber Arcade, Lime and Stone, Canvas Market). These letters belong to the material and frontage studies and are independent of the DEC-151 street views.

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

**Shuangjin canal streets** ([DEC-152](decisions.md#shuangjin-canal-lighting)). Keep the traveller, route past the cart, bridge arch and open counter legible as light and weather change.

- **Dawn** sets Shuangjin’s signature mood. Let low golden sunlight catch cloth and rope above cool paving. Keep silver mist low over the water so the arch stays visible.
- **Midday** is the material benchmark. Judge timber, flax, plaster and jade water in natural light. Preserve surface detail in sunlit stone and shaded shop interiors.
- **Rain** darkens exposed paving and breaks up reflections across the slabs. Show runoff at awning edges and a visibly dry strip beside the sheltered counter.
- **Night** uses cool moonlight for the route and selective amber lanterns at occupied entrances. Keep dry paving matte with soft highlights. Reserve sharp reflections for wet stone.

The grounded palette combines earthy plaster, aged timber, grey clay tiles, jade-green river water, natural greens, warm sunlight, and cool shadows. Cream and muted cinnabar accent formal civic and sect architecture; warm lantern amber brings port streets, docks, and open interiors alive at dusk and night. Celestial scenes add warm ivory stone and selective gold radiance.

The illustrative board's warm late-afternoon light and autumnal foliage demonstrate one mood, not a permanent season. Preserve continuous Dawn, Day, Dusk, and Night lighting plus dynamic seasonal variation (`Spring`, `Summer`, `Autumn`, `Winter`) with regional/altitude climate bias across Yunchuan ([DEC-092](decisions.md#open-world-pivot-decisions-v020)).

Daylight should illuminate street depth, interior thresholds, and waterfront reflection clearly. Night and bad weather shift mood dramatically while maintaining playable third-person readability via moonlight, skylight bounce, brazier/lantern pools, and wet-surface specular cues. Mist, rain, and snow frame vistas and deepen atmosphere without blinding close-range navigation or combat.

## 8. People, characters, and faction identity

All characters use **realistic human proportions** built for **eye-level third-person inspection (`2–6 m`)** with credible layered tailoring, readable cloth folds, hair cards/strands, and clean martial silhouettes ([DEC-093](decisions.md#open-world-pivot-decisions-v020)):

- **Protagonist:** Hero-grade layered *Jianghu* attire (starting grounded practical traveler/martial robes, expanding across origins, faction attire, and high-realm ceremonial vestments), retaining full close-up cloth/hair/surface fidelity.
- **Port folk & townspeople:** Dockworkers, boatmen, merchants, teahouse hosts, and artisans in practical shorter layers, hemp/indigo/earth-tone dyes, straw hats, aprons, and lived-in wear.
- **Imperial *Yamen* constables & guards:** Disciplined dark slate/iron-trimmed tunics, distinctive headgear, waist tokens, and formal polearms/sabers that read instantly during street chases.
- **Port syndicates & *Jianghu* wanderers:** Distinct regional silhouettes, sashes, weapon wraps, and restrained guild emblems rather than neon color-coding.
- **Sect disciples & elders:** Coherent faction livery (such as cream, muted cinnabar, and warm-ivory layers for baseline orthodox courts, varying organically across Snowmelt Abbey, Redleaf Hall, Cloudstep Hall, and Sunken Court). Rank reads through cut, layering, tailoring, and bearing—never glowing gear or universally elderly faces.

## 9. Three-stage cultivation language

### Stage 1 — Grounded *wuxia*

Martial life is expressed through athletic posture, steel weapons, clothing motion, timber architecture, and physical environment interaction. Grounded *qi* and *qinggong* effects emphasize crisp wind-streaks, dust/water ripples, and blade-flash readability without continuous glowing auras.

### Stage 2 — Grounded mystical cultivation

Ordered inscriptions and ritual craftsmanship introduce the supernatural through stone, bronze, talismans, and inner-qi formations. Localized amber-jade markings and controlled lines of light establish formal visual geometry tied directly to practitioner, weapon, or ritual object—stone, timber, and cloth remain clearly visible beneath the light.

### Stage 3 — Celestial *xianxia* / *xuanhuan*

*Radiant Celestial Courts* are the foundation: pale-stone terraces, suspended pavilion courts, broad familiar tiled roofs, selective golden ornament, and soft white cloud. Grandeur comes from formal architectural hierarchy, impossible elevation, clear silhouette, and built celestial order rather than floating jagged rocks.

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
| `v0.2.0` — Shuangjin Port City | Eye-level *Where Winds Meet* canal-port craft across 6 Shuangjin districts, 100% seamless furnished walk-in interiors (7 paired landmarks + 6×2 modular room presets), dusk/night lantern lighting, sheltered-interior weather masking, Lantern Ward distant vista, lean sumi-ink exploration HUD & `Pass Time` modal (zero character assets; inspected via bounded ghost camera per [DEC-097](decisions.md#v020-decisions)); `Epic` `2560×1440` visual sign-off; `Low` `1920×1080` visual completeness check |
| `v0.3.0` *(Tentative)* — Third-Person Protagonist, Grounded Movement & Camera | Locked default hero protagonist silhouette, layered grounded *Jianghu* attire, eye-level cloth/hair/surface fidelity, grounded locomotion animations, and `2–6 m` over-the-shoulder camera framing ([DEC-097](decisions.md#v020-decisions)) |
| `v0.4.0` *(Tentative)* — *Qinggong*, Riverboats & Mounts | Athletic *qinggong* wind/water feedback, Song-inspired drivable sampans/riverboats, mounts, ink-wash minimap & expanded sumi-ink 3P HUD |
| `v0.5.0` *(Tentative)* — Living Shuangjin | Port citizens, merchants, and patrons with realistic eye-level costume variety and day/night interior warmth |
| `v0.6.0` *(Tentative)* — Grounded *Wuxia* Combat | Crisp steel weapon craft, deflection sparks, posture feedback, grounded martial motion & restrained *qi* VFX |
| `v0.7.0` *(Tentative)* — *Jianghu* Sandbox | *Yamen* constables, bounty hunters, faction emblems/banners, cinnabar heat seals, and street-hustle props |
| `P2-1`–`P2-4` *(Tentative)* — Yunchuan Expansion & Cultivation | Coherent regional material shifts across Lantern Ward, Danyang, alpine/autumn/arid/karst biomes, the 4 Sect Seats, plus Stage 2 amber-jade cultivation & tribulations |
| `P2-5`–`P2-6` *(Tentative)* — Celestial Courts & Character Creator | Stage 3 pale-stone suspended Celestial Courts, selective gold radiance, and full protagonist customization options |

## 13. References, ownership, and illustrative boards

### Reference roles

- [Where Winds Meet — official website](https://www.wherewindsmeetgame.com/): established target for grounded historical-China martial-world atmosphere, eye-level architecture, interiors, costume, and lighting. Its historical setting and IP are never copied ([ART-RULE-001](decisions.md#art-sourcing-rules), [ART-RULE-003](decisions.md#art-sourcing-rules)).
- **Open-world urban density & living-city craft (*Grand Theft Auto* / *Cyberpunk 2077*):** spatial reference for layered street life, enterable interior immersion, navigation readability, and seamless city-to-wilderness transitions—never their modern/sci-fi visual styles ([DEC-084](decisions.md#open-world-pivot-decisions-v020)).
- **Selected celestial reference — Option C, *Radiant Celestial Courts*:** owner-approved concept board comparing grounded, mystical, and celestial stages at [docs/references/art-direction/radiant-celestial-courts.png](references/art-direction/radiant-celestial-courts.png) ([DEC-029](decisions.md#art-direction-decisions)). Style reference only; never ships.
- **Canonical World Atlas — *Yunchuan ("The River That Climbs")*:** owner-approved continental geography and 21-location biome reference at [docs/references/Yunchuan-Map.png](references/Yunchuan-Map.png) ([DEC-087](decisions.md#open-world-pivot-decisions-v020)). Reference only; never ships.
- *(Historical note: Manor Lords served as the pre-pivot top-down framing reference for `v0.1.0`–`v0.1.6` and is retired for `v0.2.0+`.)*

Shipping assets must be original or properly licensed for commercial use with licenses recorded in `ArtSource/ART_README.md`. Never extract, copy, or trace external game assets, landmarks, character designs, or UI layouts ([ART-RULE-003](decisions.md#art-sourcing-rules)).

![Option C — Radiant Celestial Courts. Illustrative only; not production art.](references/art-direction/radiant-celestial-courts.png)

![Yunchuan — The River That Climbs. Canonical continental atlas reference; not production art.](references/Yunchuan-Map.png)

### Board review notes

Option C establishes clear material continuity from weathered everyday timber/plaster to ordered stone/bronze ritual craft and finally pale-stone celestial courts with selective gold radiance. Runtime compliance is always judged on actual in-engine third-person captures rather than concept illustrations.

## 14. Visual review criteria

These are art-review checks evaluated at the `Epic` `2560×1440` sign-off preset (alongside `Low` `1920×1080` visual completeness verification; [DEC-161](decisions.md#performance-requirements)):

- Does the grounded scene carry *Where Winds Meet*'s eye-level atmosphere through architecture, interiors, materials, landscape, and light rather than copied designs?
- Do streets, doorways, stairs, furnished interiors, and rooftop lines read clearly from the `2–6 m` third-person camera across Dawn, Day, Dusk, Night, weather, and seasons?
- Do seamless walk-in interiors feel genuinely inhabited and architecturally consistent with their exteriors—with zero lighting leaks, floating props, or cramped camera-clipping rooms?
- Do hero and NPC garments, silhouettes, and faction identities read cleanly at eye level without relying on color alone?
- Does mystical cultivation stay embedded in grounded stone/bronze craft, while Celestial Courts clearly ascend into pale-stone architectural order without washing out readability?
- Does the sumi-ink HUD support exploration and combat without obstructing the world?
- Are all new assets within the approved inventory, with original or documented commercial-licensed provenance?

Inspect across **eye-level street framing (`2–6 m`)**, **seamless walk-in furnished interiors**, **rooftop / skyline perspectives**, and **sweeping regional vistas**.

## 15. Approval and amendments

Approved under [DEC-029](decisions.md#art-direction-decisions) and amended for the third-person open-world pivot under [DEC-087](decisions.md#open-world-pivot-decisions-v020)–[DEC-089](decisions.md#open-world-pivot-decisions-v020) and [DEC-093](decisions.md#open-world-pivot-decisions-v020) (with Section 12 milestone timing amended by [DEC-097](decisions.md#v020-decisions) to defer hero character assets from `v0.2.0` to `v0.3.0`, and performance requirements removed by [DEC-161](decisions.md#performance-requirements)). Amendments follow the Designer profile (`agents/designer.md`): resolve new visual questions with the owner, obtain explicit approval, and update this document and [docs/decisions.md](decisions.md).

The Product Manager owns `ART-XXX` scope inventories, the Software Architect owns technical delivery contracts, the Designer owns look-dev and 2D source art within this direction, the Technical Artist executes environment/architecture/interior/world pipelines, and the Character Artist executes skeletal hero/NPC character pipelines (`PROC-001`, `PROC-003`).
