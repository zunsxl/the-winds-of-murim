# Shuangjin · Original city, second reading

**Starting revision `85dbeb27f` · Independent visual evidence · Stages A and B**

The strongest moment is still the first sight of the Martial Hall across wet stone. The largest gap is the journey back. Shuangjin can make me want to enter a building. It is much less consistent at making me curious about the next stretch of street when I leave one.

## The reference comparison

I inspected both supplied references, the Shuangjin arrival and rain concepts, the court, wharf and orchard boards, the Goldrice study and the Yunchuan atlas.

In [street.webp](../../../docs/references/visual-fidelity/street.webp), my eye travels from the heavy projecting roofs to a succession of smaller, silver-edged roofs, through a luminous opening to several mountain shapes. A second journey runs along the ground, through irregular wet surfaces into a shadowed passage. The red light gives the darkness a human purpose. There is considerable uncertainty about what lies beyond the nearest building.

In [field.webp](../../../docs/references/visual-fidelity/field.webp), the sun is extraordinarily bright, yet the lower foreground retains weight. A narrow reflection, bent stalks and successive banks carry the eye toward a small vertical landmark. The distant shapes have room around them.

The Shuangjin boards translate those relationships particularly well through working architecture. The hoist interrupts the skyline, a boat occupies the arch, water drains from the gallery and the staff rack stands beside a place to practise. The original running city often contains those ingredients separately. Its weakest views leave them disconnected.

