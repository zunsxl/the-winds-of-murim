# The residents of Shuangjin

Who lives in the city, where they sleep and where they work: 250 records under the [NPC baseline](../../../docs/npc-baseline.md#the-people), which is still a proposal. The game does not read them yet. Movement, looks and visitors' behaviour are not part of this data.

```
python -B -m tools.shuangjin.population.check                      every rule, then the beds
python -B -m unittest discover -s tools/shuangjin/population -t .  each rule against a broken record
```

## Files

All in [`Content/Data/Population`](../../../Content/Data/Population). **Edit them by hand and run the check.** Only `Beds.json` can be written again, with `--beds`, after the rooms have been furnished anew.

| File | One row is |
|---|---|
| `Residents_D1.json` to `Residents_D6.json` | A resident, filed by the district they live in |
| `Workplaces.json` | A building (`lot`) or a spot outdoors (`atCm`) where somebody works |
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

## What the check proves

Every rule and number is in [`check.py`](check.py).

- Every resident has a real bed of their own, a workplace that exists and a way on foot to work and to everyone they know.
- Nine in ten live within 100 m of work. [`walk.py`](walk.py) measures from the bed to the spot of work, through rooms, stairs, streets and bridges, and errs on the long side.
- No household has a model twice. No workplace has a model twice at the same hours, and copies at work are at least 20 m apart. This covers workplaces only. The check over a whole day needs the routines.
- The pilot, the temple attendant and the watchman serve four times each, every other model at most 14 times.
- Only the watch, constables, signal keepers, inns and the den work at night.
- Frail people, and only they, show a stick, a bent back or a slow step in their habit.
- 60 beds in inns, hostels and lodges are kept for visitors.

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

- **D1 has one bed, a pallet in the loft of the den.** It is the only bed within 100 m of the piers. The freight court has one more, across in D2. Fifteen of the 20 who work in D1 walk further than 100 m, three of them down from D5.
- **The Customs House and the Port Guildhall** have at most one bed within 100 m.
- **D2 is full.** No lodging stands on the market island, so visitors who land there cross a bridge to sleep.
- Two lodgings have no bed at all, the court guesthouse `D4-09` and the courier hostel `D3-42`. Each is one floor of hall, kitchen and alcove.
- 16 of the 373 beds are pallets on the floor. A canopy bed counts for one person, though it is 1.3 m wide. The 86 bedding rolls do not count.
