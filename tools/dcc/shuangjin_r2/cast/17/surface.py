"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says, and quiet trouser seams."""
import setin_dye

# Where each leg lies on the fold tile, as setin_dye.lay_legs() reads it.
LEGS = {'Trouser leg_l': (1.425, 1.0601, 0.0162, 6.088),
        'Trouser leg_r': (1.35, 1.0838, 0.0135, 5.83)}


def dress(ctx):
    setin_dye.lay_legs(ctx, LEGS)
    setin_dye.dress(ctx)
