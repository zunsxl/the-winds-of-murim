# v0.1.0 Designer mockups — MR-1 through MR-4

Illustrative references only. These are not production assets or captures from Unreal Engine. They respond to [the Designer request on PR #3](https://github.com/zunsxl/the-winds-of-murim/pull/3#issuecomment-7363016709), using product-spec Draft 3 at commit cf2418121c13de3b5b115ae8ab232cf9c037340a.

## Owner choices and handoff to the Product Manager

- The owner requested “more... open flat space”, then “Give me three more options. Keep it balanced.” MR-1 was expanded with D, E, and F as explicitly requested exploration, without editing the inventory.
- **Selected landform: E — Crescent Meadow.** Exact reply: “E — Crescent meadow”. It uses a broad continuous meadow along an inward-facing mountain flank, generous natural lower shelves, a river near the opposite edge, and balanced wooded slopes and edge groves.
- E is not a currently listed L-A/L-B/L-C option. **PM action required:** incorporate the owner's E selection and its option text into Family L and the corresponding decision entry. Do not record it as L-B without describing the amendment. The Designer has not edited the PM-owned spec or its inventory.
- **Selected Family U: U-A — Paper slip. Selected Family N: N-A — Fertile broadleaf valley.** Exact owner reply: “UA, NA”. All three material boards use selected E and the fixed S-A lighting requested for MR-3.
- **Selected Family S: S-A — Clear mountain air.** Exact owner reply after the MR-4 comparisons: “S-A.”
- **All four family choices are complete in the design conversation.** PM action required: update the family inventory selections and matching product decision entries, then take the product spec through its applicable approval process. Choosing these references does not independently approve the full product spec.

## MR-1 — landform

All studies use Summer, daytime, Clear weather and the N-A/S-A look. The six terrain zones and outer land are represented, with above-treetops close-view insets. There are no buildings, cultivated fields, roads, people, or animals. Natural vegetation placement and generated surface detail are illustrative, not exact terrain geometry.

The original options were revised to give the owner more flat ground. These three remain comparison history after selection of E:

| Option | Reference | Distinction |
|---|---|---|
| L-A revision 2 | [ART-001-L-A-r2.png](ART-001-L-A-r2.png) | Mountain at the head; wide clearings on both riverbanks |
| L-B revision 2 | [ART-001-L-B-r2.png](ART-001-L-B-r2.png) | Mountain flank; largest uninterrupted floor, very open treatment |
| L-C revision 2 | [ART-001-L-C-r2.png](ART-001-L-C-r2.png) | Central elevated spur and two streams meeting below it |

The owner then requested three more balanced studies:

| Study | Reference | Distinction | Status |
|---|---|---|---|
| D — Broad basin | [ART-001-exploration-D.png](ART-001-exploration-D.png) | Central meadow with substantial woodland pockets and head mountain | Not selected |
| E — Crescent Meadow | [ART-001-exploration-E.png](ART-001-exploration-E.png) | Broad connected meadow beside mountain frontage and outer river curve | **Owner selected; PM inventory update pending** |
| F — Stepped valley | [ART-001-exploration-F.png](ART-001-exploration-F.png) | Two broad natural levels joined by a gentle grassy slope | Not selected |

![Selected E — Crescent Meadow](ART-001-exploration-E.png)

The exploratory footer is retained as generation provenance. Subsequent selection is recorded above. In E, feeder water is intended to originate inside the mountain; the far-right river bend must remain inside the ridge ring, not become a second external opening during terrain construction. This is a topology constraint, not permission to copy generated ambiguities.

## MR-2 — clock panel

All options have the same two original schematic terrain backdrops: bright snow-covered ground by day, and an Overcast night. The backdrops are not landscape proposals. Typeface files are actually rendered, not approximated by image generation. Sizes and placement are visual studies, not delivery contracts.

| Option | Reference | Typeface used | Tradeoff |
|---|---|---|---|
| U-A — Paper slip | [ART-012-U-A.png](ART-012-U-A.png) | EB Garamond, regular/bold | Least vertical obstruction; compact control labels need in-engine size checks |
| U-B — Ink dial | [ART-012-U-B.png](ART-012-U-B.png) | Source Sans 3, regular/bold | Strong dial emphasis and readable type; larger corner footprint |
| U-C — Hanging scroll | [ART-012-U-C.png](ART-012-U-C.png) | Source Serif 4, regular/bold | Strongest scroll character; takes more of one screen side |

Each board shows the date, sun/moon dial, weather symbol and word, speed, pause and three speed controls, F1 hint, all five weather symbols and words, and four looks of the Ordinary control. While running only Ordinary is selected; while paused only Pause is selected. Shape marks and underlines distinguish selection in addition to color. Year 1 / Winter / Day 2 is illustrative calendar content, not an initial-state change.

The Designer recommends U-A for its compact footprint. Source Sans 3 and Source Serif 4 are the current family releases used to render the spec's Source Sans and Source Serif candidates; their exact names and file hashes are recorded in font-provenance.json. No production font choice is made by rendering them.

![U-A — Paper slip](ART-012-U-A.png)
![U-B — Ink dial](ART-012-U-B.png)
![U-C — Hanging scroll](ART-012-U-C.png)

## MR-3 — materials and vegetation on E

Summer is the main overview, with Spring, Autumn and Winter comparisons and a close management inset. S-A remains the fixed lighting treatment. The selected landform's meadow, inward mountain shelves, river side and outlet are maintained across the three options; generated details are not metrically identical.

| Option | Reference | Distinction |
|---|---|---|
| N-A — Fertile broadleaf valley | [ART-002-007-017-N-A.png](ART-002-007-017-N-A.png) | Rounded warm-grey rock, rich green ground, blossom in spring, red/gold autumn |
| N-B — Green floor under grey crags | [ART-002-007-017-N-B.png](ART-002-007-017-N-B.png) | Cooler fractured rock, pale bark and cliff pine, stronger high/low contrast |
| N-C — Maple valley | [ART-002-007-017-N-C.png](ART-002-007-017-N-C.png) | Warmer green ground, layered rock, maple-led autumn and tawny margins |

The Designer recommends N-A for the clearest four-season distinction. N-B strengthens mountain readability; N-C emphasizes autumn. The boards do not prove exact tree species, every inventory variant, motion, fades, or runtime legibility. N-C's layered dark stone and maple leaf shapes must be checked against the written option in subsequent asset studies; the reference does not supersede it.

![N-A — Fertile broadleaf valley](ART-002-007-017-N-A.png)
![N-B — Green floor under grey crags](ART-002-007-017-N-B.png)
![N-C — Maple valley](ART-002-007-017-N-C.png)

## MR-4 — sky, light, weather, and motion

All three boards use selected Crescent Meadow and N-A materials. Each shows Summer / Clear / Dusk as the main overview, a close management inset, and smaller Summer / Rain / Dusk, Summer / Mist / Dusk, and Winter / Clear / Day panels. This preserves the requested comparisons without changing the landform or vegetation family.

| Option | Reference | Distinction | Status |
|---|---|---|---|
| S-A — Clear mountain air | [ART-008-011-S-A.png](ART-008-011-S-A.png) | Clean sun/shade separation, restrained fine rain, thin low mist bands | **Owner selected: “S-A.”** |
| S-B — Bold weather | [ART-008-011-S-B.png](ART-008-011-S-B.png) | Cloud-shadow patches, slanting rain bands, denser localized mist | Not selected |
| S-C — Soft seasonal light | [ART-008-011-S-C.png](ART-008-011-S-C.png) | Diffused lower-contrast light, lighter rain, distant haze, blue-white winter light | Not selected |

![Selected S-A — Clear mountain air](ART-008-011-S-A.png)
![S-B — Bold weather](ART-008-011-S-B.png)
![S-C — Soft seasonal light](ART-008-011-S-C.png)

The steep overview does not expose the sky dome; these images compare its effect on terrain. The spec's cloud-cover shapes, sun/moon positions, night appearance, falling snow and motion still require later visual/runtime review. Clear winter panels show settled snow, not active snowfall. Static illustrations cannot verify foliage sway, water speed, cloud drift, or leaf fall. None of these limits changes the selected S-A option's written requirements.

## Provenance and sourcing checks

- Landscape generation: built-in image_gen. Original prompts and targeted edit instructions are saved in [landform-prompts.txt](landform-prompts.txt), [material-prompts.txt](material-prompts.txt), and [sky-weather-prompts.txt](sky-weather-prompts.txt). Later studies used earlier project-generated illustrations as references. No external game image or extracted asset was used as an image input.
- Clock panels: original programmatic drawings with Pillow and actual candidate font files. Weather marks, dial, controls, and matched schematic backdrops were drawn for these studies. They are illustrative art, not game UI implementation.
- **Typeface availability and license checked:** [EB Garamond](https://github.com/google/fonts/tree/main/ofl/ebgaramond), [Source Sans](https://github.com/adobe-fonts/source-sans), and [Source Serif](https://github.com/adobe-fonts/source-serif). All three retrieved font distributions carry SIL Open Font License 1.1. Local license copies are under licenses/ and exact download URLs and SHA-256 hashes are in [font-provenance.json](font-provenance.json).
- Fonts were downloaded only for mockup rendering; font binaries are not included as runtime assets. OFL notices must accompany any later font redistribution. Reserved-name restrictions apply to modifications. No new license clearance is claimed for environment assets.
- **Natural-environment library sourcing remains unverified.** The N options describe sourcing strategies, not selected products. No library asset was acquired, committed, or approved for shipping. Candidates must be evaluated against the chosen N treatment and their actual commercial-use terms at the production sourcing stage.

## Visual checks and limits

Reviewed labels, landform distinctions, open-space balance, uninhabited scope, seasonal panels, close-view insets, UI text, weather states, and pause/selection appearance. Corrected an initially low close-view camera and an apparent second upstream ridge gap in early MR-1 attempts before producing the delivered studies. Corrected clock-control text fit before delivery.

The landscape boards are illustrative camera interpretations, not validated engine cameras. Exact vegetation identities, topology, terrain gradients, scale, weather animation and all-distance readability still require implementation review. UI backgrounds deliberately test light/dark contrast without proposing a competing landscape style. No production art gate is claimed passed; these are reference mockups without art-delivery contracts.

No change is made to approved docs/art-direction.md, game code, the product spec, the ART inventory, or product decision entries. No family choice remains pending in this handoff: the owner selected E / U-A / N-A / S-A. The Product Manager must reconcile those choices into the spec and decisions, including the new E landform option, before requesting product-spec approval.
