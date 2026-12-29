"""What every clip is made from. Times are seconds in the captured take."""
from dataclasses import replace

from arms import EASY, LOOSE, OPEN, SOFT, Swing
from loops import Gait

CALIBRATION = {"Female1": "Female1_A01_Stand", "Male1": "Male1_A1_Stand", "Male2": "Male2_A1_Stand"}

# In his whole running take this performer carries hips and chest to his right. She faces the way she runs.
SQUARE = (3.13, 1.83)

# Hanging forearms when she walks. When she runs the arms hang low and long as well: each hand passes beside the thigh, the forearm
# folds up only in front of her and falls back behind her. A sprint drives the same arms further back. The right arm wears the armlet,
# so its elbow opens a little wider, and the left hand comes through closer to her ribs. That small difference is hers, also from behind.
WALK_ARMS = Swing((-.5, 16.), (21., 11.), (11.5, -1.3), (-4., 12.5), palm=25., curl=SOFT, shoulder=-2., uneven=(.5, 0., 2., 1.5, 5., 1.))
JOG_ARMS = Swing((-8., 33.), (44., 15.), (24.5, 8.5), (19., -22.), palm=18., curl=EASY, lag=.045, bend=.025, early=.035,
                 twice=16.5, waist=2.75, drive=.04, recover=11., wrist=(4., 10.), drawn=.16, uneven=(1., -1., -2., 2.5, 2., 0.))
SPRINT_ARMS = Swing((-4.5, 35.5), (49.5, 15.), (28., 7.), (14., -20.), palm=14., curl=LOOSE, lag=.045, bend=.025, early=.035,
                    twice=15.5, waist=2.5, drive=.055, recover=11.5, wrist=(4., 11.), drawn=.16, uneven=(1., -1., -2., 2., 1., 0.))
# Uphill she keeps the arms of the gait she comes with. The hands swing a little further forward and the forearms open to the sides on
# their way back, which shows the open hands from behind and keeps them off the hips and the rising knees.
CLIMB_WALK_ARMS = Swing((1., 14.), (26., 9.), (11.7, -1.), (-6., 11.), palm=20., curl=OPEN, shoulder=-2., uneven=(.5, 0., 2., 2.3, 2., 0.))
CLIMB_JOG_ARMS = Swing((-1., 25.), (45., 13.), (21.5, 5.), (2., -7.), palm=14., curl=OPEN, lag=.05, bend=.02, early=.03, twice=18., drive=.1, wrist=(4., 8.), drawn=.16,
                       uneven=(1., -1., -3., 3., 1., 0.))
CLIMB_SPRINT_ARMS = Swing((0., 29.), (52., 13.), (24., 5.), (-1., -7.), palm=12., curl=OPEN, lag=.05, bend=.02, early=.03, twice=19., drive=.1, wrist=(4., 9.), drawn=.16,
                          uneven=(1., -1., -3., 3., 1., 0.))

LOOPS = [
    # The walk stands and lands as people do at this pace: heel first on a nearly straight knee, 22 degrees of give, straight again
    # by 40% of the stride, heel up at 39%. The planted span ends when the ball leaves the floor. The toe tip follows a moment later.
    Gait("Walk", "Male2_B3_Walk", (72.5 / 120, 138 / 120, 134 / 120, 200 / 120, 195.5 / 120), 63, 140. / 1.9 * 2., (.53, .53),
         ((0., -20.), (.05, -14.), (.11, -5.), (.19, 0.), (.68, 0.), (.755, 3.5), (.83, 11.), (.887, 20.5), (.943, 33.), (1., 46.)),
         bend=(45., 55.), fore=5., track=8.6, sway=1.25, harmonics=9,
         arms=WALK_ARMS, head=.35, ride=(83.8, 1.85, .255, .3), straight=.998, planted=(.994, .9993), swing=(.95, .9995),
         even=.85, legs=True, hips=(3, .7, .8), toes_out=6., droop=.4, lift=.7, fade=(.5, .3), heel=(2., .47), lean=(0., 2., 1.5)),
    # The nearest whole stride to 3.3 steps/s at 60 Hz is 36 frames. In play distance drives the exact cadence.
    # Shoulders turn against the advancing hip. Let the knee give as it takes her weight, then open behind her.
    Gait("Jog", "Male2_C3_Run", (6.5 / 30, 13.2 / 30, 18. / 30, 25. / 30, 29.7 / 30), 36, 380. * 36 / 60., (.35, .35),
         ((0., -4.), (.12, 0.), (.32, 1.), (.7, 24.), (1., 62.)), fore=-.5, track=3.5, harmonics=6, square=(.4 * SQUARE[0], .4 * SQUARE[1]),
         hips=(3, 1., .85), transfer=(9., 4., 1.65), ride=(85., 3.45, .375, .72), lean=(-1., 6.5, 6.5), arms=JOG_ARMS,
         tidy=1., head=.5, straight=.985, even=.6, kick=.70, lane=(5., 9.), ahead=.6, toes_out=3.),
    Gait("Sprint", "Female1_C03_Run", (6.6 / 30, 13. / 30, 18.3 / 30, 24.5 / 30, 29.6 / 30), 32, 590. / 3.75 * 2., (.265, .265),
         ((0., -1.), (.1, 0.), (.3, 3.), (.7, 32.), (1., 66.)), fore=-3.5, track=4., harmonics=6,
         hips=(3, 1., .85), transfer=(12., 4.5, 2.1), ride=(85., 3.3, .31, .72), lean=(0., 14.5, 12.5), arms=SPRINT_ARMS,
         chest=.8, knock=4., tidy=1., head=.4, straight=.985, even=1., knee=6., lane=(6., 11.), ahead=.8,
         upper=("Male2_C3_Run", (6.5 / 30, 13.2 / 30, 18. / 30, 25. / 30, 29.7 / 30), .62)),
]

