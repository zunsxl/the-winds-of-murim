# Combined build · targeted comparisons

[Look review](../README.md) · [Contact sheets](cast/README.md) · [Capture key](capture.json) · [Frame index](frames.tsv) · [Pair decisions](pairs.tsv) · [Sheet and reading hashes](sheets.json)

At `e3a9269da` both readers distinguished **63 of 84 pairs** in every setting. They agreed on 36 of the 42 comparisons rejected in the fifth study, and 16 of the 18 pairs on the reed cape, gold crown and scaled armour models. The overall sample decisions were 0 passes, 18 failures and 0 blocked. A reader can distinguish two looks and still reject a colour, a visible defect or an incomplete view.

The four runs cover 110 looks, including all 36 new dye recipes and every model. Each has a dry full figure at noon and night on Epic and Low at the 75° player lens. Each pair uses the same camera. Selection includes all fifth-build failures, nearby colours and the rare models. The remaining 200 looks have no role decision on this build. The observations below do not approve the catalogue, the standing cast or any new baseline.

## All 310 looks on Epic

The [full cast at noon and night](epic/cast/README.md) adds the remaining 200 looks on Epic to the original 110. The [620 frame records](epic/frames.tsv) and [capture manifest](epic/capture.json) match the same wardrobe build at `e3a9269da`. The extra frames have no independent decisions. They leave the sample results unchanged.

After capture, `51a52e0c3` integrated the 20 revised equipment animations from `c58babd9a`. The three focused Unreal tests passed after integration. The archival frames predate those animations and the repeat selection below. Both changes invalidate the corresponding cache inputs. Repeat the comparisons on a fresh capture for any new decision.

## What remains open

Both readers rejected 20 pairs. Only the Designer rejected 211/99. Six earlier problems persist on 100/167, 9/148, 124/289, 211/99, 36/29 and 282/75. The 15 other findings include the pilot 2/231 and the watchman 213/219. All 21 need a repeat alongside their same-model neighbours. An objection on either side stays open.

The [lamp comparison](../../../../tools/shuangjin/population/README.md) ranks 1,985 same-model pairs, including the painted originals. It misses important effects of geometry. In the measured reference cloth approximation, 2/231 score 20.2 on the main panel and 21.6 on the layer. Both readers still lost them under lamps. Small colour distances help select comparisons. Large distances cannot dismiss an objection.

The [Designer](D-final.md#d09) and [Art Reviewer](R-final.md#r09) both saw pale brow patches on 165 and 257, dark brows against the grey beard on 129, two residual shadows on the emptied tray on 29 and a bright armhole seam on 160. Compare 160, 197 and 201 to the original weaver side by side. The readers disagree on whether the inner collar defect is inherited. Check the exposed chest on 71 and the host's greying hair separately. The detailed set covers four models at Epic noon. It leaves the other 20 models and nine other optional items without equivalent close evidence on this build.

## Repeat the disputed comparisons

The repeat selection includes every cut where either reader withheld a pass. Here that means 21 pairs on 14 models and all 178 looks using those models, including the original for each. It ignores the order of the lamp estimates. Run from the repository root. Omit `--dry-run` to capture the 712 figures. Use the full [inspection procedure](../README.md#reproduction) for close and wet views and the rest of the cast.

```
python -B -m tools.shuangjin.residents.capture_looks --recheck docs/reviews/v0.4.0-looks/sixth/pairs.tsv --dry-run
```

## Readings

Each row used two fresh Gemini 4 Neon sessions on the capture machine at high effort. Each saw the same anonymous full-figure comparisons in the same order. Both first readings were recorded before either reader received the key, [standing comparisons](control.json), direction board and two lighting references. The controls show the original garments at Epic noon and Low night. The last row examines the [52 detail views](detail-key.json) separately. Each session opened at most 15 images. The notes omit local paths and quote the responses. The hashes cover the original text.

| Models | Designer | Art Reviewer |
|---|---|---|
| 09, 06 | [D01](D-blind.md#d01) → [FAIL](D-final.md#d01) | [R01](R-blind.md#r01) → [FAIL](R-final.md#r01) |
| 02, 03 | [D02](D-blind.md#d02) → [FAIL](D-final.md#d02) | [R02](R-blind.md#r02) → [FAIL](R-final.md#r02) |
| 22, 12 | [D03](D-blind.md#d03) → [FAIL](D-final.md#d03) | [R03](R-blind.md#r03) → [FAIL](R-final.md#r03) |
| 24, 19 | [D04](D-blind.md#d04) → [FAIL](D-final.md#d04) | [R04](R-blind.md#r04) → [FAIL](R-final.md#r04) |
| 04, 11, 07, 08 | [D05](D-blind.md#d05) → [FAIL](D-final.md#d05) | [R05](R-blind.md#r05) → [FAIL](R-final.md#r05) |
| 13, 20, 14, 17 | [D06](D-blind.md#d06) → [FAIL](D-final.md#d06) | [R06](R-blind.md#r06) → [FAIL](R-final.md#r06) |
| 21, 05, 01, 18 | [D07](D-blind.md#d07) → [FAIL](D-final.md#d07) | [R07](R-blind.md#r07) → [FAIL](R-final.md#r07) |
| 10, 15, 16, 23 | [D08](D-blind.md#d08) → [FAIL](D-final.md#d08) | [R08](R-blind.md#r08) → [FAIL](R-final.md#r08) |
| Details · 03, 09, 13, 18 | [D09](D-blind.md#d09) → [FAIL](D-final.md#d09) | [R09](R-blind.md#r09) → [FAIL](R-final.md#r09) |

Letters A–H in the [pair list](pairs.tsv) correspond in order to rows 01–08. The next two digits give the sheet. The two verdicts refer to distinctness at the player lens alone. Inspect any disagreement before changing colours.

The final two readers compared three heads and shoulder views on each of four models, then complete and light loads from the back, forced levels 0–2 and a matched side view of each load. The shipwright, inspector, tea host and weaver cover the earlier concerns about hair roots, the upper arm, the tray and the collar. These are Epic noon diagnostics. Rain and other angles require a further pass.
