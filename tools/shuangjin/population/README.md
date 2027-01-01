# The residents of Shuangjin

The 250 records describe who lives in Shuangjin, where they sleep and work and how they spend the day. `MurimCore` works out where they are from `day`, the seed and the clock ([technical spec](../../../docs/specs/v0.4.0-technical-spec.md#7-where-everybody-is)). The [east terrace](../../../docs/specs/v0.4.0.md#one-live-lane) uses the result to send five people on their daily trips. Walks elsewhere still start on request. The separate [look catalogue](../../../docs/specs/v0.4.0-technical-spec.md#10-permanent-looks) gives every resident and visitor slot a fixed appearance.

```
python -B -m tools.shuangjin.population.check                      every rule, then the beds
python -B -m tools.shuangjin.population.lane_furniture --check     five beds, seats and approaches
python -B -m tools.shuangjin.population.looks --check --coverage    outfits, model counts and colour separation
python -B -m tools.shuangjin.population.looks --night-review       all same-model pairs by lamp contrast
python -B -m tools.shuangjin.population.days --near 26             what lies near resident 26, and when they can go there
python -B -m unittest discover -s tools/shuangjin/population -t .  each rule against a broken record
```

## Files

All in [`Content/Data/Population`](../../../Content/Data/Population). Edit the district files, workplaces and haunts by hand and run the check. Rebuild `Beds.json` with `--beds` after furnishing the rooms anew.

For a change of dress, edit [look_outfits.py](look_outfits.py), then run `python -B -m tools.shuangjin.population.looks --write`. Keep the person's model and ID. The first 24 use the original maps. The remaining rows select three dry thread colours, hair, skin exposure, cloth wear, an optional lighter load and height. The colour check works before lighting and wear. It cannot replace the [city readings](../../../docs/reviews/v0.4.0-looks/README.md).

The lamp check estimates the dry dye under a 2850 K lamp at a fixed fabric depth. Require at least 5 CIE76 on the main panel and 12 across main and layer together. Pairs disputed in the [sixth](../../../docs/reviews/v0.4.0-looks/sixth/pairs.tsv), [seventh](../../../docs/reviews/v0.4.0-looks/seventh/pairs.tsv) or [eighth study](../../../docs/reviews/v0.4.0-looks/eighth/pairs.tsv) need at least 11 and 22. Trim cannot make up a shortfall. Long coats and aprons still get an additional check.

Run `python -B -m tools.shuangjin.population.looks --night-review` to see the disputed pairs first, then the rest by lamp distance. Keep earlier reports in [looks.py](looks.py) when adding a new one to `FOLLOWUPS`. The key lists every objection, including split votes. On the blind sheets, the original disputed pairs stay adjacent. New pairs appear together where space permits. A third neighbour of the same look must be compared across rows. Check the whole cut in both lights. The pilot's reed cape, for example, hides much of the smock.

| File | One row is |
|---|---|
| `Residents_D1.json` to `Residents_D6.json` | A resident, filed by the district they live in |
| `Looks.json` | One look per resident ID, then the 60 visitor slots numbered 251–310 |
| `Workplaces.json` | A building (`lot`) or a spot outdoors (`atCm`) where somebody works |
| `Haunts.json` | A room (`lot`) or a spot outdoors (`atCm`) where people spend time away from home and post |
| `Beds.json` | One of the 373 beds in the furnished rooms, for a `Resident`, a `Visitor` or `Spare` |

| Field of a resident | Meaning |
|---|---|
| `id` | 1 to 250. 1 to 24 are the people of [`Residents.json`](../../../Content/Data/Residents.json) and work where they stand today |
| `household` | The lot they live in. Whoever sleeps in one lot is one household, lodgers too |
| `bed` | A row of `Beds.json`, used by nobody else |
| `workplace`, `room`, `post` | Where they work, in which room (empty outdoors) and as what |
| `shift` | `Day`, `Late` (afternoon to midnight, so it overlaps with Day) or `Night` |
| `kind`, `model` | The seven resident kinds of the baseline and the model 1 to 24. A model only serves its own kind |
| `frail` | Keeps their line when the hero comes. The habit shows it in a stick, a bent back or a slow step |
| `habit` | One thing to recognise the person by |
| `ties` | One to three `Friend`, `Quarrel`, `Owes` or `Owed`, always entered on both sides, beyond household and workplace |
| `day` | Where they are in each of the seven parts of the day, see below |

### A day

`day` has the keys `dawn`, `morning`, `midday`, `afternoon`, `dusk`, `evening` and `night`, in this order. Each holds a list of one to four entries. The first is the habit, the others are what the person does instead on some days.

| Entry | Where that is |
|---|---|
| `Bed`, `Home`, `Work` | Their own bed, household and post |
| `@57` | The home of resident 57 |
| Any other | A row of `Haunts.json` |

| Field of a haunt | Meaning |
|---|---|
| `id` | Indoors the id of the room. Outdoors a name of its own, or that of a workplace outdoors at the same spot |
| `open` | The parts of the day in which people go there |
| `does` | The reason to be there, in one short phrase |

## What the check proves

Every rule and number is in [`check.py`](check.py), and in [`days.py`](days.py) for the days.

- Every resident has a real bed of their own, a workplace that exists and a way on foot to work and to everyone they know.
- Nine in ten live within 100 m of work. [`walk.py`](walk.py) measures from the bed to the spot of work, through rooms, stairs, streets and bridges, and errs on the long side.
- No household has a model twice. No workplace has a model twice on one shift, and copies at work are at least 20 m apart. Where a late shift and a night shift share an evening, the rule for the days below keeps copies apart.
- The pilot, the temple attendant and the watchman serve four times each, every other model at most 14 times.
- Only the watch, constables, signal keepers, inns and the den work at night.
- Frail people, and only they, show a stick, a bent back or a slow step in their habit.
- 60 beds in inns, hostels and lodges are kept for visitors.

For the days:

- The shift sets the frame. Whoever works by day starts at home, works in the morning and the afternoon and sleeps at night. Late and Night have their own frame, and nobody is in bed at any other time.
- At least four parts of a day have an alternative, and no part names one place twice.
- The post is not deserted. Whoever works by day may be elsewhere in the morning or in the afternoon, never in both, and a late worker in at most two of afternoon, dusk and evening.
- Whoever works by day is usually at home at dusk, in the evening or both.
- A haunt is a real room or a spot outdoors that can be reached. Somebody goes there, and only while it is open. A room at somebody's work is open only in parts that at least one of the people there always spends at work. Nobody buys anything outdoors unless a seller has their post there at that time. Around the hour, while shifts change, a post can still be empty: one may leave 20 game minutes early and the next 20 minutes late, and then comes the way there.
- People visit friends only, and only in a part that the friend always spends at home. For the same reason a guest can arrive up to 40 game minutes before the friend.
- Every possible walk from one part into the next, the night into the dawn included, ends in time. The limit is the real time of the part less a minute, at 1.4 m/s: 168 m into dawn, midday and dusk, 420 m into morning and evening, 546 m into afternoon and night. An evening out ends at most 168 m from bed. Only the way home from work may be longer.
- Nine in ten walks from habit to habit are at most 100 m. Staying where one is counts as a walk of 0 m.
- Two people with one model are never in one building, nor within 20 m of each other, in the same part. Nor may one follow the other from one part into the next, except at work, as when one constable relieves the next. Homes next door do not count for the 20 m. On the way from one place to the next copies can still pass each other.

Whoever is at home, or visits somebody, is measured at the bed. That is the far end of the house.

## Beds

There are enough beds in the city, but not beside the wharves and the offices.

| District | Work here | Sleep here | Private beds | Lodging beds | Kept for visitors | Spare |
|---|---:|---:|---:|---:|---:|---:|
| D1 · Wharves | 20 | 1 | 1 | 0 | 0 | 0 |
| D2 · Market | 28 | 34 | 34 | 0 | 0 | 0 |
| D3 · Guild and Customs | 31 | 27 | 26 | 13 | 6 | 6 |
| D4 · Lantern Street | 71 | 68 | 64 | 86 | 51 | 31 |
| D5 · Terraces | 57 | 68 | 80 | 0 | 0 | 12 |
| D6 · Headland | 43 | 52 | 53 | 16 | 3 | 14 |
| **City** | **250** | **250** | **258** | **115** | **60** | **63** |

- **D1 has one bed, a pallet in the loft of the den.** It is the only bed within 100 m of the piers. The freight court has one more, across in D2. Sixteen of the 20 who work in D1 walk further than 100 m, three of them down from D5.
- **The Customs House and the Port Guildhall** have at most one bed within 100 m.
- **D2 is full.** No lodging stands on the market island, so visitors who land there cross a bridge to sleep.
- Two lodgings have no bed at all, the court guesthouse `D4-09` and the courier hostel `D3-42`. Each is one floor of hall, kitchen and alcove.
- 16 of the 373 beds are pallets on the floor. A canopy bed counts for one person, though it is 1.3 m wide. The 86 bedding rolls do not count.
