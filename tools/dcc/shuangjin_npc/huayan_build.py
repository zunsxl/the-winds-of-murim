"""Refine Hua Yan's face on a local copy of the approved original.

Only append her rig and skinned BodyClean mesh. Preserve outfit, jewelry and
hairstyle. Every source vertex keeps its index. New ones, on the knees and the
loose hair cards, follow them. Skin weights change only in huayan_weights.REGIONS.
"""
from pathlib import Path
from types import SimpleNamespace
import sys
import argparse
from math import sin, pi

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio
import build
import geometry
import huayan_relief
import huayan_seam
import huayan_jaw
import huayan_temple
import huayan_flyaway
import huayan_form
import huayan_joints
import huayan_weights

HERO = studio.ART.parent / 'CHAR_PeachVale_HuaYan'
HERE = studio.REVIEW / 'huayan'
STAGE = studio.STAGE / 'HuaYan'
PERSON = SimpleNamespace(i=25, stem='SK_HuaYan_Shuangjin', role='Hua Yan', key='HuaYan',
                         district='Peach Vale', height=1.6801, palette={})


def shader(family, reference=False):
    label = 'M_SJ_HuaYan_' + family
    if label in bpy.data.materials:
        return bpy.data.materials[label]
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    graph = mat.node_tree
    bsdf = graph.nodes.get('Principled BSDF')
    bsdf.location = (335,155)
    graph.nodes.get('Material Output').location = (703,155)
    link = graph.links.new

    def node(name,x,y):
        n = graph.nodes.new('ShaderNode'+name)
        n.location = (x,y)
        return n

    def image(tag,y):
        folder = HERO / 'clean' if reference else STAGE / 'Textures'
        path = folder / f'T_HuaYan_{family}_{tag}.png'
        im = node('TexImage',-660,y)
        im.label = tag
        im.image = bpy.data.images.load(str(path),check_existing=True)
        if tag != 'D':
            im.image.colorspace_settings.name = 'Non-Color'
        if tag == 'MSK':
            im.image.alpha_mode = 'CHANNEL_PACKED'
        return im
    tex = image('D',500)
    colour = tex.outputs['Color']
    link(colour,bsdf.inputs['Base Color'])
    split = node('SeparateColor',-165,71)
    link(image('ORM',114).outputs[0],split.inputs[0])
    link(split.outputs[1],bsdf.inputs['Roughness'])
    link(split.outputs[2],bsdf.inputs['Metallic'])
    normal = node('NormalMap',-117,-218)
    link(image('N',-231).outputs[0],normal.inputs['Color'])
    normal.inputs[0].default_value = .65 if family=='Body' else 1.
    link(normal.outputs[0],bsdf.inputs['Normal'])
    if family == 'HairCard':
        link(tex.outputs['Alpha'],bsdf.inputs['Alpha'])
        mat.use_transparency_overlap = True
    if family == 'Body':
        mask = image('MSK',-604)
        cut = node('SeparateColor',-297,-596)
        link(mask.outputs[0],cut.inputs[0])
        cut.label = 'Skin / iris / hair'
        scale = node('Math',-47,-640)
        scale.operation = 'MULTIPLY'
        scale.inputs[1].default_value = .172
        link(cut.outputs[0],scale.inputs[0])
        link(scale.outputs[0],bsdf.inputs['Subsurface Weight'])
        bsdf.inputs['Subsurface Scale'].default_value = .00134
        bsdf.inputs['Subsurface Radius'].default_value = (1.,.394,.252)
        shine = node('Math',-43,-445)
        shine.operation = 'MULTIPLY_ADD'
        shine.inputs[1].default_value = .26
        shine.inputs[2].default_value = .24
        link(cut.outputs[1],shine.inputs[0])
        link(shine.outputs[0],bsdf.inputs['Specular IOR Level'])
    return mat


