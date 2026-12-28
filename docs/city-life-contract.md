# City life and district review

Use this contract for one surveyed district or complete street. Establish terrain, circulation and lots before commissioning the work. Protect adjoining districts and show how goods and people move between them. See [expansion rules](decisions.md#city--region-expansion-governance-standing) and [city designs](atlas/cities/README.md).

Start the creative brief with the [micro-life study](atlas/micro-life/README.md) for the area and its connecting routes. Choose the work a player can follow, what survives after closing and where the street should fall quiet. Use the survey below to place and verify those decisions in the district.

## Ordinary routes and working edges

Under [DEC-167](decisions.md#visual-production-contract), each zone must communicate its purpose on the least legible approach, through an ordinary room and across a working connection to a neighbour. Choose these views from the survey before dressing the most attractive street. In the craft dossier, link each to the existing route, lot or room and camera IDs, its intended task, the cue at risk and its owner. Use the existing plan and design schemas.

| Walk | What the player should be able to infer | Reopen the work if |
|---|---|---|
| Weak approach and return | Where the public route continues, which entrance serves a task and what leads back when the lamps are off | A sign, a hero facade or one carefully placed camera supplies the only clue |
| Ordinary room from the street and back | Where a worker receives, uses and stores something, where a visitor waits, what has worn or been repaired and what was left unfinished | The room repeats a generic arrangement, a load cannot reach the work surface or the interior contradicts the opening outside |
| Working edge in both directions | How goods reach the next place, who shares that space and where people and cargo take shelter | The connection ends at the zone boundary, blocks circulation or loses its purpose when seen from the adjoining street |

Compare working hours with closing and a weather change. A folded awning, inverted stool or secured load can explain a pause in trade. Preserve the public way and show which surfaces stayed dry. Test the task without captions. Reserve the route and capacity in Stage A, show material and occupation evidence in B and verify the available behavior in packaged play in C. Record later systems as dependencies.

**Target baseline vs. current baseline.** This contract defines the **target baseline** for surveyed district craft, occupation and ordinary routes under [DEC-133](decisions.md#city--region-expansion-governance-standing) and [DEC-167](decisions.md#visual-production-contract). **No district has locked a current craft benchmark yet**: [district exceptions](reviews/district-exceptions.json) records zero street receipts (`streetReceipts`), three exceptions ineligible for benchmark status and seven open findings. Previously verified routes remain protected non-regression controls. They are not a current craft benchmark unless independent district acceptance and [PROC-004](decisions.md#standing-rules) promote one. See [Target and current baselines](decisions.md#target-and-current-baselines).

## From survey to occupation

Use a fresh schema 3 district template and its separate schema 1 design file. For a street study, keep the survey's entire `streetSlice.lotIds` and `cellIds`. Choose a normal open or conditional modular building for `streetSlice.mundaneInteriorLotId`. The street owner must walk the transition in both directions. For a full district, identify each ordinary room by its existing lot and camera IDs in the dossier.

Place infill in `design.newLots` with a fresh ID, modular kit `design`, `centerCm`, `yawDeg`, `apertureKind`, `use` and an active `streetLinkId`. Add its open protection and full history to the plan. Leave `original` and the surveyed lot list intact. Include every kit room, its history evidence and measured footing. Left and right follow the ordered street points in the survey. A street cannot serve as its own edge.

### One connected activity per zone

Choose one economic and one social relationship from the city’s local data. Confirm both uses and locations against the survey. Show both the source and destination of the goods through compatible marks, containers or handling wear. Reserve turning space for a delivery, a waiting position away from the work surface, and a dry refuge. Name who opens, works, cleans and closes. Describe the sound a player would expect and its source. Character, dialogue and audio production remain separate milestones.

For `design.activities` see the [market example](atlas/cities/shuangjin/data/activity-example.json). Replace the sample zone, places and standing points with surveyed values.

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

## Construction and integration (DEC-133)

1. **Foundation.** Update layout, validators, terrain, shelter, simulation and art checks together. Test common kits on reloaded FBX geometry. Keep support error at or below 1 cm and stair rises at or below 18 cm. Preserve [clearances](art-direction.md#6-architecture-interiors-and-materials). Reject paving through floors, door clashes and overlapping close pairs.
2. **Zone work.** Assign disjoint zones. Build each from street to room, including signs of interrupted activity, individual joinery and grain direction. Avoid repeating hero arrangements by index. Check sites against reloaded geometry and regression tests. Complete at least four CPU Cycles critique rounds with the full neighbourhood visible.
3. **Integration.** Combine ground, camera and collision checks, provide an offline change viewer and serialize import and assembly. Run the packaged checks and independent review. Record the result in the city's progress ledger and verify previously approved routes.

Resolve conflicts with construction limits **before** locking cameras or sightlines. For example, the [Shuangjin crossing study](proposals/phantom-blade-zero.md#correct-the-stairs-before-locking-sightlines) uses 20 cm rises on the bridge and water stair. Revise the rise, run and rests to fit the actual footprint. Recheck supports, landings, collision, the carried load, the shoulder view and the unlit return landmark. The trial dimensions grant no exception.

## Proof and independent acceptance

For every reference, witness and study include `expectedSubjectId`, a nonempty `mustShow` containing that ID, nonempty `requiredFeatures` and `maxOcclusion` in [0, 1). Use actual render owners such as a lot, room, stall or planting group. Keep camera IDs unique and use the packaged camera's fixed 75-degree horizontal field of view. Preview all four study distances. Review the measured subjects, framing and lighting. Weather previews show geometry under day or night light. Only packaged evidence can establish precipitation, shelter, animation and actual lighting.

Use the registered studies at **3, 2, 1 and 0.5 m** for craft and support. Separately walk the same route with the playable shoulder camera at **2 and 6 m** under the [staged visual checks](visual-fidelity.md#required-visual-checks). Include the crossing into shelter, the reverse view and the adjacent zone. Both kinds of evidence are required for final acceptance.

Re-render after changing the plan, design, relationships or cameras. Only ticket assignments are excluded from plan freshness. Use the full render before approval. Partial renders may omit required views. Keep each named JPEG at its rendered resolution of at least 960 by 540.

After `prepare`, `run` or `collect` records the exact capture and metadata hashes. Weather, clock, preset, pose and lens checks must pass. The engine emits a nested weather state with precipitation intensities. A missing weather state blocks collection. Keep the answers, design and observation templates out of the anonymous packet.

After the blind reading, the independent reviewer copies the contents of `observations-template.json` into `review.json` under `observations`. For each listed filename retain the image hash, record a specific `note` and supply the missing fields only. Inspect the actual image and the expected requirements in the manifest. Record the observed subject, visible features, occluded fraction, shelter, covered-surface wetness, snow stretching and highlight clipping as requested. Use measured clipping fractions and record the measurement method. Supply `lifeObserved` keyed by effect kind, with an observation of at least 12 characters per effect and `lifeMatches` true only after confirming the intended response. Never infer values from the script. If uncertain, reopen and recapture. Engine observations cannot be overridden. Confirm each reference with its own image in `cameraConfirmations`.

Collection can succeed with outstanding visual observations. Verification and benchmark acceptance require every one of them. Inspect the ordinary reverse walk without the hero close-up and reject any zone whose activity or purpose disappears.

After the blind reading, link each camera ID and evidence hash to the [per-view record](visual-fidelity.md#capture-route-and-review-record) outside the anonymous packet. Record what the reviewer could infer unaided, then compare it with the dossier. Reopen failures with the responsible owner and recapture affected views on both sides of the boundary. Preserve [exceptions and open findings](reviews/district-exceptions.json) until their own evidence resolves them. A district benchmark also requires [PROC-004](decisions.md#standing-rules).
