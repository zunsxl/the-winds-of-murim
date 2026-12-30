# Eighth city reading · 29 December 2026

**13 of 24 residents passed both independent city reviews at `20e141cd9`.** The Designer passed 14 and the independent Art Reviewer 15. 03, 07 and 08 passed one reader. 01, 06, 09, 14, 15, 17, 20 and 22 passed neither. Neither reader blocked a decision, and both keep a model exception on everybody. The standard is the one of the [seventh reading](../seven/README.md): one fault that a player sees at normal size fails a person. The [ninth reading](../nine/README.md) follows the repairs that this one asked for.

| ID | Resident | Designer | Art Reviewer | First fault named |
|---|---|---|---|---|
| 01 | Freight porter | D06 · **Fail** | R11 · **Fail** | Dark blotch in the hollow of the left cheek beside a pale, mauve temple and jaw |
| 02 | Lighter pilot | D24 · Pass | R15 · Pass |  |
| 03 | Shipwright | D01 · **Fail** | R23 · Pass | The tie below the right knee vanishes into the trouser leg from behind. A repair of this round had pulled it in too far |
| 04 | Den runner | D17 · Pass | R09 · Pass |  |
| 05 | Tea factor | D03 · Pass | R20 · Pass |  |
| 06 | Fish seller | D21 · **Fail** | R19 · **Fail** | The moustache is a flat black bar, and half the chin tuft ends on a hard line |
| 07 | Skein dyer | D08 · Pass | R16 · **Fail** | Closed lids: one dark smear, one pale smear, no lash line |
| 08 | Dumpling cook | D05 · **Fail** | R04 · Pass | The steamers and their frame on the back look like grey plaster |
| 09 | Scales inspector | D18 · **Fail** | R14 · **Fail** | The beam of the scale turns white from one side. Blots on the chin |
| 10 | Customs scribe | D23 · Pass | R21 · Pass |  |
| 11 | Yamen constable | D16 · Pass | R03 · Pass |  |
| 12 | Guild broker | D09 · Pass | R13 · Pass |  |
| 13 | Teahouse host | D19 · Pass | R18 · Pass |  |
| 14 | Lantern maker | D15 · **Fail** | R01 · **Fail** | Closed lids keep the rim of the open eye and look blank |
| 15 | Martial instructor | D11 · **Fail** | R02 · **Fail** | Closed lids look like blank eyes |
| 16 | Caravan escort | D04 · Pass | R07 · Pass |  |
| 17 | Orchard grower | D12 · **Fail** | R10 · **Fail** | A violet spot on the lit cheek at night, and closed lids like 15 |
| 18 | Weaver | D02 · Pass | R12 · Pass |  |
| 19 | Pot mender | D14 · Pass | R06 · Pass |  |
| 20 | Water carrier | D07 · **Fail** | R05 · **Fail** | A flat cut at the raised elbow, a net of ridges on the vest’s shoulder, loose ends at the calf ties |
| 21 | Offering florist | D13 · Pass | R24 · Pass |  |
| 22 | Temple attendant | D10 · **Fail** | R08 · **Fail** | Shadows with saw-toothed edges on the robe and collar at night |
| 23 | Signal keeper | D22 · Pass | R22 · Pass |  |
| 24 | Headland watchman | D20 · Pass | R17 · Pass |  |

Of the 14 decisions that were open after the seventh reading, 04, 10, 11, 12, 18, 21 and 23 now pass both. Neither reader still finds the fault that returned any of those 14. The seven that failed again, and 01, 03, 14 and 17, failed for something else, most of which already shows in the earlier build.

## What changed since the seventh reading

- **Repairs per person.** [`resident_fits`](../../../../tools/ue_import/resident_fits/README.md) holds one file per resident with small corrections in bind space: moved vertices, skin mask, colour and roughness, normals, and hair coverage. The importer compiles them into the shared surfaces. The delivered models, maps, rigs and clips stay byte for byte, and so do the city, its lamps and everybody’s place.
- **Causes behind most faults.** Skin weights that jump from vertex to vertex crumple cloth on a lifted arm (04, 09). The lamps beside many people cast no shadow, so dark patches at night come from normals that face away (11, 16, 21, 23). Painted borders between skin and cloth are torn in the maps (05, 07, 12, 13, 18, 21). Deep folds shade themselves in the sun (16, 17, 18). Loose hair cards lie over complete painted hair (01, 05, 09, 24).
- **Side views.** The capture tool now takes the player’s view from about 30° to both sides, by day and by night. The seventh round failed seven people there with a local script. Three sides are walls.
- **Sheets.** The packet holds up to ten sheets for each person, none larger than 2000 pixels.

## How it was read

Two new readers got the same 232 sheets of 736 frames in different random orders. The [first brief](FIRST.md) kept them away from identities, history and each other. Both froze an unaided record, then followed the [second brief](SECOND.md) with identities, earlier points and matched views of the seventh build. Their records: Designer [unaided](D-blind.md) and [final](D-final.md), Art Reviewer [unaided](R-blind.md) and [final](R-final.md). The [tally](results.json) gives the SHA-256 of the originals. The copies here only normalise line endings and trailing spaces. [Frames](frames.tsv) · [Build, runs, pairs and aliases](capture.json)

- The Designer changed four verdicts in the second part: 03, 14 and 22 to fail, 07 to pass. The Art Reviewer changed none.
- **Limits of independence.** Each session showed the branch name and five commit titles, which name no person and no verdict. A closing `git status` showed both readers file names, after their unaided records were final. During the second part the coordinator’s next repairs already lay in the checkout. Both readers saw some of them and say that no verdict changed.
- The comparison with *Phantom Blade Zero* was not repeated. The marks of the [seventh reading](../seven/README.md#target-comparison) stand for the earlier build.
- All 35 automatic pairs show the next detail level within one run. Buildings block the others, as before.

Before this reading three critics looked at 23 people with one task, to reject whatever they could. They are no readers under PROC-004 and have no vote. Their lists led to the second half of the repairs.
