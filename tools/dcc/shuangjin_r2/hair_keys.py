"""Every setting of cast/<NN>/hair.json, and a check for keys that do not exist.

    python -B hair_keys.py            print this reference
    python -B hair_keys.py --ids NN   check people

Lengths are millimetres from the tip of the nose: X to the person's left, Y back,
Z up. Read them off hair_chart.py. Ranges are [low, high]. Colours are sRGB hex.
An outline is {"side", "poly", "depth"}: a polygon on a chart, with an optional
range along the view axis (left and right see both halves of the head unless depth
limits X). It can also be {"ball": [x, y, z, radius]}.

Order of work for a new person
1. hair_chart.py --ids NN, then outline the clay hair as masses and the locks to remove as lumps.
2. hair_chart.py --ids NN --regions. Green is where hair starts, red where it is gathered.
3. Copy the layers of a finished person with similar hair: tied up, bearded, or short under a hat.
4. hair_groom.py --ids NN, build with views, look, then tune goal, strokes, ragged and hairline.
"""
PERSON = {
    'dye': 'Hair colour.',
    'grey': 'Share of grey strands, 0 to 1.',
    'scalp': 'Brightness of the painted scalp against the dye. .32',
    'deepest': 'Cuts hidden root ends at this depth in the solver mesh. Confirm the final distance on the export.',
    'fit_roots': 'Reseat small root offsets on the shaped skin before binding the cards. False by default.',
    'tone': 'Change of brightness from lock to lock, .1. Black hair looks flat below .2.',
    'masses': 'Hair that lies on a sculpted form. Earlier masses claim a vertex first.',
    'lumps': 'Clay locks to flatten into the skin. They grow no cards.',
    'sheets': 'Free locks between guides.',
    'brows': 'Short hairs along a line.',
    'bare': 'Outlines after the clay moved. Painted as skin, not scalp.',
    'bare_before': 'The same on the clay before it moved.',
    'mend': 'Outlines where old painted hair is wiped off skin.',
    'guard': 'Outlines on skin beside the hair whose paint must stay. Brows, nostrils and lips always do.',
}
LUMP = {
    'name': 'Any word.',
    'take': 'Outlines of the clay.',
    'drop': 'Outlines to leave out.',
    'also': 'Outlines to add whatever their colour.',
    'gate': 'Paint limits inside take: light and dark (mean of 0 to 255), chroma.',
    'small': 'Patches of fewer vertices are ignored. 40',
    'holes': 'Holes of fewer vertices are filled. 220',
    'keep': 'Share of the clay form that stays above the skin. 0 removes it. Leave out for a scalp under hair.',
    'fair': 'Rounds of smoothing on the clay. 6',
    'fade': 'Width of the painted hairline. 9',
    'blend': 'Lets the painted hair fade out this many mm beyond its edge, on the skin. Dark up to the edge, so no pale fringe there. Off',
    'cover': 'Strength of the scalp paint. 1',
    'dye': 'Colour, when it differs from the person.',
    'scalp': 'Scalp brightness, when it differs.',
}
MASS = {
    **LUMP,
    'goal': 'Outlines on the rim where hair is gathered, at a tie or hat. [] with meets or point.',
    'meets': 'Names of masses it is gathered under.',
    'point': 'Outlines inside the form where hair ends, such as a beard tip or the eye of a bun.',
    'root': 'Outlines where hair starts. All of the rim that is not goal.',
    'strokes': 'Combing drawn by hand: {"line": [[x, y, z], ...], "reach": 16, "pull": 3}.',
    'swirl': 'Degrees the comb turns from root to goal. 90 winds a band round a tie.',
    'calm': 'Rounds of smoothing on the combing direction. 8',
    'sink': 'How far the clay shrinks under the cards. 2.4',
    'taper': 'Distance from the hairline over which it sinks. 9',
    'ledge': 'Slope down a clay step this far in from the hairline.',
    'press': 'Outlines of clay knobs to flatten.',
    'plant': 'Beards: share of the way at which cards reach the sculpted fullness. It also fixes them to the bone at their root. Other hair bends with the form.',
    'facing': 'Direction. Skin that faces away grows no hair.',
    'grow': '"all" lets cards start anywhere and not only at the hairline.',
    'free': 'true keeps ends loose where there is no tie.',
    'tip': 'Point past the clay that loose ends run towards.',
    'loose': 'Scatter of the tip. 3',
    'past': 'Range of how far ends run to the tip, 1 is all the way. [.45, 1.05]',
    'airy': 'Thins hair out over this many mm inside the edge of the form: fewer, narrower and shorter cards. Off',
    'spread': 'Share of its own place a strand keeps at the tip. .3',
    'clump': 'Typical width of a lock at the root line. Widths vary. 0 lays all hair evenly. 15',
    'parting': 'How deep the grooves between locks are. 1.6',
    'grey': 'Share of grey strands, when it differs.',
    'tone': 'Change of brightness from lock to lock, when it differs.',
    'layers': 'Card layers, laid in order from the scalp out.',
    'hairline': 'Fine short hairs across the root line.',
}
LAYER = {
    'kind': 'Lanes of the atlas: base, lock, fly, beard, lip, wire, baby, brow. A list picks at random.',
    'layer': 'Detail level group: base, lock, fly, hairline, brow. Follows kind.',
    'count': 'Number of cards.',
    'width': 'Range of card widths.',
    'length': 'Range of card lengths. [90, 170]',
    'lift': 'Range of heights above the form.',
    'bow': 'Range of extra height in the middle.',
    'curl': 'Range of extra height at a loose tip.',
    'roll': 'Spread of the turn about the length, degrees. 3',
    'crown': 'Bulge across the width. .05',
    'wave': 'Size of the slow wave. .05',
    'root': 'Height of the root. It always ends up under the skin. -1.6',
    'behind': 'How far the root starts before the hairline. 5',
    'dig': 'How steeply that start dives. .4',
    'ragged': 'Random start behind the hairline, for a line that thins out.',
    'rise': 'Distance from the root to full height. 5 at the hairline, 16 elsewhere.',
    'under': 'How far tied hair runs on under the tie. 11',
    'tuck': 'Height it sinks to there. -2.2',
    'cross': 'How far cards drift across the comb. base 1, lock 2.6, fly 7, wire 8, beard 1.6, lip .6',
    'glint': 'How far the highlight shifts from lock to lock, degrees. 7',
    'sparse': 'How strongly airy keeps cards off the edge. 1.2',
    'mix': 'Randomness of placement against even cover. .9',
    'vary': 'Spread of brightness between the cards of a lock. .08',
    'dye': 'Colour of this layer.',
    'grey': 'Share of grey strands in this layer.',
}
HAIRLINE = {
    'count': 'Number of hairs.',
    'length': 'Range of lengths.',
    'width': 'Range of card widths. [4, 7]',
    'where': 'Outlines that limit it to part of the line.',
    'fall': 'Vector added to the combing direction, for hairs that hang or fan out.',
    'shift': 'Range along the hair. Negative starts out on the skin. [-5, 3]',
    'up': 'Range of tip heights. [.2, 1.6]',
    'stray': 'Disorder of direction. .16',
    'bend': 'Vector that turns the hair along its length.',
    'kind': 'Atlas lane. baby',
    'flesh': 'How red the skin must be, so none root in cloth. .33',
    'dye': 'Colour.',
}
SHEET = {
    'name': 'Any word.',
    'guides': 'Two or more lines of [x, y, z] from root to tip, side by side.',
    'layers': 'Card layers across the guides.',
    'clumps': 'Number of locks the ends gather into. 3',
    'close': 'How tightly they gather. .6',
    'inside': 'A point behind the sheet, so it faces out. [0, 95, 60]',
    'land': 'Share of the length over which the root comes down to the scalp. .16',
    'hug': 'Least height over skin. .8',
    'tone': 'Change of brightness from lock to lock, when it differs.',
    'edge': 'Starts each card this far inside the rim of the scarf or hat over the flattened clay.',
    'over': 'Lifts the lock over skin or cloth that stands above it, by up to this much.',
    'dye': 'Colour.',
    'grey': 'Share of grey strands.',
}
STRAND = {
    **{k: LAYER[k] for k in ('kind', 'layer', 'count', 'width', 'lift', 'vary', 'glint')},
    'root': 'Height of the root. -1.5',
    'rise': 'Share of the length to full height. .12',
    'roll': 'Spread of the turn, degrees. 10',
    'crown': 'Bulge across the width. .1',
    'start': 'Range where cards begin along the guides. [0, .02]',
    'end': 'Range where they end. Past 1 runs on. [.8, 1.05]',
    'scatter': 'Wander off the guides. 1.5',
}
BROW = {
    'line': 'Points [x, z, height of the brow] from the nose outward, exactly on the painted brow. It stays, and the hairs only add depth.',
    'lean': 'Angle of the hairs at the inner and outer end, degrees. 90 is up.',
    'comb': 'How much the edges comb to the middle, degrees. 35',
    'even': '1 spreads hairs evenly, less moves them to the outer end. .9',
    'stray': 'Disorder, degrees. 7',
    **{k: HAIRLINE[k] for k in ('count', 'length', 'width', 'up', 'bend', 'kind', 'dye')},
    'grey': 'Share of grey strands.',
    'wipe': 'Without effect. The painted brow stays.',
    'under': 'Without effect.',
}
OUTLINE = {
    'side': 'Chart: left, right, front, back, top or under.',
    'poly': 'Polygon in the two axes of that chart.',
    'depth': 'Range along the third axis.',
    'ball': '[x, y, z, radius], in place of side and poly.',
    'all': 'mend only: true wipes marks from anything, not just skin.',
}
STROKE = {'line': 'Points from root to tip.', 'reach': 'Width of its effect. 16', 'pull': 'Strength. 3'}
GATE = {'light': 'Lighter paint is not hair.', 'dark': 'Darker paint is not hair.', 'chroma': 'Stronger colour is not hair.'}
OUTLINES = ('take', 'drop', 'also', 'goal', 'point', 'root', 'press', 'where', 'bare', 'bare_before', 'mend', 'guard')
TABLES = {'person': PERSON, 'mass': MASS, 'lump': LUMP, 'layer': LAYER, 'hairline': HAIRLINE, 'sheet': SHEET,
          'sheet layer': STRAND, 'brow': BROW, 'outline': OUTLINE, 'stroke': STROKE, 'gate': GATE}


