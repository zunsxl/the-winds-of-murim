# Shuangjin infrastructure

Bridges, banks, paving, walls, works and boats for the two-crossing city. Everything is generated from [`city.json`](../../../ArtSource/Shuangjin/Crossings/city.json) and the Study 02 dimensions in the [architecture guide](../../../docs/cities/shuangjin/architecture.md).

```
python tools/shuangjin/infra/build.py [bridges banks streets walls works boats]      meshes to Saved/infra_cache, placement tables
python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/export.py --export all [--shots name,name]
python tools/shuangjin/infra/check.py                                                clearances against the drawing
python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/audit.py court estuary walk streets
```

`audit.py` looks for faces seen from behind, which the engine does not draw, and proves the court stays hidden from the bridge. `views.py` names the review cameras. Previews draw front faces only, as the engine does.

## Deviations from the documents

| Where | Document | Built | Reason |
|---|---|---|---|
| Slip screen | A continuous +15 m screen, with water on the right at E291 / S259 (SJ-03) | A round opening, 2.2 m clear, centre E276.44 / S252.90, sill +10.9 m, head +13.1 m, with a stone ring and tiled hood | The screen hid all water. With every real building and tree in place, estuary water fills about 8 % of the opening from the middle of the yard at a 1.6 m eye and 11 % at 2.2 m, from about 330 m out. The rest is sky, trees and the far quay. Approved by the lead on 25 December 2026. The inlet is 10 m below the walk, so no opening on this stretch can show it from E291. It stays a sideways glimpse through the northern gap. |
| Slip screen, bank wall, sling and tile lanes | Tops at +15, +11 and +13 m | Heads step below those levels | Study 02 asks for a stepped edge with no fortress face. |
| West walk | 3.4 m clear in the survey, +14 m roof limit | 2.56 m under the tie beams | Both cannot be met. The roof limit protects the view. |
| North crossing | Three masonry spans on the elevation sheet | Masonry piers with a timber cart deck | Build brief. Openings, clear deck and navigation box follow the sheet. |
| Orchard rill | A continuous channel in the survey | Open for about 145 m, in a covered culvert under lanes and where the bank rises above the water | Water cannot climb the graded banks. |
| South arch | Drawn parapet line | Treads follow it, 0.55 m goings up and 1.0 m down | Keeps the silhouette an arch. The survey carries the same treads. |