TREAD, RISE = 29.5, 17.
WALK = ("Male2_B3_Walk", (78 / 120, 152 / 120, 140 / 120, 214 / 120, 201 / 120))
RUN = ("Male2_C3_Run", (6.5 / 30, 13.2 / 30, 18. / 30, 25. / 30, 29.7 / 30))
UP = ((0., 6.), (.18, 0.), (.45, 1.), (.75, 18.), (1., 46.))
DOWN = ((0., 24.), (.2, 3.), (.30, 0.), (.45, 3.), (.75, 20.), (1., 46.))
# At a run she stays on the front of the foot.
UP_RUN = ((0., 12.), (.25, 7.), (.5, 10.), (.8, 30.), (1., 52.))
DOWN_RUN = ((0., 28.), (.25, 10.), (.45, 10.), (.75, 28.), (1., 48.))


def stairs(name, source, frames, treads, sign, duty, pitch, toes_out=3., **more):
    return Gait(name, *source, frames, 2. * treads * TREAD, (duty, duty), pitch, toes_out=toes_out,
                square=SQUARE if source is RUN else (0., 0.),
                stairs={"tread": TREAD, "rise": sign * RISE, "treads": treads}, **more)


LOOPS += [
    stairs("StairUpWalk", WALK, 60, 1, 1, .60, UP, fore=3., track=7., harmonics=9, bounce=.4, lean=(4., 10., 5.),
           arms=CLIMB_WALK_ARMS, head=.3, straight=.985, lift=3., toes_out=4., even=.85, hips=(3, .7, .8)),
    stairs("StairDownWalk", WALK, 60, 1, -1, .60, DOWN, fore=-1., track=7., harmonics=9, bounce=.4, lean=(0., 3., -4.),
           arms=replace(WALK_ARMS, out=(11.7, -1.3), uneven=(.5, 0., 2., 2.3, 0., 1.)), head=.3, straight=.985,
           lift=2., toes_out=4., even=.85, hips=(3, .7, .8)),
    stairs("StairUpJog", RUN, 40, 2, 1, .38, UP_RUN, fore=4., track=5.5, harmonics=6, bounce=.4, lean=(0., 11., 8.),
           arms=CLIMB_JOG_ARMS, lane=(6., 11.), ahead=.6, chest=.85, tidy=2., head=.3, straight=.98, lift=3., low=(8., 35., 14., 6.)),
    stairs("StairDownJog", RUN, 40, 2, -1, .36, DOWN_RUN, fore=0., kick=.75, soft=.965, track=5.5, harmonics=6, bounce=.4, lean=(-2., 0., -6.),
           arms=replace(JOG_ARMS, waist=1.5), lane=(6., 11.), ahead=.6, chest=.85, tidy=1., head=.3, straight=.962, lift=2.),
    stairs("StairUpSprint", RUN, 32, 3, 1, .31, UP_RUN, fore=5., track=5., harmonics=6, bounce=.35, lean=(1., 16., 12.),
           arms=CLIMB_SPRINT_ARMS, lane=(6., 11.), ahead=.6, chest=.85, tidy=-1., head=.3, straight=.98, lift=3., low=(8., 35., 20., 7.)),
    # His own foot direction, the left one 17 degrees inward. Straight feet put a toe 5 cm into a step as the game places them.
    stairs("StairDownSprint", RUN, 32, 3, -1, .32, DOWN_RUN, fore=0., kick=.7, soft=.955, track=6., harmonics=6, bounce=.4, lean=(0., 4., -2.),
           arms=replace(SPRINT_ARMS, waist=6.), lane=(9., 12.), ahead=.8, chest=.85, tidy=1., head=.3, straight=.962, toes_out=None, lift=2.),
]
