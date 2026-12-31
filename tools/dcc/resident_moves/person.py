"""One resident as numbers: joints, stance, skin and pieces, read from the dump. Needs NumPy and no Blender.

Metres, +Z up, the person faces -Y and their left is +X, as in the packed rigs.
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/dcc/shuangjin_r2'))
from pose_rig import Rig  # noqa: E402

PEOPLE = ROOT / 'Saved/ResidentMoves/people'
CLOTH = ROOT / 'Staging/Characters/Residents/Cloth'
IDS = tuple(range(1, 25))
SOFT = ('Hair', 'Lashes', 'Eyes', 'Mouth')      # parts that never decide whether something clips


class Part:
    """One mesh object: points, triangles, four weights a point, the piece each point belongs to."""

    def __init__(self, name, data):
        read = lambda tag: data[f'{name}_{tag}']
        self.name, self.v, self.tri, self.slot = name, read('v').astype('d'), read('tri'), read('slot')
        self.ids, self.w, self.held = read('ids').astype('i'), read('w').astype('d'), read('held')
        self.rgb, self.mats = read('rgb'), [str(m) for m in read('mats')]
        called = [str(k) for k in read('pieces')]
        owner = read('piece')
        self.pieces = called or [name]
        self.piece = np.clip(owner, 0, None) if called else np.zeros(len(self.v), 'i')

    def posed(self, world):
        """The points in armature space. world: (joints, 4, 4) motions from the bind pose."""
        m = np.einsum('nkij,nk->nij', world[self.ids][:, :, :3, :], self.w)
        return np.einsum('nij,nj->ni', m[:, :, :3], self.v) + m[:, :, 3]

    def islands(self):
        """A number per point for each group of triangles that hangs together. The mesh is split at UV seams, so weld first."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        _, weld = np.unique(np.round(self.v, 5), axis=0, return_inverse=True)
        weld = weld.reshape(-1)
        t = weld[self.tri]
        rows, cols = np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]]
        n = weld.max() + 1
        return connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n)), directed=False)[1][weld]


class Person:
    """cloth: with the joints of cloth_design.py for what hangs below the waist, if they are there. Then `delivered` holds the weights before."""

    def __init__(self, i, cloth=True):
        with np.load(PEOPLE / f'{i:02d}.npz') as data:
            self.i, self.key, self.stem = i, str(data['key']), str(data['stem'])
            names, up = [str(n) for n in data['joints']], data['parents']
            self.rig = Rig(names, [names[k] if k >= 0 else '' for k in up], data['rest'],
                           {k: tuple(v) for k, v in json.loads(str(data['follow'])).items()})
            self.turns, self.moves = data['turns'].astype('d'), data['moves'].astype('d')
            self.parts = {str(n): Part(str(n), data) for n in data['parts']}
        self.bones = len(self.rig.names)                    # the delivered ones
        self.delivered = {}
        if cloth and (CLOTH / f'{i:02d}.npz').is_file():
            self._dress(CLOTH / f'{i:02d}.npz')
        self.start()

    def _dress(self, file):
        with np.load(file) as data:
            new = [str(n) for n in data['joints']]
            rest = np.tile(np.eye(4), (len(new), 1, 1))
            rest[:, :3, 3] = data['at']
            rig = self.rig
            up = [rig.names[k] if k >= 0 else '' for k in rig.parent]
            self.rig = Rig(rig.names + new, up + [str(n) for n in data['parents']], np.concatenate((rig.rest, rest)), rig.follow)
            self.turns = np.concatenate((self.turns, np.tile(np.eye(3), (len(new), 1, 1))))
            self.moves = np.concatenate((self.moves, np.zeros((len(new), 3))))
            self.cell = data['cell']
            for name, q in self.parts.items():
                old = q.ids, q.w
                q.ids, q.w = (np.concatenate((k, np.zeros_like(k)), axis=1) for k in old)      # eight influences
                if f'{name}_v' in data:
                    q.v[data[f'{name}_which']] = data[f'{name}_v']                          # hidden.py
                    continue
                if f'{name}_which' in data:
                    which = data[f'{name}_which']
                    self.delivered[name] = which, old[0][which].copy(), old[1][which].copy()
                    q.ids[which], q.w[which] = data[f'{name}_ids'], data[f'{name}_w']

    def start(self):
        """Back to the delivered stance."""
        self.rig.turns, self.rig.moves, self.rig.cache = self.turns.copy(), self.moves.copy(), None
        return self.rig

    def posed(self, world=None, parts=None):
        world = self.rig.world() if world is None else world
        return {n: self.parts[n].posed(world) for n in (parts or self.parts)}
