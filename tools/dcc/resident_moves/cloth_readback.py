"""Read joints and weights of the saved residents back from Unreal and compare them with the design (CLOTH.md).

    python -B tools/dcc/resident_moves/cloth_readback.py [--ids 5]

Unreal bends every detail level as it draws it, in the bind pose and in the middle of some clips, and writes down points and joints.
Here the same joints bend the points of the patched files with the weights of the design. Where both agree, the weights in Unreal are
those of the design, up to the sixteen bits that Unreal keeps of a weight.
"""
import argparse
import array
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'Saved/ResidentMoves/readback'
REPORT = ROOT / 'Saved/ResidentMoves/readback.json'
CONTENT = '/Game/Characters/Residents'
MOMENTS = [('Walk', .3), ('PickUp', .5), ('Sit', .5)]
SAME_CM = .002          # a point of the file and one that Unreal draws
WORST_MM, MIDDLE_MM = 1., .15        # with weights in sixteen bits .45 and .09 were measured, in eight bits 3.4


def matrices(rows):
    """4x4 of rows x y z qx qy qz qw."""
    import numpy as np
    from scipy.spatial.transform import Rotation
    out = np.tile(np.eye(4), (len(rows), 1, 1))
    out[:, :3, :3], out[:, :3, 3] = Rotation.from_quat(rows[:, 3:]).as_matrix(), rows[:, :3]
    return out


def compare(i):
    """(row for the report, [fault]) of one person."""
    import numpy as np
    from scipy.spatial import cKDTree
    import cloth_check
    import cloth_rig
    import things_fbx
    told = json.loads((OUT / f'{i:02d}.json').read_text(encoding='utf8'))
    names, stem = told['joints'], told['stem']
    rest, poses = (np.array(told[k]) for k in ('rest', 'poses'))
    by = [matrices(p) @ np.linalg.inv(matrices(rest)) for p in poses]
    folder = cloth_rig.current(i, stem)
    note = json.loads((folder / f'{stem}.json').read_text(encoding='utf8'))
    where = {n: rest[k, :3] for k, n in enumerate(names)}
    wrong = [f'{stem} has other cloth joints than its design'] if {n for n in names if n.startswith('cloth_')} != set(note['joints']) else []
    joint_cm = max(float(np.abs(where[n] - at).max()) for n, at in zip(note['joints'], note['atCm'])) if not wrong else 0.
    if joint_cm > .01 or [told['parents'][names.index(n)] for n in note['joints'] if n in names] != note['parents']:
        wrong.append(f'{stem}: cloth joints {joint_cm:.4f} cm off, or on other parents')
    row = dict(id=i, clothJoints=len(note['joints']), jointCm=round(joint_cm, 6), levels=[])
    for level, name in enumerate(things_fbx.LEVELS):
        meshes, _ = cloth_check.skin_of(folder / name / f'{stem}.fbx')
        points = np.concatenate([v for v, _ in meshes.values()]) * (1., -1., 1.)
        weights, at = np.zeros((len(points), len(names)), 'f4'), 0
        for v, clusters in meshes.values():
            for joint, (index, weight) in clusters.items():
                np.add.at(weights[:, names.index(joint)], index + at, weight)
            at += len(v)
        drawn = [np.fromfile(OUT / f'{i:02d}_{level}_{k}.bin', '<f4').reshape(-1, 3) for k in range(1 + len(poses))]
        far, near = cKDTree(points).query(drawn[0], k=8)        # points that share a spot have weights of their own
        if far[:, 0].max() > SAME_CM:
            wrong.append(f'{stem} level {level}: a point rests {far[:, 0].max():.4f} cm from its place')
        off = np.zeros(near.shape)
        for move, shown in zip(by, drawn[1:]):
            m = np.tensordot(weights, move[:, :3], 1)
            want = np.einsum('nij,nj->ni', m[:, :, :3], points) + m[:, :, 3]
            off = np.maximum(off, 10. * np.linalg.norm(want[near] - shown[:, None], axis=2))
        off = np.where(far <= SAME_CM, off, np.inf).min(1)
        hung = weights[near[:, 0]][:, [names.index(n) for n in note['joints'] if n in names]].sum(1) > 0.
        worst = float(off.max())
        row['levels'].append(dict(points=len(off), onCloth=int(hung.sum()), worstMm=round(worst, 3), middleMm=round(float(np.median(off)), 4)))
        if worst > WORST_MM or np.median(off) > MIDDLE_MM:
            wrong.append(f'{stem} level {level}: bends otherwise than the design, {worst:.2f} mm at worst, {np.median(off):.3f} in the middle')
    return row, wrong


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ids', type=int, nargs='+')
    args = parser.parse_args(arguments)
    import cloth_rig
    import things_unreal
    ids = args.ids or cloth_rig.designed()
    OUT.mkdir(parents=True, exist_ok=True)
    if not things_unreal.run(__file__, dict(ids=ids), OUT / 'log.txt', '-RenderOffscreen', '-EnablePlugins=GeometryScripting,MeshModelingToolset'):
        return 1
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(compare, ids))
    for row, wrong in found:
        print(row['id'], row['clothJoints'], 'cloth joints,', row['jointCm'], 'cm off;', '; '.join(
            '{points} points, {onCloth} on cloth joints, {worstMm} mm at worst, {middleMm} in the middle'.format(**one) for one in row['levels']), *wrong, sep=' ')
    REPORT.write_text(json.dumps([row for row, _ in found], indent=1) + '\n', encoding='utf8')
    return int(any(wrong for _, wrong in found))