def trim_spike(points,tri,mat):
    # Two pin-shaped spurs project beyond the strings of beads on the
    # source hair mass. Tuck them under the coiffure, keeping the gold
    # fittings, crown and all accessory vertices in their original position.
    def fade(t):
        t = np.clip(t,0.,1.)
        return t*t*(3.-2.*t)
    x,y,z = points.T
    weight = fade((y+.021)/.022)*fade((.034-abs(z-1.526))/.015)
    offset = .936*np.maximum(-x-.092,0.)*weight
    other = fade((y+.022)/.024)*fade((.023-abs(z-1.531))/.014)
    offset -= .929*np.maximum(x-.091,0.)*other
    # Ease the bulge behind the pearl chains into the adjoining rolls.
    # Compress only the opaque outer hair, retaining strand depth.
    span = fade((y+.090)/.020) * fade((.074-y)/.032) * fade((.049-abs(z-1.518))/.021)
    edge = np.interp(y,[-.08,-.062,-.046,-.036,-.022,.004,.028,.047,.071],
                     [.080,.083,.083,.084,.089,.092,.089,.081,.066])
    edge += .0015*(x<0)
    span[tri[mat!=2]] = 0.
    offset -= np.sign(x)*.94*np.maximum(0.,abs(x+offset)-edge)*span
    active = (abs(offset[tri])>.00000001).any(1)
    if not np.all(mat[active]==2):
        raise ValueError('Hair correction near original jewelry')
    points[:,0] += offset


def repair(arm, body, points, tri, uv, mat):
    """Smooth the skinning and mend the ears, parting, hair cards and knees."""
    mesh = body.data
    if len(mesh.uv_layers) != 1 or len(mesh.color_attributes):
        raise ValueError('Unexpected mesh layers')
    names = [b.name for b in arm.data.bones]
    lookup = np.array([names.index(g.name) for g in body.vertex_groups])
    weights = np.zeros((len(points),len(names)))
    for vert in mesh.vertices:
        for g in vert.groups:
            weights[vert.index,lookup[g.group]] = g.weight
    normal = np.empty((len(tri)*3,3),dtype='f')
    mesh.corner_normals.foreach_get('vector',normal.ravel())
    normal = normal.reshape(-1,3,3)
    label = huayan_weights.islands(tri,len(points))
    body_label = np.bincount(label).argmax()
    main = label == body_label

    shaped = huayan_form.ears(huayan_form.part(points,tri,mat),tri,mat,main)
    moved = np.linalg.norm(shaped-points,axis=1) > 2.e-5
    a,b,c = shaped[tri].astype(float).transpose(1,0,2)
    face = np.cross(b-a,c-a)
    smooth = np.zeros((len(points),3))
    for i in range(3):
        np.add.at(smooth,tri[:,i],face)
    smooth /= np.maximum(np.linalg.norm(smooth,axis=1,keepdims=True),1.e-20)
    normal[moved[tri]] = smooth[tri][moved[tri]]

    rest = points.astype(float)
    skin = huayan_weights.torso(rest,tri,mat,weights,names,main)
    skin = huayan_weights.pendants(rest,tri,label,main,weights,skin)
    points,tri,uv,normal,mat,skin,label = huayan_form.cards(shaped,tri,uv,normal,mat,skin,label)
    points,tri,uv,normal,mat,skin,main = huayan_joints.refine(
        points,tri,uv,normal,mat,skin,label==body_label)
    heads = np.array([b.head_local for b in arm.data.bones])
    skin = huayan_joints.bend(points.astype(float),skin,names,heads,main)

    layer = mesh.uv_layers.active.name
    mesh.clear_geometry()
    mesh.from_pydata(points.tolist(),[],tri.tolist())
    mesh.uv_layers.new(name=layer).uv.foreach_set('vector',uv.astype('f').ravel())
    mesh.polygons.foreach_set('use_smooth',np.ones(len(tri),dtype=bool))
    mesh.update()
    normal = normal.reshape(-1,3).astype(float)
    normal /= np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1.e-12)
    mesh.normals_split_custom_set(normal.tolist())
    body.vertex_groups.clear()
    for j in np.flatnonzero(skin.max(0)>0.):
        group = body.vertex_groups.new(name=names[j])
        for i in np.flatnonzero(skin[:,j]>0.).tolist():
            group.add([i],float(skin[i,j]),'REPLACE')
    print('Repaired mesh',len(points),'vertices',len(tri),'triangles')
    return points,tri,uv,mat


