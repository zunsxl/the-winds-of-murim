"""What every clip is made from. Times are seconds in the captured take."""
from body import LOOSE_FIST
from loops import Gait

CALIBRATION = {"Female1": "Female1_A01_Stand", "Male1": "Male1_A1_Stand", "Male2": "Male2_A1_Stand"}

# In his whole running take this performer carries hips and chest to his right. She faces the way she runs.
SQUARE = (3.13, 1.83)

LOOPS = [
    Gait("Walk", "Male2_B3_Walk", (78 / 120, 152 / 120, 140 / 120, 214 / 120, 201 / 120), 63, 140. / 1.9 * 2., (.60, .60),
         ((0., -19.), (.14, 0.), (.42, 0.), (.72, 16.), (1., 58.)), fore=4.5, track=6.5, harmonics=9,
         out={"l": 7., "r": 9.}, elbow=13., head=.35, bounce=.4, straight=.99, lean=(0., 2.5, 1.5)),
    Gait("Jog", "Male2_C3_Run", (6.5 / 30, 13.2 / 30, 18. / 30, 25. / 30, 29.7 / 30), 40, 380. / 3. * 2., (.32, .32),
         ((0., -4.), (.12, 0.), (.32, 1.), (.7, 24.), (1., 62.)), fore=2., track=4.5, harmonics=6, square=SQUARE, bounce=.7,
         lean=(2., 7., 6.), out={"l": 15., "r": 21.}, bend={"l": -4., "r": -6.}, front=16., elbow=30., curls=LOOSE_FIST, head=.35, straight=.98),
    Gait("Sprint", "Female1_C03_Run", (6.6 / 30, 13. / 30, 18.3 / 30, 24.5 / 30, 29.6 / 30), 32, 590. / 3.75 * 2., (.265, .265),
         ((0., -1.), (.1, 0.), (.3, 3.), (.7, 32.), (1., 70.)), fore=-3., track=3.5, harmonics=6, bounce=.75,
         lean=(6., 21., 19.), out={"l": 8., "r": 17.}, front=8., elbow=40., curls=LOOSE_FIST, head=.25, straight=.98,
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
           out={"l": 8., "r": 10.}, elbow=16., head=.3, straight=.985, lift=3.),
    stairs("StairDownWalk", WALK, 60, 1, -1, .60, DOWN, fore=-1., track=7., harmonics=9, bounce=.4, lean=(0., 3., -4.),
           out={"l": 9., "r": 11.}, elbow=16., head=.3, straight=.985, lift=2.),
    stairs("StairUpJog", RUN, 40, 2, 1, .38, UP_RUN, fore=4., track=5.5, harmonics=6, bounce=.4, lean=(6., 16., 13.),
           out={"l": 15., "r": 24.}, bend={"l": -4., "r": -6.}, front=16., elbow=30., curls=LOOSE_FIST, head=.3, straight=.98, lift=3.),
    stairs("StairDownJog", RUN, 40, 2, -1, .36, DOWN_RUN, fore=0., kick=.75, soft=.965, track=5.5, harmonics=6, bounce=.4, lean=(1., 5., -2.),
           out={"l": 16., "r": 22.}, front=12., elbow=30., curls=LOOSE_FIST, head=.3, straight=.962, lift=2.),
    stairs("StairUpSprint", RUN, 32, 3, 1, .31, UP_RUN, fore=5., track=5., harmonics=6, bounce=.35, lean=(8., 20., 16.),
           out={"l": 16., "r": 25.}, bend={"l": -2., "r": -4.}, front=16., elbow=35., curls=LOOSE_FIST, head=.3, straight=.98, lift=3., swing=1.15),
    stairs("StairDownSprint", RUN, 32, 3, -1, .32, DOWN_RUN, fore=0., kick=.7, soft=.955, track=5., harmonics=6, bounce=.4, lean=(2., 8., 2.),
           out={"l": 16., "r": 20.}, front=12., elbow=32., curls=LOOSE_FIST, head=.3, straight=.962, lift=2.),
]