def check(spec):
    """Raise for keys that do nothing. They are nearly always spelling mistakes."""
    wrong = []

    def look(kind, item, where):
        wrong.extend(f'{where}: {key}' for key in item if key not in TABLES[kind])
        for key in OUTLINES:
            for k, outline in enumerate(item.get(key) or () if isinstance(item.get(key), list) else ()):
                look('outline', outline, f'{where}.{key}[{k}]')

    look('person', spec, 'hair.json')
    for group, kind, layer in (('masses', 'mass', 'layer'), ('lumps', 'lump', 'layer'),
                               ('sheets', 'sheet', 'sheet layer'), ('brows', 'brow', 'layer')):
        for k, item in enumerate(spec.get(group, ())):
            where = f"{group}.{item.get('name', k)}"
            look(kind, item, where)
            look('gate', item.get('gate', {}), where+'.gate')
            for name, inner in (('layers', layer), ('hairline', 'hairline'), ('strokes', 'stroke')):
                for j, part in enumerate(item.get(name, ())):
                    look(inner, part, f'{where}.{name}[{j}]')
    if wrong:
        raise ValueError('Unknown hair settings: '+', '.join(wrong))


if __name__ == '__main__':
    import argparse
    import core
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=())
    ids = ap.parse_args().ids
    for i in ids:
        check(core.settings(i, 'hair'))
        print(f'{i:02d} settings are known')
    if not ids:
        print(__doc__)
        for title, table in TABLES.items():
            print(f'\n{title}')
            for key, text in table.items():
                print(f'  {key:12} {text}')