def native(collection, reference=False):
    with bpy.data.libraries.load(str(HERO/'rig/SK_HuaYan.blend'),link=False) as (_,dst):
        dst.objects = ['Armature','BodyClean']
    arm, body = dst.objects
    for item in (arm,body):
        collection.objects.link(item)
        item.data.transform(Matrix.Scale(.01,4))
    assert body.parent == arm and len(arm.data.bones)==89
    arm.show_in_front = False
    arm.data.display_type = 'STICK'
    mesh = body.data
    assert body.name == 'BodyClean' and len(mesh.vertices)==60669
    v = np.empty((len(mesh.vertices),3),dtype='f')
    tri = np.empty((len(mesh.polygons),3),dtype='i')
    uv = np.empty((*tri.shape,2),dtype='f')
    mat = np.empty(len(tri),dtype='i')
    mesh.vertices.foreach_get('co',v.ravel())
    mesh.loops.foreach_get('vertex_index',tri.ravel())
    mesh.uv_layers.active.uv.foreach_get('vector',uv.ravel())
    mesh.polygons.foreach_get('material_index',mat)
    # Work in the real loop order, preserving all authored garment corners.
    fixed = huayan_seam.repair(v,tri,uv,mat)
    fixed = huayan_temple.repair(v,tri,fixed,mat)
    fixed = huayan_jaw.neck_uv(v,tri,fixed,mat)
    changed = np.any(fixed!=uv,axis=(1,2))
    print('Atlas repairs',np.bincount(mat[changed]),int(changed.sum()))
    if changed.sum()!=51 or v[tri[changed],2].min()<1.39:
        raise ValueError('Unexpected facial UV selection')
    if not reference:
        mesh.uv_layers.active.uv.foreach_set('vector',fixed.ravel())
        points = huayan_relief.sculpt(v,tri,uv,mat)
        points = huayan_jaw.sculpt(points,tri,mat)
        trim_spike(points,tri,mat)
        huayan_flyaway.tuck(points,tri,uv,mat)
        mesh.vertices.foreach_set('co',points.ravel())
        mesh.update()
        points,tri,uv,mat = repair(arm,body,points,tri,fixed,mat)
    slots = np.array([0,0,0,0,1,2],dtype='i')[mat]
    mesh.materials.clear()
    for family in ['Body','Jewelry','HairCard']:
        mesh.materials.append(shader(family,reference))
    mesh.polygons.foreach_set('material_index',slots)
    mesh.update()
    bpy.context.view_layer.update()
    if not reference:
        lashes(arm,collection,points,tri,uv,mat)
    return arm,body


def lashes(arm,collection,v,tri,uv,mat):
    """Root short, tapered fans on the measured upper ledge of each eye."""
    model = geometry.Model()
    model.anchor('head')
    face = (mat<=1)&(v[tri,2].min(1)>1.46)&(v[tri,1].max(1)<-.070)
    chart = np.stack((3291.5-4096*uv[face,:,1],3053.5-4096*uv[face,:,0]),-1)
    good = ((chart>0.)&(chart<1024.)).all((1,2))
    uv_tri = chart[good].astype('d')
    corners = v[tri[face][good]]
    planar = np.concatenate([uv_tri,np.ones((*uv_tri.shape[:2],1))],axis=2)
    to_bary = np.linalg.pinv(planar)

    def point(x,y):
        q = np.array([x,y,1.])@to_bary
        best = q.min(1).argmax()
        if q[best].min()<-.02:
            raise ValueError('Lash root outside facial chart')
        return q[best]@corners[best]

    # The brow overhangs the recessed upper ledge by up to 6 mm. Fit
    # each curl to the frontmost skin in XZ, including the space between
    # the four tube sections, so it cannot disappear back into the lid.
    front = (mat<=1)&(v[tri,2].max(1)>1.48)&(v[tri,2].min(1)<1.51)&(v[tri,1].max(1)<-.06)
    shell = v[tri[front]].astype(float)
    screen = np.concatenate([shell[:,:,[0,2]],np.ones((*shell.shape[:2],1))],axis=2)
    rays = np.linalg.pinv(screen)
    progress = np.array([0., .35, .70, 1.])
    projection = progress*(1.39-.39*progress)
    samples = np.linspace(.28,1.,14)
    advance = np.interp(samples,progress,projection)

    rng = np.random.default_rng(22951)
    for side in (0,1):
        sign = 1 if side else -1
        knots = huayan_relief.EYES[side][0]
        # Small groups converge toward irregular crests, with shorter
        # lashes near the tear duct and a longer sweep at the outer canthus.
        end = 0
        for j in range(55):
            if j==end:
                end = min(55,j+rng.integers(3,7))
                centre = .5*(j+end-1)
                curl = rng.uniform(.90,1.10)
            t = .063+.894*(j+rng.uniform(-.19,.19))/54.
            x = knots[0]+(knots[-1]-knots[0])*(t if side else 1.-t)
            y = huayan_relief.upper_y(side,x)-rng.uniform(.55,2.2)
            p = point(x,y)
            envelope = sin(pi*t*.79)
            length = curl*rng.uniform(.75,1.16)
            rise = .00035+(.00378*envelope+.00162*t**2)*length
            flare = sign*(.00386*t**1.63+.00020*(centre-j)-.00035+rng.uniform(-.00017,.00017))
            arc = np.array([p + [flare*u*(.62+.38*u), .00041, rise*u*(.96*u+.04)]
                            for u in progress])
            projected = np.stack([np.interp(samples,progress,arc[:,k]) for k in (0,2)],1)
            bary = np.column_stack([projected,np.ones_like(samples)])@rays
            depths = (bary*shell[:,None,:,1]).sum(2)
            skin = np.min(np.where(bary.min(2)>=-1.e-7,depths,np.inf),axis=0)
            if not np.isfinite(skin).all():
                raise ValueError("Lash arc outside eyelid surface")
            clearance = (arc[0,1]-skin+.00038+.00032*samples)/advance
            reach = max(.002+.0045*envelope*length,clearance.max())
            arc[:,1] -= reach*projection
            w = rng.uniform(.000094,.000138)*(.62+.38*envelope)
            model.tube('Upper lash','silk:321D1C',arc,[w,w*.94,w*.63,w*.22],sides=4)
    import huayan_strands
    huayan_strands.add(model,v,tri,mat)
    obj = studio.mesh_object('HuaYan_Lashes',model.parts,PERSON,collection)
    obj.parent = arm
    vg = obj.vertex_groups.new(name='head')
    vg.add(list(range(len(obj.data.vertices))),1.,'REPLACE')
    obj.modifiers.new('Deform','ARMATURE').object = arm


