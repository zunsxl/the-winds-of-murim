"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says, and quiet trouser seams."""
import setin_dye

# Where each leg lies on the fold tile, as setin_dye.lay_legs() reads it.
LEGS = {'Trouser leg_l': (1.433, 1.0617, 0.0173, 5.774),
        'Trouser leg_r': (1.326, 1.0658, 0.015, 5.965)}


def dress(ctx):
    setin_dye.lay_legs(ctx, LEGS)
    setin_dye.dress(ctx)