# Everything below runs inside Unreal ------------------------------------------------------------------------------------------

def points_of(part, level):
    """What Unreal draws of a component on one level."""
    wanted = ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA, lod_index=level)
    options = ue.GeometryScriptCopyMeshFromComponentOptions(want_normals=False, want_tangents=False, requested_lod=wanted)
    copy = ue.DynamicMesh()
    ue.GeometryScript_SceneUtils.copy_mesh_from_component(part, copy, options, False)
    listed = ue.GeometryScript_MeshQueries.get_all_vertex_positions(copy, False)
    listed = next(v for v in (listed if isinstance(listed, tuple) else (listed,)) if isinstance(v, ue.GeometryScriptVectorList))
    return array.array('f', [c for v in ue.GeometryScript_List.convert_vector_list_to_array(listed) for c in v.to_tuple()])


def read(actors, i, path):
    from things_proof import pose
    home, stem = f'{CONTENT}/{path.parent.name}', path.stem
    actor = actors.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(), ue.Rotator(), transient=True)
    part = actor.skeletal_mesh_component
    part.set_skeletal_mesh_asset(ue.load_asset(f'{home}/{stem}'))
    part.set_editor_property('visibility_based_anim_tick_option', ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    part.set_update_animation_in_editor(True)
    names = [part.get_bone_name(k) for k in range(part.get_num_bones())]
    found = []
    for k, moment in enumerate([None, *MOMENTS]):
        if moment:
            part.set_editor_property('use_ref_pose_on_init_anim', False)
            pose(part, f'{home}/A_{stem.removeprefix("SK_")}_{moment[0]}', moment[1])
        found.append([[*t.translation.to_tuple(), *t.rotation.to_tuple()] for t in
                      (part.get_socket_transform(n, ue.RelativeTransformSpace.RTS_COMPONENT) for n in names)])
        for level in range(3):
            (OUT / f'{i:02d}_{level}_{k}.bin').write_bytes(points_of(part, level).tobytes())
    (OUT / f'{i:02d}.json').write_text(json.dumps(dict(stem=stem, joints=[str(n) for n in names], parents=[str(part.get_parent_bone(n)) for n in names],
                                                      rest=found[0], poses=found[1:])), encoding='utf8')
    actors.destroy_actor(actor)
    ue.log(f'[THINGS] {i:02d} {stem} read')


def inside():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        files = {int(p.stem.split('_')[2]): p for p in (ROOT / 'Content/Characters/Residents').glob('*/SK_SJ2_*.uasset')}
        for i in json.loads(os.environ['THINGS_JOB'])['ids']:
            read(actors, i, files[i])
        ue.log('[THINGS] COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[THINGS] failed\n' + traceback.format_exc())


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        raise SystemExit(main())