def pose(arm):
    build.rotate(arm,'spine_03',(1.2,-.55,-3.4))
    build.rotate(arm,'neck_01',(-.3,.5,2.1))
    build.rotate(arm,'head',(-.9,1.1,5.2))
    for side in (1,-1):
        suf = '_l' if side==1 else '_r'
        sh,el,wr = [arm.data.bones[b+suf].head_local for b in ('upperarm','lowerarm','hand')]
        lift = (el-sh).rotation_difference(Vector((.251*side,.052-.047*side,-.968)))
        tilt = lift.inverted() @ Vector((.054*side,-.273-.063*side,-1.))
        bend = (wr-el).rotation_difference(tilt)
        build.rotate(arm,'upperarm'+suf,lift)
        build.rotate(arm,'lowerarm'+suf,bend)
    bpy.context.view_layer.update()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--views',nargs='*',default=['portrait','portrait35','portrait-35'])
    parser.add_argument('--deliver',action='store_true')
    parser.add_argument('--bind',action='store_true')
    parser.add_argument('--gallery',action='store_true')
    parser.add_argument('--reference',action='store_true')
    parser.add_argument('--samples',type=int,default=10)
    parser.add_argument('--size',type=int,default=1056)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.reference and args.deliver:
        parser.error('The original is used only for comparison')
    scene = studio.setup(args.samples,True)
    collection = bpy.data.collections.new('Hua Yan | Shuangjin')
    scene.collection.children.link(collection)
    arm,body = native(collection,args.reference)
    if not args.bind:
        pose(arm)
    bpy.data.orphans_purge(do_recursive=True)
    studio.rig_lights(scene)
    if args.deliver:
        from huayan_export import publish_local
        publish_local(PERSON,arm)
    if args.gallery:
        from huayan_export import render_views
        render_views(scene,args.reference)
    for angle in args.views:
        dest = HERE/(('baseline-' if args.reference else 'fit-')+angle+'.png')
        h = args.size
        if angle == 'detail':
            from review import detail
            detail(scene, PERSON, dest, h, args.samples)
        elif angle.startswith('portrait'):
            studio.photo(scene,dest,(0.,-.036,1.512),2.,float(angle[8:] or 0.),1.8,h,h,.379)
        else:
            studio.photo(scene,dest,(0.,0.,.838),6.,float(angle),7.,int(h*.66),h,1.895)


if __name__ == '__main__':
    main()
