"""21 carries her basket on the left hip, with the arm round it.

SHAPES['around'] opens the hand, so that the palm lies on the outer wall before the fingers close round the lower part. rig.py lets the
clothes give way under the basket.
"""
import pose_hand

pose_hand.SHAPES['around'] = {'index': (-20, -4, -2, 2), 'middle': (-20, -4, -2, 0), 'ring': (-20, -4, -2, -2), 'pinky': (-20, -4, -2, -5),
                              'thumb': (-18, -8, 0, -15)}
