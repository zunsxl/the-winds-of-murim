"""Proves the sky light against the sky itself. Runs in the lab editor.

    python -B lab.py stage skyproof

A grey card lies high above the set, where it sees nothing but sky. The sun lights the air and not the card. The
camera photographs the whole upper sky, and the sum of that light tells how bright the card has to be. A sky light
that is late, dim or bright shows as a ratio away from 1. An even dome comes first, because its answer is exact.

Under the even dome the card is read twice. With Lumen off it must match the sum: that proves the sky light. With Lumen on
it reads about 8% lower, a loss inside Lumen that the game has too. The four real lights are read with Lumen, as pictures
are, and divided by that loss. Lumen off would not do for them: it blurs the sky and overstates a bright horizon.
"""
import json
from math import pi

import unreal as ue

from graph import props
import shoot
from stage import STATES, Set, made

SIDE = 64
FACES = ((89.9, 0.), (0., 0.), (0., 90.), (0., 180.), (0., -90.))      # straight up and four sides, 90 degrees wide
NEAR = .06              # share by which the card may miss the sum
HIGH = 5000.


def lumen(camera, on):
    """Switch Lumen for this camera, with the distance field shadows of a plain sky light off as well."""
    names = ('LumenGlobalIllumination', 'LumenReflections')
    others = [f for f in camera.eye.get_editor_property('show_flag_settings') if f.show_flag_name not in (*names, 'DistanceFieldAO')]
    camera.eye.set_editor_property('show_flag_settings', others + [
        props(ue.EngineShowFlagsSetting(), show_flag_name=n, enabled=on) for n in (*names, 'DistanceFieldAO')])


def read(stage, camera, target, frames):
    yield from camera.run(frames)
    return [(c.r, c.g, c.b) for c in ue.RenderingLibrary.read_render_target_raw(stage.world, target, False)]


def sum_of_sky(stage, camera, target):
    """Light falling on a level card from the upper half of the sky, over pi."""
    total = [0., 0., 0.]
    for pitch, yaw in FACES:
        camera.actor.set_actor_location_and_rotation(ue.Vector(0, 0, HIGH + 400), ue.Rotator(pitch=pitch, yaw=yaw, roll=0.),
                                                     False, True)
        for k, pixel in enumerate((yield from read(stage, camera, target, 24))):
            u, v = (k % SIDE + .5) / SIDE * 2 - 1, 1 - (k // SIDE + .5) / SIDE * 2
            up = 1. if pitch > 45. else v
            if up <= 0. or max(pixel) > 25.:            # below the horizon, or the sun's own disc
                continue
            share = (2 / SIDE) ** 2 / (1 + u * u + v * v) ** 2 * up / pi
            total = [t + share * c for t, c in zip(total, pixel)]
    return total


def run(job):
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).new_level('/Temp/SJ2Stage'):
        raise RuntimeError('The lab has no empty level')
    stage = Set()
    shoot.epic(stage.world)
    yield
    camera = shoot.Camera(stage)
    card = stage.block('Cube', (0, 0, HIGH), (400, 400, 40), made('Card')).get_owner()
    stage.sunlight.set_lighting_channels(False, True, False)
    target = ue.RenderingLibrary.create_render_target2d(stage.world, SIDE, SIDE, ue.TextureRenderTargetFormat.RTF_RGBA32F)
    wrong, loss = [], None
    for name in ('even', *STATES, 'shade'):          # shade again at the end: the order must not matter
        light = 'rain' if name == 'even' else name
        stage.state(light)
        if name == 'even':
            stage.paint((.5, .4, .3), (.5, .4, .3))
        camera.grade(light)
        camera.eye.set_editor_property('capture_source', ue.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
        camera.eye.set_editor_property('texture_target', target)
        camera.eye.set_editor_property('fov_angle', 90.)
        yield from camera.run(4)
        stage.photograph()
        sky = yield from sum_of_sky(stage, camera, target)
        camera.eye.set_editor_property('fov_angle', 20.)
        camera.actor.set_actor_location_and_rotation(ue.Vector(0, 60, HIGH + 400), ue.Rotator(pitch=-80., yaw=-90., roll=0.),
                                                     False, True)
        ratios = {}
        for on in (True, False) if name == 'even' else (True,):
            lumen(camera, on)
            pixels = yield from read(stage, camera, target, 60)
            middle = [pixels[y * SIDE + x] for y in range(24, 40) for x in range(24, 40)]
            ratios[on] = [sum(p[c] for p in middle) / len(middle) / (sky[c] * .5) for c in range(3)]
        lumen(camera, True)
        loss = loss or ratios[True]
        ratio = ratios[False] if name == 'even' else [r / part for r, part in zip(ratios[True], loss)]
        ue.log('SJ2_SKY ' + json.dumps(dict(light=name, sky=[round(v, 4) for v in sky], ratio=[round(r, 3) for r in ratio],
                                            lumen=[round(r, 3) for r in ratios[True]])))
        if max(abs(r - 1) for r in ratio) > NEAR:
            wrong.append(name)
    ue.log(f'SJ2_SKY verdict {"wrong in " + ", ".join(wrong) if wrong else "every light matches its sky"}')
    stage.actors.destroy_actor(card)
    stage.sunlight.set_lighting_channels(True, False, False)
    camera = shoot.Camera(stage)
    for name in STATES:                              # and the wall and floor that shoot.py compares with
        yield from shoot.spots(stage, camera, name)
