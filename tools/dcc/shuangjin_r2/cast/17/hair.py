"""Keep the outer locks of the grower's tied hair with the tail as she leans into the basket."""

import hair_refit


def tie(data):
    """The 'over collar' sheet roots behind the nape. Give it the tail's weights at every detail level.

    The free-lock rule follows the neck by height. At the knot that pulled these strands
    away from the hair underneath whenever she bent forward.
    """
    x, y, z = data['root'].T
    tail = (data['tag'] == 1) & (x < 0.) & (y > 210.) & (z < -35.)
    if not tail.any():
        return None
    tags = data['tag'].copy()
    tags[tail] = 3
    return {**data, 'tag': tags}


def apply(ctx):
    hair_refit.lay_again(ctx, tie)
