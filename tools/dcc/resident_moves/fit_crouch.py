"""Search the stoop of each person that reaches the ground and shows the least of an inner layer through an outer one.

    <venv python> -B fit_crouch.py [--ids 13 16]

Prints a `squat` for cast/pNN.py: how far the hips sink (share of the leg) and go back (metres), the tilt of the hips and
of the spine in degrees, how far the knees turn out and how far the feet stand from the middle. Scored on the way down too.
"""
import argparse

import numpy as np

import check
import moves as m
from body import Body, Reach
from person import IDS, Person

LOW, HIGH = np.array((.12, .02, 10., 25., 0., .085)), np.array((.64, .32, 66., 72., .7, .19))
AHEAD = .53                             # of the bundle on the ground, which is .30 deep
HARD = 'arm', 'hand', 'fore'            # what the arms do is another matter


class Trial:
    def __init__(self, i):
        self.b, self.person = Body(i), Person(i)
        self.reference = check.ready(self.person)
        self.scene = check.Scene(self.reference, check.Clip('crouch', self.b.stance[None], aside=True), off=True)
        self.reach = {t: Reach(at=(.215, AHEAD, .10), fingers=(-.25, .75, -.62), palm=(-1., .05, .12), elbow=(1., -.2, .1), space='floor', grip='rest') for t in 'lr'}

    def shows(self):
        scene = self.scene                  # one for all trials: each holds the whole figure on the graphics card
        scene.pose(self.b.world(), 0)
        bad = 0.
        for p in scene.patches(least=100.):
            if not any(k in ' '.join(p['pieces']) for k in HARD):
                bad += max(0., p['size'] - 1.1 * self.reference.allowed.get(p['pieces'], 0.))
        return bad / 100.

    def pose(self, squat, c):
        return m.stooped(self.b, c, self.reach if c == 1. else {}, squat=squat)

    def score(self, squat):
        self.b.solve(self.pose(squat, 1.))
        short = max(self.b.short.values())
        knees = max(-(self.b.rig.posed('calf_' + t)[1] - self.b.centre[1]) for t in 'lr') + .085       # the front of the trousers
        close = max(0., knees - (AHEAD - .15))
        if short > .02:
            return 1000. + 1000. * short, short, None
        low = self.shows()
        self.b.solve(self.pose(squat, .45))
        half = self.shows()
        return 1. * low + .8 * half + 300. * short + 1500. * close + .3 * max(0., squat[2] + squat[3] - 100.), short, (round(low), round(half))


def fit(i):
    trial, rng = Trial(i), np.random.default_rng(i)
    pop = [(trial.score(x), tuple(x)) for x in LOW + (HIGH - LOW) * rng.random((130, 6))]
    for _ in range(9):
        pop = sorted(pop, key=lambda s: s[0][0])[:14]
        some = np.array([x for _, x in pop])
        near = some.mean(axis=0) + (some.std(axis=0) + .02 * (HIGH - LOW)) * rng.normal(size=(20, 6))
        pop += [(trial.score(x), tuple(x)) for x in np.clip(near, LOW, HIGH)]
    return min(pop, key=lambda s: s[0][0])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    for i in ap.parse_args().ids:
        (_, short, seen), squat = fit(i)
        print(f"{i:02d} squat=({', '.join(str(round(float(v), 2)) for v in squat)}),  shows {seen} cm2 low and halfway, {1000 * short:.0f} mm short", flush=True)


if __name__ == '__main__':
    main()
