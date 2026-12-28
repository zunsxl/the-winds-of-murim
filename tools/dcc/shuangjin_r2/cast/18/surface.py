"""The place of the loom keeper's coat skirt on the fold tile."""
import json

import numpy as np

# Least U and V of each panel in Detail units, as the reviewed model has them. cut() draws them by chance, one piece after the other,
# so a new piece anywhere before them moves the pale ridges of the tile: on the back of the skirt they looked like stains.
PLACES = {'Jacket skirt front right': (2.7857, 1.3499), 'Jacket skirt back left': (4.6625, 3.2186),
          'Jacket skirt front left': (5.1822, 2.7372), 'Jacket skirt back right': (.4847, 5.1815)}


def dress(ctx):
    mesh = ctx.object('Garments').data
    names = json.loads(ctx.object('Garments')['pieces'])
    piece, corner = np.empty(len(mesh.vertices), 'i'), np.empty(len(mesh.loops), 'i')
    mesh.attributes['Piece'].data.foreach_get('value', piece)
    mesh.loops.foreach_get('vertex_index', corner)
    layer = mesh.uv_layers['Detail'].uv
    at = np.empty(2 * len(corner), 'f')
    layer.foreach_get('vector', at)
    at = at.reshape(-1, 2)
    for name, place in PLACES.items():
        mine = piece[corner] == names.index(name)
        move = np.array(place) - at[mine].min(axis=0)
        at[mine] += move
        print(f'PLACE {name}: moved by {move.round(3).tolist()} on the bolt', flush=True)
    layer.foreach_set('vector', at.ravel())
    mesh.update()
