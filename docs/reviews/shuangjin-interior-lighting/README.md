# Shuangjin interior lighting

[ART-042 brief](../../specs/v0.2.22.md#follow-up-study--interior-lighting) · [Technical checks](../../specs/v0.2.22-technical-spec.md#follow-up-study--interior-lighting) · [Rebuild](../../../tools/shuangjin/engine/README.md#interior-lighting) · [Previous study](../shuangjin-working-surfaces/README.md)

**Stage B lighting study.** Keep a working surface and the next step visible when the sun leaves a room. Preserve cool intervals outside, the difference between open and closed shops, and the existing hour at which lamps go out. [DEC-167](../../decisions.md#visual-production-contract) governs the comparison. The earlier Stage A and B findings stay open. There is no accepted current city baseline to replace. Stage C remains deferred to packaged shoulder play and combat.

## Native comparisons

| Epic view | Starting frame | Revised frame | Cue |
|---|---|---|---|
| Canal Warehouse, night | [Before](before/warehouse-climb__night.png) | [After](after/warehouse-climb__night.png) | Follow the tread edges to the barred opening and turn onto the landing. |
| Watch store, clear noon | [Before](before/interior-D6-02_Store__noon.png) | [After](after/interior-D6-02_Store__noon.png) | Find the worktable, stool, coat and post with the lamp circuit off. |

The PNGs are unchanged editor outputs with adjacent JSON sidecars. The [Epic](epic.tsv) and [Low](low.tsv) inventories identify every compared frame and sidecar by SHA-256. Other native images and metadata remain local in `Saved/Night/{before,after}/{epic,low}`. Reproduce the candidate with [the extra view groups](plan.json) and the commands below.

## Survey and changes

The [room survey](../../../tools/shuangjin/dressing/shells.py) and the staged furniture and lights cover 205 buildings with 797 enclosed room records. Exclude the eight open sheds, porches, galleries and the exposed signal fire. The counts below distinguish exterior openings from the softer light they return inside. The warehouse also has three direct patches at the west bars and two returns from the stair and open hoist well.

| District | Buildings | Enclosed rooms | Added practicals | Direct window spots | Diffuse returns |
|---|---:|---:|---:|---:|---:|
| D1 | 1 | 7 | 0 | 3 | 3 |
| D2 | 24 | 88 | 4 | 57 | 54 |
| D3 | 52 | 242 | 23 | 176 | 138 |
| D4 | 50 | 203 | 29 | 126 | 119 |
| D5 | 44 | 172 | 22 | 142 | 112 |
| D6 | 34 | 85 | 19 | 72 | 51 |
| Total | 205 | 797 | 97 | 576 | 477 |

- Use existing wick or fire positions for 41 oil lamps, 24 floor lamps, 14 ranges, three clay stoves, two braziers and two candle pairs. Place six more oil dishes on closed chest lids in occupied sleeping rooms. Add five mounted lanterns at the freight stair, rack aisle, Guildhall stair and inn landing. No new model, door, collision or navigation surface.
- Aim window light inward from the surveyed openings. Bound the spread by walls and adjoining storeys. Keep daylight independent of the lamp circuit, with a softer response to rain and a lower level at night. If the Crossings atmosphere profile fails validation, the shared fallback leaves these window lights off. Keep practicals out of closed lots. Leave the unlit beacon, exposure, profile, field of view and street-light schedule alone.
- A room assignment does not prove a readable route. Seven rooms have no dedicated source in this count. The Slip and QuayDoor at D1-01, D2-20_R3, the Customs strongroom, Guildhall gate and teahouse Wings and Linen depend on adjoining light or open access. Check their entrances in motion. Of the 92 small fixture pools, 34 alone reach less than a quarter of the floor at the existing 0.05 lux test level. That calculation excludes sky, neighbouring light and indirect light. Keep those rooms in the next sweep.

## Reproduction

Starting revision `7c2d89ce496599dfdbed90304139d6743b98c051`. Candidate `aaa1badb2b5a7c8d05d42d075fade61ce8406b49`. The persistent map stays at `ab7fc1d308bd0b520a2874359d466eed1e288c2f41bb3e94c4ce8d3bf17e03e1`. The Detail map changes from `67bdec105676f5f9998ba617c543fed44abbf1ee93989488b0448f490e6e56e9` to `fa1fa751ee9a77c11c0f244cb4bbc24c75dbba6a24eac1a0c313875631b1d156`. Use a clean candidate checkout, its editor build and the saved map pair. Inspect before capture.

```powershell
python tools/shuangjin/engine/build_cpp.py
python tools/shuangjin/engine/run.py inspect
$views = 'interiors,passages,district-D1-work,district-D2-work,district-D3-work,district-D4-work,district-D5-work,district-D6-work,warehouse-climb,warehouse-return,teahouse-interior,teahouse-upper,SJ-04-hall,SJ-04-open-exit,SJ-05-street,SJ-03-centre,shop-D2-09-inside,shop-D3-06-inside,customs-climb,district-D6-room-out,district-D2-room-out'
foreach ($preset in 'epic','low') {
    python tools/shuangjin/engine/capture.py --views $views --conditions night --preset $preset --extra-plan docs/reviews/shuangjin-interior-lighting/plan.json
}
```

Epic is 2560 × 1440 and Low is 1920 × 1080. Both use the offscreen Unreal editor viewport at 100% scale with a 75° horizontal field of view. The frame metadata records pose, weather, clock, lamp weight, adaptation and exposure. A `registered` starting frame has a dirty flag from adding the study cameras. Check the identical starting game module, map, atmosphere and city input digests against the clean controls. An `unpaired` frame shows only the revised state. Median, 90th percentile and percentage at or below eight in grayscale describe the full frame. Use these to locate dark views, never to grant visual acceptance.


## What changed on screen

Both presets produced 62 audited Stage B editor stills, including 46 matched starting views each. Camera, size, weather state and lamp weights agree within each pair. The audit returned READY for the metadata on all 124 revised stills. A READY record alone cannot pass an art check.

| Cue | Epic | Low | Follow-up |
|---|---|---|---|
| Warehouse stair at night | The black flight now has a handrail, tread edges and a visible landing. Near-black area on the climb falls from 98.5% to 1.0%. | On the descent the same measure falls from 100% to 0.6%. The boards and rails remain distinct. | Technical Artist to follow the light through both turns with its source behind the player. |
| Warehouse by day | The near treads read in clear and rainy light. The far patch still leaves an interval in the middle of the descent. | Original stair detail largely survives. The landing is still hard to read past the rail. | Rendering owner to check the middle flight at fixed exposure, then repeat with adaptation. |
| Work and sleep | Desk papers, brazier tools and the guest bed separate from their surrounds. The watch table reads at noon. D1 loft and the far side of D5-42 stay very dark at night. | The table and stair improvements carry over. The return can favour the floor over the work at the dye vats. | Technical Artist to inspect the vat rims, shelving and upper sleeping-room exits from the reverse angle. Soften the curved edge on the D6-02 floor and check contact under the table. |
| Closed practice room | Pools on the floor give some footing, but the equipment and way through remain hard to identify. | The same problem remains under the cooler openings. | Lighting owner to check light from the second opening against the staff rack and exit. Preserve the closed night state. |
| Protected controls | The hall opens onto a cooler lane and SJ-05 retains separate dark eaves. The grey hall floor still needs review. | The warm shop and teahouse interiors remain separated from cool exits. | Retain earlier Stage A and B findings. Verify the post and crossing in motion. |

## Independent readings

Each reader saw a different shuffle of the same 32 native images covering eight poses on both settings and both builds. Both sealed their unaided readings before seeing the keys. The image hashes match the inventories. The sample predates the focused Guildhall adjustment below and contains no Guildhall frame.

| Reader | First reading | Key | With context |
|---|---|---|---|
| Designer | [Unaided](reader1-first.md) | [Order and SHA-256](reader1-key.tsv) | [Assessment](reader1-assessment.md) |
| Art Reviewer | [Unaided](reader2-first.md) | [Order and SHA-256](reader2-key.tsv) | [Assessment](reader2-assessment.md) |

**Stage B remains open.** Missing reverse angles, independent reset pairs, controlled walks and full district passes block visual sign-off. Keep the [previous study](../shuangjin-working-surfaces/README.md) and earlier failures in force. Repeat both readings after remediation before any baseline promotion. The editor diagnostics do not establish packaged performance. No automated packaged sweeps were run under [DEC-171](../../decisions.md#automated-playtests-retired).


## Engineering checks

The saved map reloaded with 618 practical lights, 1,053 window components, 32 shadow nominations in use and zero Low fill actors. All 302 doors and eight berths remain. The new spotlights are unshadowed and distance culled. Extra light components have a rendering and update cost. No packaged frame-time measurement was made.

- Crossings integration checks passed, including delayed Detail startup, clock and rain response, independent lamp controls, and restoring intensity and shadows after rebinding at noon.
- The assembly, containment, fixture support and reproducibility suites ran against staged data. One legacy dressing test requires the intermediate room and street caches and was skipped. The new tests read the published tables directly.
- The [fixed exposure controls](fixed.tsv) cover SJ-03, SJ-04 and SJ-05 on both presets. The rain comparison isolates emission, spill and bloom at −2.91 EV. The noon comparison forces the lamps on and off at 0 EV. The evidence audit returned READY for all 70 controls. On the sampled rain views the wall and floor pool goes away with spill while the cool lane remains. Removing bloom leaves the route visible. Reproduce with `python tools/shuangjin/engine/round.py --only lamps`.

## Guildhall follow-up

Only the D3-02 stair cone changed after the study. The original nine-degree beam fell short of the landing in the approach view. Nearly the entire Low frame was at or below eight in grayscale. Aim past the newel, inside the open flight and clear of the seal room partition. See the [four repeat frames](stair.tsv) from `e242a6ff2b7ec6e39fe6b08988d3b3742415ce0a`, Detail SHA-256 `e95745bed5d1e4d4ccc618f25f4ca5b606650782178ae2a84e9078be08b55dce`. Repeat with `--views interior-D3-02_StairFoot --conditions night,noon`. The earlier inventories, controls and readings belong to the first build.

The repeated night view on both presets now picks out the timber post, handrail and first two treads. The doorway beyond stays dim. The noon view keeps the lamp off. All four repeat frames passed the editor still metadata audit.
