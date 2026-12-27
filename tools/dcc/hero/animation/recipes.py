"""What every clip is made from. Times are seconds in the captured take."""
from arms import LOOSE, OPEN, SOFT, Swing
from loops import Gait

CALIBRATION = {"Female1": "Female1_A01_Stand", "Male1": "Male1_A1_Stand", "Male2": "Male2_A1_Stand"}

# In his whole running take this performer carries hips and chest to his right. She faces the way she runs.
SQUARE = (3.13, 1.83)

# Elbows near the ribs, forearms level when she runs and hanging when she walks. The right arm wears the armlet, which needs
# room beside the ribs as the arm comes forward.
WALK_ARMS = Swing((-4., 14.), (26., 8.), (10.5, 0.), (-25., 12.), palm=2., curl=SOFT, shoulder=-2., uneven=(1.5, -2., 3., 4.5, 22., -11.))
JOG_ARMS = Swing((-8., 22.), (100., 2.), (9., -1.5), (4., 13.), curl=SOFT, uneven=(1., -2., -3., 4.7, 0., 0.))
SPRINT_ARMS = Swing((-8., 32.), (107., 0.), (10., -.5), (4., 13.), palm=6., curl=LOOSE, uneven=(1., -2., -3., 5., 0., 0.))
# Uphill the knees rise towards the hands, so the arms work a little further forward. The forearms open to the sides on their
# way back, which shows the open hands from behind and keeps them off the hips.
CLIMB_WALK_ARMS = Swing((0., 13.), (29., 8.), (11., 0.), (-29., 9.), palm=2., curl=OPEN, shoulder=-2., uneven=(1.5, -2., 3., 4.5, 26., -8.))
CLIMB_JOG_ARMS = Swing((2., 22.), (90., 9.), (9.8, -1.5), (-5., 10.), palm=5., curl=OPEN, uneven=(1., -2., -3., 4.9, 0., 0.))
CLIMB_SPRINT_ARMS = Swing((6., 25.), (100., 8.), (10.8, -1.), (-7., 9.), palm=5., curl=OPEN, uneven=(1., -2., -3., 4., 0., 0.))

LOOPS = [
    Gait("Walk", "Male2_B3_Walk", (78 / 120, 152 / 120, 140 / 120, 214 / 120, 201 / 120), 63, 140. / 1.9 * 2., (.60, .60),
         ((0., -19.), (.14, 0.), (.42, 0.), (.72, 16.), (1., 58.)), fore=4.5, track=6.5, harmonics=9,
         arms=WALK_ARMS, head=.35, bounce=.4, straight=.99, lean=(0., 2.5, 1.5)),
    Gait("Jog", "Male2_C3_Run", (6.5 / 30, 13.2 / 30, 18. / 30, 25. / 30, 29.7 / 30), 40, 380. / 3. * 2., (.32, .32),
         ((0., -4.), (.12, 0.), (.32, 1.), (.7, 24.), (1., 62.)), fore=2., track=4.5, harmonics=6, square=SQUARE, bounce=.7,
         lean=(2., 7., 6.), arms=JOG_ARMS, chest=.85, tidy=1., head=.35, straight=.98),
    Gait("Sprint", "Female1_C03_Run", (6.6 / 30, 13. / 30, 18.3 / 30, 24.5 / 30, 29.6 / 30), 32, 590. / 3.75 * 2., (.265, .265),
         ((0., -1.), (.1, 0.), (.3, 3.), (.7, 32.), (1., 70.)), fore=-3., track=3.5, harmonics=6, bounce=.75,
         lean=(6., 21., 19.), arms=SPRINT_ARMS, chest=.7, knock=4., tidy=1., head=.25, straight=.98,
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


def stairs(name, source, frames, treads, sign, duty, pitch, **more):
    return Gait(name, *source, frames, 2. * treads * TREAD, (duty, duty), pitch,
                square=SQUARE if source is RUN else (0., 0.), stairs={"tread": TREAD, "rise": sign * RISE, "treads": treads}, **more)


LOOPS += [
    stairs("StairUpWalk", WALK, 60, 1, 1, .60, UP, fore=3., track=7., harmonics=9, bounce=.4, lean=(4., 10., 5.),
           arms=CLIMB_WALK_ARMS, head=.3, straight=.985, lift=3.),
    stairs("StairDownWalk", WALK, 60, 1, -1, .60, DOWN, fore=-1., track=7., harmonics=9, bounce=.4, lean=(0., 3., -4.),
           arms=WALK_ARMS, head=.3, straight=.985, lift=2.),
    stairs("StairUpJog", RUN, 40, 2, 1, .38, UP_RUN, fore=4., track=5.5, harmonics=6, bounce=.4, lean=(2., 16., 13.),
           arms=CLIMB_JOG_ARMS, chest=.85, tidy=2., head=.3, straight=.98, lift=3., low=(8., 35., 14., 6.)),
    stairs("StairDownJog", RUN, 40, 2, -1, .36, DOWN_RUN, fore=0., kick=.75, soft=.965, track=5.5, harmonics=6, bounce=.4, lean=(1., 5., -2.),
           arms=JOG_ARMS, chest=.85, tidy=1., head=.3, straight=.962, lift=2.),
    stairs("StairUpSprint", RUN, 32, 3, 1, .31, UP_RUN, fore=5., track=5., harmonics=6, bounce=.35, lean=(2., 20., 16.),
           arms=CLIMB_SPRINT_ARMS, chest=.85, tidy=-1., head=.3, straight=.98, lift=3., low=(8., 35., 20., 7.)),
    stairs("StairDownSprint", RUN, 32, 3, -1, .32, DOWN_RUN, fore=0., kick=.7, soft=.955, track=5., harmonics=6, bounce=.4, lean=(2., 8., 2.),
           arms=SPRINT_ARMS, chest=.85, tidy=1., head=.3, straight=.962, lift=2.),
]
