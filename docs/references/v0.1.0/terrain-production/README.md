# Crescent Meadow — revised terrain source-art pass

Started for [PR #3](https://github.com/zunsxl/the-winds-of-murim/pull/3) on
`v0.1.0-spec`, based on `f9ab0821b0820685a6d9d0e0979361825a4288d7`.
Owner instruction: “Start production art with the Crescent Meadow terrain and environment.”
Revision instruction following independent Designer review: “Implement the changes.”

**Status: initial source art for review, not final environment art or shipping approval.**
The subsequent [complete source-pack pass](../production/README.md) now supplies
the remaining contracted meshes, textures, UI art and fonts. This terrain report
remains scoped to the original seven rasters and their geometry.
This pass creates the seven ART-001 rasters and the terrain/layer foundation for
ART-017. It does not change the approved direction, product inventory, technical
contracts, decisions, game code, or gameplay data.

## Review images

- [Terrain perspective](terrain-perspective.png): exported elevation and ground-layer colours from the river-gap end.
- [Overview and measured areas](terrain-overview.png): mountain to the west, shelves facing inward, eastern river, ridge boundary, meadow and shelf candidates.
- [Shelf and cascade detail](terrain-detail.png).
- [Full outer-land extent](outer-land.png).

These are plots of the exported source files, not generated landscape concepts or
Unreal captures. The simple colours distinguish layer weights; they are not new
palette decisions or substitutes for ART-002 materials. No tree, rock, sky, or
water-shader asset is pictured. Broad terrain forms still need erosion/detail and
composition review with the actual environment assets at the working camera.

## Delivered source files

All seven files are in `ArtSource/v0.1.0/Landform/`, at 4033 × 4033 pixels, using
the approved north/up, east/right orientation and two-metre spacing.

| File | Source format |
|---|---|
| `T_HomeValley_Height.png` | 16-bit grayscale; approved elevation encoding |
| `T_HomeValley_Layer_Turf.png` | 8-bit grayscale |
| `T_HomeValley_Layer_ForestFloor.png` | 8-bit grayscale |
| `T_HomeValley_Layer_Earth.png` | 8-bit grayscale |
| `T_HomeValley_Layer_Scree.png` | 8-bit grayscale |
| `T_HomeValley_Layer_Gravel.png` | 8-bit grayscale |
| `T_HomeValley_Water.png` | 8-bit grayscale, binary 0/255 |

The approved contracts remain in [technical spec §4.1](../../../specs/v0.1.0-technical.md#41-art-001-home-valley-landform-integration-arch-005)
and [§4.17](../../../specs/v0.1.0-technical.md#417-art-017-outer-land-integration-arch-005).

## Evidence and its limits

[source-checks.json](source-checks.json) records measurements read back from the
exported PNGs, including:

- A largest edge-connected meadow of approximately **29.71 hectares**, with slope at most six degrees and Turf weight at least 128; the minimum is 28 hectares.
- Four qualifying open shelf patches of approximately **1.77, 1.52, 0.74 and 0.68 hectares**, each at the required elevation and slope. The northern shelf is divided by its tributary; the other two main shelves remain whole.
- Ridge crests within **sixteen metres** of the approved curve across 720 sampled normal transects, excluding the permitted outlet neighbourhood; the permitted offset is thirty metres.
- One connected water mask with one boundary crossing, close to the specified outlet; channel elevation zero at the cascade top and minus eight metres below it.
- Ground weights summing to exactly 255 everywhere, no Turf or ForestFloor on water, the required outer annulus heights, and the buried minus-twenty-metre border.

These checks are narrower than T-ENG-08. They do not establish continuous-width
water spline quality, final wet/snow appearance, tree placement budgets,
all-facing camera readability, or complete source/runtime acceptance. Crest
height transitions between the western mountain and low ridges need visual
classification at integration; measured western and low-ridge ranges are
reported separately rather than claiming every transition belongs to one band.

The scoped source-only `art-quality` gate passes for all seven ART-001 files;
see [art-quality.json](art-quality.json). It was run without `--require-imported`.
Its credit check does not detect an absent `ArtSource/ART_README.md`, so its PASS
is **not** evidence that the required central credit record is complete.

## Changes from the independent review

The initial pass passed its narrow format/geometry checks but had three real
source defects: uphill channel beds, a visible closed river ending, and an abrupt
outer-land seam. This revision addresses their causes:

1. The channel operation sets the final bed elevation, filling depressions where
   necessary, rather than retaining the lower of the existing ground and the
   intended profile. Tributaries join the receiving grade, and the river is
   applied last so tributary banks cannot obstruct it.
2. The downstream river continues around an outer foothill to a hidden ending
   near north −3200 m, east 1000 m. The foothill's peak target is 150 m, below the
   primary mountain, keeping the outer land visually subordinate.
3. The outer-ground cap blends smoothly across its transition instead of
   switching abruptly at one distance.

Shelves now have different orientations, proportions and curved outlines, with
gradual vegetation-layer transitions. The three tributaries use different
authored routes instead of repeating one sinusoidal shape. The meadow and shelf
requirements were rechecked after these changes.

[geometry-checks.json](geometry-checks.json) records additional regression checks
against the **exported PNGs**: downstream height samples from the authored
[channel-centrelines.json](channel-centrelines.json), adjacent height differences
around the former cap, and river-ending sightlines across sampled permitted
camera configurations. The three-centimetre raster allowance and five-metre
seam-detection threshold are inspection tolerances, not new game tuning or
amendments to the art contract. They distinguish tiny interpolation/quantization
effects from the original metre-scale flow reversals and 23-metre discontinuity.
The camera sweep includes the reviewer's reproduction position and ignores the
last twelve metres of each sightline so an abrupt termination wall cannot count
as hiding its own endpoint. This is sampled terrain-only evidence, not a proof
for every continuous camera pose or a substitute for in-engine review.

### Independent re-review

The same Designer-profile reviewer rechecked the revised source on 2026-12-03
and reported: **“all three original findings are resolved at source-art level.
No new blocking findings in this pass.”** This is review evidence, not owner
approval of the final landscape.

- Independent downstream sampling at approximately 0.4 m intervals found no
  rise in the main river or north stream; the largest rise elsewhere was
  0.00453 m, within raster quantization tolerance.
- A separate sweep of 4,000 randomized permitted camera poses and 112 targets
  derived from water-mask pixels produced 33,835 in-frame sightlines with no
  visible termination. The minimum terrain obstruction was 94.03 m.
- At the former seam's same adjacent samples, the elevation change decreased
  from 23.19 m to 0.37 m.
- Shelf and tributary variations were judged sufficient to address the initial
  visual feedback for continued terrain development; the lower outer shoulder
  remains subordinate to the main mountain.

All eleven original source checks, the three added regression checks, and the
scoped ART-001 source-quality gate pass on this revision. Runtime and final
appearance validation remain pending as described below.

## Provenance and handoff

Every supplied raster was made for this project by original numerical terrain
authoring in [generate_landform.py](generate_landform.py). No reference-image
pixels, game extracts, purchased packs, or third-party art were used. External
asset licences are not applicable to these seven original files. Exact source
paths and SHA-256 hashes are in [provenance.json](provenance.json).

The Designer profile excludes editing `ArtSource/ART_README.md`; the documentation
owner must register these seven paths as ART-001, supporting ART-017, with this
origin record before shipping. This report supplies the credit information but
does not replace that required central record. The checkout also has no
`.gitattributes`; the implementation/bootstrap owner must establish the approved
Git LFS rules before these PNGs are published. This pass is local and uncommitted.

Remaining environment work includes ART-002 ground materials, ART-003 rock
forms, ART-004/005 vegetation, ART-006 water textures, ART-007 surrounding ranges,
and sky/weather art. Natural-environment library candidates still need sourcing
checks for commercial use and public redistribution, as required by DEC-057.

ARCH-005 integration must import the maps with §4.1 settings, build the water
splines and vegetation, add the surrounding ranges, and run T-ENG-08. In
particular, verify the downstream river termination is hidden from every
reachable camera view and the outer border is buried by ART-007. Source-level
termination sightlines are now checked numerically; final runtime occlusion
and the future ranges mesh still require engine validation. The current repository has
no Unreal project or integrated scene to run that review against.

## Reproduction

From the repository root, using Python with NumPy, SciPy, Pillow and Matplotlib:

```sh
python docs/references/v0.1.0/terrain-production/generate_landform.py
python docs/references/v0.1.0/terrain-production/inspect_landform.py
python docs/references/v0.1.0/terrain-production/check_geometry.py
python quality-gates/run_gates.py art-quality --spec docs/specs/v0.1.0-technical.md --art-id ART-001 --format json
```

The first command overwrites this pass's seven source PNGs, provenance record,
and reference channel-centreline record. The second reads the PNGs, records
measurements, renders the reference plots, and exits unsuccessfully if one of
its listed source checks fails. The third checks the review regressions and
likewise exits unsuccessfully on a failure. These
are offline art-authoring and inspection scripts, not game implementation.
