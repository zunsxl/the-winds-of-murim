# Expanding an existing city

For the [Shuangjin rebuild](shuangjin-art-direction.md), establish new terrain, circulation and surveyed lots first. Apply the activity, access, weather and review checks below to that new survey. Existing lot IDs and infill instructions apply to work on the legacy map only ([DEC-165](decisions.md#world-art-direction-and-shuangjin-redesign)).

Use this with [district review](district-review.md). The scanner lists Shuangjin. Commission one existing district or one complete street. Keep adjoining districts unchanged while making their relationship to this place visible.

## From survey to occupation

Use a fresh schema 3 district template and its separate schema 1 design file. For older drafts, generate the pair in a scratch folder, carry forward verified decisions, then review and render before replacing either draft. Never change an archived release. Keep the survey's entire `streetSlice.lotIds` and `cellIds`. Choose a normal open or conditional modular building for `mundaneInteriorLotId`. The street owner must walk the transition in both directions.

Place infill in `design.newLots` with a fresh ID, modular kit `design`, `centerCm`, `yawDeg`, `apertureKind`, `use` and an active `streetLinkId`. Add its open protection and full history to the plan. Leave `original` and the surveyed lot list intact. Include every kit room, its history evidence and measured footing. Left and right follow the ordered street points in the survey. A street cannot serve as its own edge.

### One connected activity per zone

Choose an economic and a social relationship involving the target district from [Shuangjin relationships](references/shuangjin-city-life.json). These are design prompts. Confirm the local use and locations against the survey. Show both the source and destination of the goods through compatible marks, containers or handling wear. Reserve turning space for a delivery, a waiting position away from the work surface, and a dry refuge. Name who opens, works, cleans and closes. Describe the sound a player would expect and its source. Character, dialogue and audio production remain separate milestones.

A D2 example for `design.activities` follows. Replace the zone and places with verified local IDs.

```json
{
  "Market": {
    "economic": "teaService",
    "social": "households",
    "route": "LNK_D2_BazaarCenterLane",
    "deliveryAt": "STL_D2_001",
    "workAt": "STL_D2_001",
    "waitAt": "STL_D2_005",
    "shelterAt": "BLD_D2_010",
    "capacity": 4,
    "positions": {
      "deliveryAt": [[-5200, -100, 278, 0]],
      "workAt": [[-5000, -330, 278, 90]],
      "waitAt": [[-5000, 350, 278, -90], [-4920, 350, 278, -90], [-4840, 350, 278, -90]],
      "shelterAt": [[-4959, -1999, 279, 0]]
    },
    "supply": "Baskets arrive bearing the teahouse return mark.",
    "dispatch": "A porter collects the measured packets before dusk.",
    "gathering": "Neighbours wait beside the north stall to exchange cups.",
    "domestic": "The upper room keeps the family bedding away from tea dust.",
    "routine": "The keeper sweeps at dawn and folds the cloth at sunset.",
    "access": "Leave the central cart lane and the stair turn clear.",
    "shelter": "Carry the dry goods under the eaves during rain.",
    "sound": "Porcelain lids rattle at the weighing bench."
  }
}
```

Use at least 20 characters for each explanation. Give each standing point as world X, Y, Z in centimetres and yaw in degrees within 12 m of its anchor. Reserve enough work and waiting points for capacity, at least 60 cm apart and 130 cm off the route centreline. Record interaction reach and the approach from street to work, queue, stairs, exits and shelter in the dossier. In the physical pass, test a person carrying the intended load and the stated simultaneous capacity. Reopen architecture if the route fails. A named anchor alone cannot establish reachability.

### Every accessible room

For each open or conditional lot, fill its surveyed ground spaces in `rooms` and all higher spaces in `upperRooms`. Remove starter rows for untouched hard lots. For infill use the selected kit's actual floor stack. Confirm the surveyed purpose with the building history and real interior. If changing a released purpose, give a `conversion` explanation of at least 25 characters and include the use change in the build ticket.

| Purpose | Profile | Required role keys |
| --- | --- | --- |
| MerchantShop | retail | counter, stock |
| FamilyLiving | home | dailyUse, storage |
| Bedroom, InnGuestroom | lodging | sleep, belongings |
| Kitchen, Workshop, DockWorkroom | workshop | workstation, materials |
| Warehouse, StorageLoft | warehouse | cargo, handling |
| AncestralHall, ShrineChamber | shrine | focus, ritual |
| Dining, TeaParlor | hospitality | service, seating |
| AdminOffice, Archive, PrivateStudy | office | desk, records |

Set `purpose` and `profile`. Map each key in `roles` to a distinct placed item ID. Name the actual job the object performs. Describe `circulation` in at least 20 characters and the eye-level `view` in at least 40. For a modular ground floor set `door` to `open front` or `closed, opens with E`. Ground-floor modular retail needs a fitted sign, four large pieces, two furnished walls, overhead detail, a rear focal point and under half the visible floor bare. Allow quiet rooms and working yards to keep purposeful space.

List `items` in support order. Each has an `id`, library or approved new `object`, `mount`, `at` and optional `yaw`. Use building-local XY centimetres for floor pieces, floor-relative Z for wall and hanging pieces, and local XY on a named support for `on:<id>`. For upper and landmark rooms give `eyeCm` within the clear box, 100–190 cm above that floor, and building-relative `yawDeg`. The renderer adds the floor elevation. Inspect the approach, landing, exit and furnished view. Check bespoke architecture against real geometry.

### Show how the building changed

In `traces[lotId]` fill `repair`, `maintenance`, `interruptedTask`, `materialExposure`, `cleanVsDirt` and `asymmetry`. Each trace needs `subject` (lot or its room), `feature`, `evidence` (at least 20 characters) and `view` (a matching reference camera ID). A repaired sill might use a lighter scarf joint below a tide stain. Identify the precise material or placed object. Include that feature in the camera's required features. A cold reviewer should infer the activity before seeing the story.

### Show time passing

Provide at least three kinds of `life` across two or more local places per zone. Choose from plants, smoke, steam, cloth, water, light and fire. Each row needs `zone`, `route`, `at`, `kind`, `witness`, `what`, `morning`, `working`, `closing`, `closed` and `weatherResponse`. Use 16 or more characters for each description and distinct time states. Describe the physical source, its motion, changes in wind and precipitation, and what switches off. Trace an effect to a concrete component in its build ticket. Avoid generic motion everywhere.

The witness targets that exact place. Include the kind in `requiredFeatures` and list permanent features separately within the same array. Each witness needs `sheltered` and all four conditions (clear, rain, snow, night). The package adds morning and dusk at effect locations. It checks the expected state for the current time or weather, including deliberate absence after closing.

## Proof and independent acceptance

For every reference, witness and study include `expectedSubjectId`, a nonempty `mustShow` containing that ID, nonempty `requiredFeatures` and `maxOcclusion` in [0, 1). Use actual render owners such as a lot, room, stall or planting group. Keep camera IDs unique and use the packaged camera's fixed 75-degree horizontal field of view. Preview all four study distances. Review the measured subjects, framing and lighting. Weather previews show geometry under day or night light. Only packaged evidence can establish precipitation, shelter, animation and actual lighting.

Re-render after changing the plan, design, relationships or cameras. Only ticket assignments are excluded from plan freshness. Use the full render before approval. Partial renders may omit required views. Keep each named JPEG at its rendered resolution of at least 960 by 540.

After `prepare`, `run` or `collect` records the exact capture and metadata hashes. Weather, clock, preset, pose and lens checks must pass. The engine emits a nested weather state with precipitation intensities. A missing weather state blocks collection. Keep the answers, design and observation templates out of the anonymous packet.

After the blind reading, the independent reviewer copies the contents of `observations-template.json` into `review.json` under `observations`. For each listed filename retain the image hash, record a specific `note` and supply the missing fields only. Inspect the actual image and the expected requirements in the manifest. Record the observed subject, visible features, occluded fraction, shelter, covered-surface wetness, snow stretching and highlight clipping as requested. Use measured clipping fractions and record the measurement method. Supply `lifeObserved` keyed by effect kind, with an observation of at least 12 characters per effect and `lifeMatches` true only after confirming the intended response. Never infer values from the script. If uncertain, reopen and recapture. Engine observations cannot be overridden. Confirm each reference with its own image in `cameraConfirmations`.

Collection can succeed with outstanding visual observations. Verification and benchmark acceptance require every one of them. Inspect the ordinary reverse walk without the hero close-up and reject any zone whose activity or purpose disappears.
