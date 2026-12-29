"""Local weight paint for the packed R2 garments at 714b5ce28.

The jacket gives a little at the underarms on the lift. The trousers share
the bend across the thigh and knee, with matching strokes on the lining.
Each row of strain.json is a vertex, donor and its old weight, recipient
and its old weight, then the amount to move. Units are 1/1024 as in rig_skin.
"""


def _paint(obj, names, piece, strokes):
    """Check the entire patch against the source before touching any weight."""
    edits = {}
    for label, rows in strokes.items():
        for index, donor, before, recipient, other, amount in rows:
            if (not 0 <= index < len(piece) or not 0 <= piece[index] < len(names)
                    or names[piece[index]] != label):
                raise ValueError(f'Expected {label} at garment vertex {index}')
            if index in edits or donor == recipient or not isinstance(amount, int) or not 0 < amount < before:
                raise ValueError(f'Invalid weight transfer at {label} vertex {index}')
            groups = {obj.vertex_groups[g.group].name: g for g in obj.data.vertices[index].groups if g.weight > 0}
            if (donor not in groups or recipient not in groups
                    or groups[donor].weight * 1024 != before or groups[recipient].weight * 1024 != other):
                raise ValueError(f'Expected original weights at {label} vertex {index}')
            edits[index] = groups[donor], groups[recipient], amount / 1024

    # Both influences already exist and stay positive. Keep every other
    # group intact without normalising the whole garment again.
    for source, target, share in edits.values():
        source.weight -= share
        target.weight += share
    obj.data.update()
    return len(edits)


def apply(ctx):
    strokes = ctx.settings('strain')
    if not strokes:
        return
    import surface

    obj = ctx.object('Garments')
    names, piece = surface.pieces(obj)
    ctx.notes['strain'] = {'vertices': _paint(obj, names, piece, strokes)}
