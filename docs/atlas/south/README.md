# The Vermillion Deep

[Realm sketches](index.html) · [The inner journey](journey.html) · [World scroll and six field sheets](../../../output/pdf/Yunchuan-The-Vermillion-Deep.pdf) · [Cross from Lantern Ward](passage.md) · [Yunchuan](../index.html)

**The Deep is a civilization of non-humanoid sea demons, entirely underwater and far south of Yunchuan.** The selected visual direction is **A · The Hollow Sun**. The owner has left the inhabitants open. No species, home waters, local populations or roles have been chosen for any part of the Deep.

## What the paintings establish

Above Rime Peak the immortals keep a flowering peach tree in open sky. In the Deep, a pale shell opens around a dark pearl. A ring of amber light catches the edges of arches at several depths. Drift sideways and the ring breaks into crescents. This is the image to carry from the world map into the close view.

![A preliminary map of submerged shelves, arches and a shell around a dark central pearl.](sea-realms.png)

The [design decision](../../decisions.md#the-vermillion-deep) covers the setting, non-humanoid form and visual direction. The five realms, their names and capitals, Mingdu and the crossing below are **geography proposals**. The layout can change independently of who lives there.

The [paintings and prompts](art.md) preserve visual exploration. Figures show scale and depth. Their appearance, positions and actions do not establish which creatures exist in this world, which are sea demons, where they settle or how their societies work. This applies to the selected painting as well as the alternatives.

## Five landscape studies

Open a realm and expand a place to locate it. Each proposal gives a first view, a trace and a change on the return. Use these cues to distinguish the places with all figures hidden.

| Proposed realm | Proposed capital | What to look for |
|---|---|---|
| [The High Straits](index.html#straits) | Shuangya | Pale arches frame three strips of blue between basalt peaks. From below, the arches overlap. |
| [The Red Gardens](index.html#gardens) | Luozhu | Scarlet fans hide the lower turns of pale spirals. The gap between them stays visible when the colour fades. |
| [The Nine Forges](index.html#forges) | Baiyan | A cold crosscurrent shears white plumes above nine dark rings. Follow the clear wedges beneath them. |
| [The Sea of Echoes](index.html#echoes) | Jingge | A tremor passes between pale vaults. Even in silence the pattern persists in the silt. |
| [The Wandering Courts](index.html#courts) | Liuguang | Strands between suspended domes tighten in sequence as the current takes up the slack. |

The [realm chart](index.html) covers 20 sites across these five sketches plus [Mingdu](index.html#mingdu). The [eight connections](index.html#trade) describe approaches in both directions. They establish no migration patterns, trading partners or borders between populations.

### Mingdu and the Hollow Sun

![Exploratory city painting with luminous arches and figures at several depths. No inhabitants are assigned to Mingdu.](mingdu-city.png)

Look through the lower openings from outside the city. Each tier frames a sliver of the pearl. As the shell closes, its reflection crosses the inner rim. In the [close study](journey.html#colony), try letting the shadow arrive one heartbeat before its source moves.

Leave the centre of the Open Circle clear enough to see the next layer of water. Test the same view in reverse and with the amber light dimmed. Defer the dimensions of entrances, tools, furnishings and activity spaces until the inhabitants are chosen. The [art guide](../../art-direction.md#sea-demons-of-the-vermillion-deep) covers silhouette and movement.

## The inner journey

The [scroll](../../../output/pdf/Yunchuan-The-Vermillion-Deep.pdf#page=1) pairs the human continent with a possible layout for the Deep. The second sheet changes viewpoint to a vertical section. West is on the left and depth increases down the page. Even the uppermost stop lies deep underwater. Distances are illustrative.

[The long crossing](passage.md) starts at [Lantern Ward](../index.html#LW/D6). The ship stays at the surface. As the last daylight fades, a pale vein in the taller basalt fang marks the way to the [Gate of Soundings](journey.html#gate). Keep it to the left on the way down and to the right on the way home.

![A section through the trench with exploratory figures. The descent follows ledges and vents towards a ring of amber light.](vermillion-deep.png)

- On the western route, pass through [Red Fan Forest](journey.html#fans) and follow the pale fossil ribs of [Whale Choir](journey.html#bones).
- On the eastern route, slip under the bend in the plumes at [White Chimneys](journey.html#vents). A blue glint marks [Lantern Drift](journey.html#drift).
- The underside of [Hanging Reef](journey.html#reef) connects the two approaches. Both lead to [the Hollow Sun](journey.html#mingdu). The [eight local passages](journey.html#routes) include return cues.

## Design handoff

Use the [visual comparison](directions.html) for light and composition. Use the [micro-life guide](../micro-life/README.md) to test whether a place reads through motion and the traces that persist when activity stops. For now, those traces come from the terrain, water and materials. Leave the inhabitants, their anatomy beyond the non-humanoid constraint, and their distribution for separate design decisions.

The human continent keeps its 21 destinations, 229 local areas, 38 connections and single high-realm crossing. This is a design study. Playable movement, clearances, encounter design and visual acceptance still require their own implementation and review.

## Rebuild and check

The [design status and proposed locations](civilization.json), [realm records](realms/), [pins](locations.json) and [passages](trade.json) feed the world map. Each realm’s `anchor` links to a stop on the inner journey. The [journey records](region.json) and [direction studies](directions.json) supply the other two sheets.

Run these commands from the repository root with Node, Sharp, the original PNGs from Git LFS, Playwright and Chrome. The [print generator](../../../tools/city/print_yunchuan_south.py) lists its Python and font requirements.

```text
node tools/city/build_yunchuan_south.cjs
node tools/city/check_yunchuan_atlas.cjs
node tools/city/test_yunchuan_south.cjs
python -B tools/city/print_yunchuan_south.py
```
