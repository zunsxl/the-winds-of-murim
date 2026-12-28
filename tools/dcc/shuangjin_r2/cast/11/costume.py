"""Shape the back of the constable's quilted coat for the walk."""
import numpy as np

import garment as g


def ease_vent(w, names, lining, back, lift, rise, inset):
    """Carry the back panels, their neighbours and the vent lining together.

    The calf turns the bottom rows of the coat sharply under the knee. Leave extra cloth
    between knee and hem so these rows can bend without doubling back. Turn the lining
    inward and up to keep its corners inside the vent. Distances are in metres.
    """
    for panel in w.named([*names, lining]):
        y, z = panel.near[:, 1:].T
        rear = g.step(.025, .133, y) * g.step(.76, .505, z)
        knee = g.step(.415, .505, z)
        turn = inset if panel.name == lining else 0.
        move = np.c_[np.zeros(len(y)), (back - turn) * rear, (lift + rise * knee + turn) * rear]
        panel.v += move
        panel.near += move


OWN = {'ease_vent': ease_vent}
