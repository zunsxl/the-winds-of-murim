# Runtime data for the two crossings

[Build contract](../../../docs/specs/v0.2.21-claude-build-contract.md) · [City design](../../../docs/atlas/cities/shuangjin/README.md)

`python -m tools.shuangjin.survey.runtime_data` writes `Content/Data/Crossings/` from `city.json`. Every page keeps the format, page rules and SHA-256 check of `MurimConfigFileLoader.cpp`: schema 3, revision 20261225, at most 256 rows and 64 KiB per file. Retarget the folder and the loader reads it unchanged. Hashes are lowercase SHA-256 of the exact page bytes with LF endings, so keep the folder out of line-ending conversion.

| File | Content |
|---|---|
| `ShuangjinBounds.json` | Schema 1. Playable X −26400 to 22500, Y −28800 to 28000 cm. The west side reaches 39 m past the plan envelope, the limit of the compiled shelter grid. |
| `ShuangjinDistricts.json` | Schema 1. Six rectangles in the order D1, D2, D3, D5, D4, D6. **Order matters**: the first match wins and D5 overlaps D4. All 213 lot centres classify correctly. The strip east of D3 and north of S150 uses the nearest centroid. |
| `ShuangjinBuildings.json` | Part list and counts for the pages below. |
| `SJ_Lots_D<n>_<pp>.json` | 213 rows. `id` is the plan ID (`D4-01`), `apertureKind` is `OpenStorefront`, `WorkingDoor` or `OpenAir`. The eight working sheds D1-02 to D1-09 have kind and aperture `OpenAir` and no doors, so the root counts 205 standing buildings and 8 open-air structures. |
| `SJ_Spaces_…` | 343 rows, one per storey: `<lot>_Sp_01` is the ground floor. Boxes are lot-local. |
| `SJ_Cover_…` | Axis-aligned dry boxes under roofs, both public galleries and both bridges. A rotated lot is cut into 8 to 17 strips. |
| `SJ_Links_…` | Nine `hub` courts, every street piece, the skiff `canal`, and one `air` recovery path per lot rising from open sky in front of its door. |
| `ShuangjinDoors.json`, `SJ_Doors_…` | Written only from `Staging/Crossings/Placements/doors_*.json`. Rerun after Houses or Landmarks change them. |
| `ShuangjinMotion.json` | Copied from the current build. |
| `GhostCameraConfig.json` | New home pose on the wharf and a title drift from the south channel. |

`Berths`, `Scenes`, `Connectives` and `Stalls` have no rows, so the root omits them. The compiled `ExpectedLots`, `ExpectedDoors` and similar census constants in `MurimCityV3Validator.h` describe v0.2.20 and need the counts in `ShuangjinBuildings.json`.