The governing requirements are [art direction §§1–2, 5–7](../../../docs/art-direction.md#L13), [visual fidelity §§53–89](../../../docs/visual-fidelity.md#L53), [ordinary routes and working edges](../../../docs/city-life-contract.md#L7) and [v0.2.22 AC-001–004](../../../docs/specs/v0.2.22.md#L41). Preserve the measured city, public clearances, existing functions and lighting schedule.

## Largest perceptual gaps

| Goal | Epic · 2560×1440 | Low · 1920×1080 |
|---|---|---|
| **F-01 · Port at first light** | At 07:15 the crown has lovely modelled stone and dappled shadow. At `wharf-quay` the broad dazzling pavement and golden air overwhelm the finer distinctions between cargo, loading shade and waterfront. | Stronger outline on the warehouse and barrels, harder shadows and a conspicuous bright strip down the pavement. The receding bank loses much of its identity. The sheltered porcelain at noon becomes particularly dark. |
| **F-02 · Shelter in rain** | At 18:30 the little lamp at `SJ-05-street` lights the post beautifully. Behind it the task is difficult to identify. The roof silhouette ends against a broad, comparatively empty sky and a continuous wall. `SJ-05-ridge` has more depth, but the tree and middle roofs absorb the ridge. | The street stays navigable. Near timber, middle roofs and distant terrain have less separation, especially around the grey opening behind the tree. The puddle highlights can become more conspicuous than the dry threshold. The canopy desk at customs recedes into its own shadow. |
| **F-03 · Home after closing** | At 22:30 `SJ-04-open-exit` makes a convincing invitation outdoors. The room facing the writing is almost continuously amber, including the equipment and wall. The watch cottage has an unexpectedly pervasive blue fill. | The warm watch cottage and blue street are especially effective. Elsewhere the dark intervals swallow information. The D2 tea shop’s right-hand work surface, baskets and approach step are difficult to distinguish. The hall's crossed lattice shadows have unusually hard geometric boundaries. |
| **F-04 · Weather through movement** | The sheltered landing and exposed court separate well. Reflections still form large hard-edged fields interrupting the paving. The rapidly turning hall views sacrifice fine outlines, and a changing pattern remains on the close wall even at rest. | The arch opening fills with pale low haze that weakens the far bank and the distinction between water and air. Rain reflections have more conspicuous broken grain. The changing diagonal pattern on the close wall is substantially stronger. |

## Where the sequence needs attention

### 1. The bank and the return turn — Composition artist

**Visible failure on both presets.** The journey loses its progressive disclosure at `SJ-02-5-back`. From approximately 31–36.5s in `gate` (V006 Epic, V003 Low), the eye encounters plaster, a lamp and a curve in the paving. The curve is useful. The wall occupies almost the entire remaining view. The approach offers very little advance evidence of shelter, work or the next opening.

This remains apparent in neutral noon, haze disabled, EV100 0, with the scale figure, and in dressed dawn, noon and night. It is a composition problem even before lighting. The repeated framed masonry along `SJ-02-0-out` through `2-out` also establishes a much stronger impression of fortification than of a working waterfront.

Use the existing eaves, supports, shelving and dry margins to make the turn and a resting place for a load readable earlier. Give the closest silhouette enough weight to frame the first glimpse beyond it. Preserve the deliberate concealment of the court. Keep the moon opening, low entry, four-metre public bank and clear practice floor.

The shelves near 51–56s initially read to me as books left outside. The original [tile-drying construction](../../../tools/shuangjin/infra/walls.py#L1411) explains them as stacks from a firing. Their very dark, regularly spaced rectangular silhouettes lose that occupational distinction. The sail and arch glimpsed between them are an excellent reward. Preserve that view.

**Recheck** `SJ-01-crown`, `landing`, `arch`, every `SJ-02` direction and especially `3-out`, `4-back`, `5-back`. Compare the same neutral and dressed controls. In `gate` protect the first sliver of warm light at 6–9s, the moon opening at 10–18s, the hall reveal at 19–25s and the water and sail at 53–56s. Require a recognizable next move during 31–36.5s with the lamp off.

### 2. The beacon and water — Atmosphere artist

The centre sightline is genuinely valuable. At `SJ-03-centre` the tower roof and crossed supports survive unlit wet noon on both presets. The silhouette is more tenuous on Low. At rainy dusk the glowing chamber helps considerably.

On the `axis` walk (V004 Epic, V005 Low), the approaching eave begins cutting into the tower around 3.9–4.0s. By 4.6s the tower is lost. At E285 around 5s and E282 around 8s it is hidden. A sliver returns around 10.8–10.9s and the whole roof is clear again by approximately 11.5s. This is credible foreground occlusion. The requirement permits the western interruption.

**Visible shortfall on both presets.** At the centre the square opening on the right is a weak indication of water in rain and dawn. I can find a faint horizontal band, a roof edge and distant outlines in the native image. At ordinary viewing size it reads as a bright hole. Night separates the horizontal water surface more convincingly. The much stronger `SJ-03-water` moon view is a different bearing and cannot establish the centre result.

**Missing proof.** The fixed-exposure `rain-nolamps` control removes practical spill while retaining a glowing beacon. `rain-noemission` retains its illumination. Neither demonstrates a completely extinguished signal at rainy dusk. The unlit wet-noon control is useful but has different daylight. Preserve the existing silhouette and repeat the centre comparison with the signal genuinely dark under matched weather, then follow the lateral cutoff and recovery.

The independent air controls show progressive contrast loss. With local pockets the rain ratios at 6/35/100/253 m are approximately 1/.86/.59/.33 Epic and 1/.94/.77/.46 Low. These support atmospheric depth. They cannot establish that the particular right-hand water opening reads, or explain away the blank return wall.

### 3. Hall and occupied thresholds — Atmosphere artist

Protect the approach through the illuminated lattice, the moment the rafters open overhead and the quiet landing. `hall` (V002 Epic, V001 Low) at 3–7s, 9–10.5s and 16.5–22s contains the most persuasive transition in the city. The mats, staff racks, dummy, drum and writing make the building unmistakable.

At 13.5s the Epic moving frame visibly smears the dummy and wrapped post. Low retains their outlines more clearly. The held frames resolve the equipment. This suggests a motion-dependent loss. It does not establish missing art. At noon the extreme brightness of the Epic court weakens the paving joints through `SJ-04-open-exit`, although they remain visible on close inspection. Low preserves them better.

The noon staff controls show separation when lifted 10 and 100 cm. Epic's distant cast edge softens more convincingly. Low's remains quite hard. Preserve the grounding and check the actual sill and staff together under normal adaptation. The fixed-EV dawn shadow study is too dark to judge ordinary visibility.

The lamp controls at `SJ-05-street` show that practical spill does most of the useful modelling on the post and step. Removing bloom makes comparatively little difference. In the hall, removing spill leaves `SJ-04-away` extremely dark on Epic while Low retains substantial room illumination. Check those differences locally. A uniform darkening would imperil the noon hall and night shop.

**Recheck** both door states, `SJ-04-south`, `away`, `hall`, `open-exit`, `teahouse-interior`, D2 room-in and D6 room-out. Keep the night lattice readable and the floor visibly dry, with the staves, exit and landing distinct through the moving turn.

### 4. Lantern Street and weather — Technical artist

**Visible failure on both presets, more severe on Low.** The narrow plaster end face at the left of `ridge` (V008 Epic, V007 Low) changes diagonally during the stationary holds. Original PNG frames 0, 4, 8, 12, 16, 20 and 210–230 show the pattern changing while the outer edges stay put. The recorded pose and EV are steady. This excludes ordinary camera travel and video compression as sufficient explanations. Surface overlap, shadow sampling and temporally unstable shading remain possibilities. Inspect the original face and its support before attributing the effect to mist.

The fixed noon and rain controls confirm that the ridge and tree relationship persists without haze. The street needs stronger separation between close dark shelter, the bend and the skyline. Preserve the asymmetric broom, jars, grassy drainage strip and the sudden view into the near porch at 3.5–4.5s. Verify the opening and closing holds again at native size.

The seed-52 `SJ-05-ridge` weather sequence is encouraging. Reflective basins develop gradually, survive hidden streaks and remain after the crowns dry before disappearing. Winter snow and the dry patch under the customs canopy are distinct. Preserve this behavior. Concentrate on the abrupt boundaries of saturated reflections and on keeping the wet lip, dry boards and surface fall legible without falling drops. The weather samples advance through different hours, so they cannot independently isolate lighting or prove continuous transitions.

## What must survive

The red landing lamps, hidden courtyard, unmistakable training hall, warm tea-shop depth, throwing shadows of the bridge tree, porcelain glint beside the market arch and final sail through the tile shelves are the original city's best assets. The blue cloth and household work along `lane-D5-garden` also give the quieter district a distinct identity. `lane-D6-shore` is less specific about its exposed coastal role. Retain the separate commercial, civic, residential and headland functions across the existing two crossings.

The first priority is a more legible, more intriguing return through the existing architecture. The second is keeping the local light, wet surfaces and near silhouettes stable enough for that journey to survive changes of weather and preset.

## Evidence limits

All 42 mapped packet files matched the recorded original hashes. I used the native originals, additional registered controls, selected native motion frames and chronological sequences. I did not watch normal-speed playback. The original stills are offscreen inspection views and the walks are diagnostic. Some supplementary lamp, staff and air records carry a dirty checkout flag despite matching original map, game module, atmosphere and city-input identities. Treat them as supporting diagnostics.

The [registered views](../../../tools/shuangjin/engine/views.py#L20), [motion routes](../../../tools/shuangjin/engine/motion_pass.py#L205), [lighting controls](../../../tools/shuangjin/engine/README.md#L108) and [technical requirements](../../../docs/specs/v0.2.22-technical-spec.md#L21) establish the comparison conditions. I did not establish the full arrival sequence, all sixteen lighting combinations, independent repeat launches, continuous dawn and dusk ramps, every ordinary-room return or fully unlit rainy beacon. These remain evidence gaps. Stage C and district acceptance remain separate. No baseline or visual approval is granted.
