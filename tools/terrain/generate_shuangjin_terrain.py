#!/usr/bin/env python3
"""Bake ART-010/020/021 from Shuangjin.terrain's controls and the committed city.

Rows increase south (+Y), columns east (+X). Landscape weights sample vertices;
shader textures sample texel centres. Cover, berth, and connection data come
only from the authenticated SJ022 district pages. No builder or editor required.
"""
from __future__ import annotations

import argparse
import json
import hashlib
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates, zoom, distance_transform_edt
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/dcc'))
import shuangjin_common as sj

BASELINE = '94cc98eafc04651ae144ae71672fabe337cbfab0'
CONFIG = ROOT / 'ArtSource/Terrain/Shuangjin.vars.json'
OUTPUT = ROOT / 'Staging/Terrain'
PREVIEW = ROOT / 'Saved/Previews/ARCH-004/ART-020-shuangjin-landmass.png'
LAYERS = ('WharfTimber', 'CanalFlagstone', 'CivicPlinth', 'TeahouseStone', 'TerraceAlley', 'ShrineHeadland')
SHELTER_SIZE = 2048
ROOF_RANGE_CM = 6000


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def load_inputs(config=CONFIG, *, root=ROOT):
    data = root / 'Content/Data'
    cfg = read_json(config)
    graph = read_json(config.with_name('Shuangjin.terrain'))['Assets']['$values'][0]
    controls = graph['Automation']['Variables']
    bounds = read_json(data / 'ShuangjinBounds.json')
    districts = read_json(data / 'ShuangjinDistricts.json')['districts']
    city = sj.load_layout(root)
    for key in ('landscapeResolution', 'vertexSpacingCm', 'landscapeHalfExtentCm', 'landscapeZScale', 'waterSurfaceZCm'):
        if cfg[key] != bounds[key]:
            raise ValueError(f'{key} differs from ShuangjinBounds.json')
    shelter = [bounds['shelterBounds' + k + 'Cm'] for k in ('MinX', 'MinY', 'MaxX', 'MaxY')]
    if (cfg['shelterBoundsCm'] != shelter or shelter != [-26400, -28800, 24800, 28800]
            or cfg['schemaVersion'] != 1 or cfg['seed'] != controls['Seed']
            or cfg['layoutRevision'] != sj.REVISION or cfg['layoutSeed'] != 108022
            or cfg['landscapeResolution'] != controls['Resolution'] or controls['Resolution'] != 1009
            or cfg['vertexSpacingCm'] != 100 or cfg['landscapeHalfExtentCm'] != 50400
            or cfg['landscapeZScale'] != 100 or cfg['waterSurfaceZCm'] != 0
            or cfg['u16ZeroElevation'] != 32768 or cfg['u16UnitsPerMeter'] != 128
            or tuple(cfg['groundLayers']) != LAYERS or set(cfg['canals']) != {'North', 'South', 'Cross'}):
        raise ValueError('Shuangjin graph, vertex grid, shelter bounds or channels violate the ART-010/020/021 contract')
    canals = {r['id'].removeprefix('LNK_Canal_'): {
        'halfWidthM': r['widthCm']/200, 'pointsM': [[x/100,y/100] for x,y,_ in r['pointsCm']]}
        for r in city['Links'] if r['kind'] == 'canal'}
    if ('roofFootprints' in cfg or canals != cfg['canals'] or len(districts) != 6
            or {b['districtId'] for b in city['Lots']} != {d['id'] for d in districts}):
        raise ValueError('Stale city geography or duplicated cover authoring')
    return cfg, controls, sorted(districts, key=lambda d: d['index']), city


def shelter_texture(cfg, cover):
    """Closed world cuts at texel centres. Resolve stacked returns before computing AO."""
    roof = np.zeros((SHELTER_SIZE, SHELTER_SIZE), dtype=np.uint16)
    x0, y0, x1, y1 = cfg['shelterBoundsCm']
    dx, dy = (x1 - x0) / SHELTER_SIZE, (y1 - y0) / SHELTER_SIZE
    x, y = (np.arange(SHELTER_SIZE)+0.5)*dx+x0, (np.arange(SHELTER_SIZE)+0.5)*dy+y0
    for row in cover:
        a,b,floor,c,d,top = row['boxCm']
        if not (x0 <= a < c <= x1 and y0 <= b < d <= y1 and 0 <= floor < top <= ROOF_RANGE_CM):
            raise ValueError(f"Invalid cover: {row['id']}")
        tile = roof[y.searchsorted(b):y.searchsorted(d,'right'), x.searchsorted(a):x.searchsorted(c,'right')]
        np.maximum(tile, top, out=tile)
    encoded = np.rint(roof.astype(float)*65535/ROOF_RANGE_CM).astype(np.uint16)
    inset = distance_transform_edt(roof > 0, sampling=(dy,dx))
    ambient = np.where(roof > 0, np.rint(228-84*smooth(inset,0,400)), 255)
    return np.dstack(((roof > 0)*255, encoded >> 8, encoded & 255, ambient)).astype(np.uint8)


def smooth(v, low, high):
    t = np.clip((v - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def byte(v):
    return np.rint(np.clip(v, 0, 1) * 255).astype(np.uint8)


def district_masks(x, y, districts):
    """Extend outermost districts to the collar. Quantize cumulative weights to conserve all 255 units."""
    px = np.clip(x * 100, min(d['minXCm'] for d in districts), max(d['maxXCm'] for d in districts) - 1)
    py = np.clip(y * 100, min(d['minYCm'] for d in districts), max(d['maxYCm'] for d in districts) - 1)
    total = np.zeros_like(x)
    for d in districts:
        inside = (px >= d['minXCm']) & (px < d['maxXCm']) & (py >= d['minYCm']) & (py < d['maxYCm'])
        prev = byte(total)
        total += gaussian_filter(inside.astype(np.float32), 2.2)
        yield byte(total) - prev
    if not np.allclose(total, 1):
        raise ValueError('District footprints must tile the playable rectangle exactly')


def inland(x, y, noise, controls):
    # Broad civic plinth to the north; stepped tea street, then two tiers of homes
    # with intermediate retaining banks. Stagger their toes along the contour.
    drift = noise(66)
    toe = x + 2.1 * drift + 1.3 * noise(25)
    z = np.interp(x, [-168, -80, 0, 58], [1.84, 2.38, 3.46, 4.88])
    civic = np.interp(x, [-80, -49, 20, 134], [2.4, 4.9, 6.0, 7.6])
    tea = 7.3 + 1.8 * smooth(toe, 90, 115) + 1.3 * smooth(toe, 120, 134) + y.clip(-145, 160) * 0.006
    z = mix(z, tea, smooth(toe, 59, 70))
    z = mix(z, civic, smooth(-y, 137, 154) * smooth(x, -81, -66))
    lower = 13 + np.clip((y + 230) / 80, 0, 4.5)
    upper = 20 + np.clip((y + 190) / 60, 0, 5.5)
    z = mix(z, lower, smooth(toe, 143, 156))
    z += (upper - lower) * (0.46 * smooth(toe, 179, 184) + 0.54 * smooth(toe, 194, 199))
    z += 1.6 * smooth(toe, 223, 230)
    # A broad saddle carries the shrine processional route out to the beacon;
    # keep the craggy headland profile outside the colonnade, not across it.
    plaza = smooth(y, 155, 184) * (1 - smooth(y, 234, 270)) * (1 - smooth(abs(x - 25), 104, 155))
    bench = controls['HeadlandM'] - 2 * smooth(x, -24, 40) + 4 * smooth(x, 60, 110)
    bluff = mix(controls['HeadlandM'] + 3.1 * drift + noise(23), bench, plaza)
    rise = y + (1 - plaza) * (6 * drift + 2 * noise(24))
    terraces = 0.45 * smooth(rise, 143, 160) + 0.33 * smooth(rise, 163, 173) + 0.22 * smooth(rise, 177, 192)
    z = mix(z, bluff, terraces)
    # Taper out the engineered profile into overlapping, dissected outer ridges.
    outer = np.maximum(smooth(x, 234, 350), smooth(abs(y), 282, 410))
    hills = controls['FoothillRiseM'] * smooth(x + 25 * drift, 226, 510)
    shoulder = np.interp(x, [-175, 100, 240], [6, 16, 26]) + hills
    relief = 10 * drift + 4.5 * noise(32) - 3 * abs(noise(15)) + 1.1 * noise(7) + 0.45 * noise(3)
    return mix(z, np.maximum(2, shoulder + relief), outer) + 0.024 * noise(4)


def lot_field(x, y, lot):
    """Distance from the rotated foundation, not its world AABB."""
    cx, cy, _ = np.asarray(lot['centerCm']) / 100
    hx, hy = np.max(np.abs(lot['footprintCm']), axis=0) / 100
    sl = near_field(x[0], y[:, 0], (cx, cy), math.hypot(hx, hy) + 22)
    dx, dy = x[sl] - cx, y[sl] - cy
    yaw = math.radians(lot['yawDeg'])
    c, s = math.cos(yaw), math.sin(yaw)
    u, v = abs(c*dx + s*dy) - hx, abs(c*dy - s*dx) - hy
    # SAT against a 1 m radius square: include both possible triangle diagonals.
    pad = abs(c) + abs(s) + 1e-8
    touches = ((u <= pad) & (v <= pad) & (abs(dx) <= 1 + hx*abs(c) + hy*abs(s) + 1e-8)
               & (abs(dy) <= 1 + hx*abs(s) + hy*abs(c) + 1e-8))
    return sl, np.hypot(u.clip(0), v.clip(0)), touches


def seat_pads(z, x, y, city, *, open_air=False):
    weighted, total = np.zeros_like(z), np.zeros_like(z)
    ceiling = np.full_like(z, np.inf)
    for lot in city['Lots']:
        if (lot['kind'] == 'OpenAir') != open_air:
            continue
        sl, dist, cells = lot_field(x, y, lot)
        # The lower party-wall footing wins on shared vertices. Never fill a
        # channel to seat a shed: cut its water-level return into the bank.
        target = (lot['centerCm'][2]-2)/100
        if open_air:
            target = np.minimum(z[sl], math.floor(target*128)/128)
        np.minimum(ceiling[sl], target, out=ceiling[sl], where=cells)
        weight = (1-smooth(dist, 4, 10 if open_air else 22))*(6/np.maximum(0.1, dist))**3
        weighted[sl] += weight*target
        total[sl] += weight
    z[:] = np.where(np.isfinite(ceiling), ceiling, (z+weighted)/(1+total))
    return ceiling


STREETS = {'street', 'alley', 'quay', 'stair_street'}


def paving_fields(x, y, city):
    """Sweep each graded ribbon and cap its earthwork just below dressed stone."""
    paved = np.zeros(x.shape, bool)
    banks = np.zeros_like(paved)
    grade = np.full_like(x, np.inf)
    for link in city['Links']:
        kind = link['kind']
        if kind == 'air':
            continue
        if kind == 'hub':
            cx, cy, h = np.asarray(link['centerCm']) / 100
            hx, hy = np.asarray(link['halfCm']) / 100
            area = (abs(x-cx) <= hx+0.5) & (abs(y-cy) <= hy+0.5)
            paved |= area
            grade[area] = np.minimum(grade[area], h)
            continue
        points = np.asarray(link['pointsCm']) / 100
        radius = link['widthCm']/200 + math.sqrt(0.5)
        for a, b in zip(points, points[1:]):
            dx, dy, dz = b-a
            sl = near_field(x[0], y[:, 0], (a+b)/2, math.hypot(dx, dy)/2 + radius)
            u, v = x[sl]-a[0], y[sl]-a[1]
            t = np.clip((u*dx + v*dy)/(dx*dx + dy*dy), 0, 1)
            distance = np.hypot(u-t*dx, v-t*dy)
            if kind == 'canal':
                # Both dressed towpaths follow the entire bent reach. Subtract
                # the water only after unioning all segments at the junctions.
                banks[sl] |= distance <= radius + 2
                continue
            inside = distance <= radius
            paved[sl] |= inside
            if kind in STREETS:
                np.minimum(grade[sl], a[2]+t*dz, out=grade[sl], where=inside)
    for lot in city['Lots']:
        if lot['kind'] != 'OpenAir':
            sl, dist, _ = lot_field(x, y, lot)
            # Include the courtyard, crosswise sill and side passages.
            paved[sl] |= dist <= 2
    for row in city['Stalls'] + city['Scenes'] + city['Connectives']:
        paved[near_field(x[0], y[:, 0], np.asarray(row['centerCm'])/100, 2.5)] = True
    # The turned miters, masonry returns and finished flagstone apron extend
    # beyond the centreline sweep. Keep the natural headland and rockeries
    # available, but dilate the developed D6 edges by a full two metres.
    headland = (y >= 156) & (y <= 280) & (x >= -255) & (x <= 235)
    paved |= headland & (distance_transform_edt(~paved) <= 2.)
    for row in city['Connectives']:
        if row['id'] in sj.MOON_BEDS:
            u, v = sj.MOON_BEDS[row['id']]
            bed = (x >= u) & (x < u+4) & (y >= v) & (y < v+8)
            if bed.sum() != 32 or np.any((paved | banks)[bed]):
                raise ValueError(f"{row['id']}: planting bed intersects dressed paving")
            # Grade a narrow planted shelf behind the reveal, not the alley.
            grade[bed] = row['centerCm'][2]/100 + .09
        if row['treePitBoundsCm']:
            a, b, c, d = np.asarray(row['treePitBoundsCm'])/100
            pit = (x >= a) & (x <= c) & (y >= b) & (y <= d)
            paved[pit] = banks[pit] = False
    bx, by = np.asarray(sj.CANAL_BED_CM) / 100
    pad = (abs(x-bx) <= 2) & (abs(y-by) <= 2)
    if paved[pad].any():
        raise ValueError('Canal tree pit conflicts with street or plaza')
    grade[pad] = 3.48
    return paved, banks, grade


def grade_routes(z, grade):
    # Feather toward the nearest paved section, keeping exact profile under
    # the ribbon. Earthwork never supplies the visible stair tread itself.
    dist, indices = distance_transform_edt(~np.isfinite(grade), return_indices=True)
    target = grade[tuple(indices)] - 0.05
    z[:] = mix(target, z, smooth(dist, 0, 10))


def waterways(x, y, cfg, controls, noise):
    """Return carved bed, shore blend and a velocity field shared by all water outputs."""
    coast_x, coast_y = np.transpose(cfg['coastXYm'])
    rough = smooth(y, 128, 180) + smooth(-y, 248, 312)
    # Perturb the coast polyline, not the 2-D distance field: the latter can fold
    # into tiny disconnected basins at the foot of the headland.
    rock = 7 * noise(24) + 2.4 * noise(8) + noise(3)
    shore = x - np.interp(y, coast_y, coast_x) + rough * rock[:, :1]
    channel = smooth(-x, 211, 432)
    bed = -mix(controls['QuayDepthM'], controls['ChannelDepthM'], channel) + 0.14 * noise(8)
    wet = 1 - smooth(shore, -3 - 8 * rough, 3 + 12 * rough)
    # Gradually turn the main estuary current along the coast. Blend unit vectors
    # across the junctions before normalizing; never blend wrapped angles.
    tide = 1 - smooth(shore, -25, 0)
    vx = (-0.12 + 0.1 * noise(50)) * tide
    vy = (0.54 + 0.18 * channel + 0.08 * noise(33)) * tide
    for canal in cfg['canals'].values():
        weight = np.zeros_like(x)
        tx, ty = np.zeros_like(x), np.zeros_like(y)
        points = np.array(canal['pointsM'])
        width = canal['halfWidthM']
        for a, b in zip(points, points[1:]):
            dx, dy = b - a
            length = np.hypot(dx, dy)
            t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / length**2, 0, 1)
            r = np.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
            cut = 1 - smooth(r, width - 1.5, width + 1.5)
            wet = np.maximum(wet, cut)
            bed = mix(bed, -controls['CanalDepthM'] + 0.32 * (r / width).clip(0, 1), cut)
            current = (1 - smooth(r, 0, width + 4)) * smooth(shore, -26, -1) * 0.55
            # One contribution per reach, not a double-speed pulse at every vertex.
            stronger = current > weight
            tx[stronger] = current[stronger] * dx / length
            ty[stronger] = current[stronger] * dy / length
            weight = np.maximum(weight, current)
        vx += tx
        vy += ty
    water = smooth(wet, 0, 0.9)
    vx = gaussian_filter(vx * water, 1.3)
    vy = gaussian_filter(vy * water, 1.3)
    return bed, wet, vx, vy


def flow_texture(vx, vy):
    axis = (np.arange(1024) + 0.5) * (len(vx) - 1) / 1024
    coords = np.meshgrid(axis, axis, indexing='ij')
    u, v = (map_coordinates(component, coords, order=1) for component in (vx, vy))
    speed = np.hypot(u, v)
    norm = np.maximum(speed, 1e-6)
    return byte(np.dstack((0.5 + 0.5 * u / norm, 0.5 + 0.5 * v / norm, speed)))


def baseline_map(name, root=ROOT):
    """Read the immutable LFS object locally, never smudge/download into a worktree."""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root, timeout=20, text=True,
                                       stdin=subprocess.DEVNULL).splitlines()
    rel = f'Staging/Terrain/T_Shuangjin_{name}.png'
    digest = git('show', f'{BASELINE}:{rel}')[1].removeprefix('oid sha256:')
    if len(digest) != 64 or not all(c in '0123456789abcdef' for c in digest):
        raise ValueError('invalid baseline object')
    media = next(line.split('=',1)[1] for line in git('lfs','env') if line.startswith('LocalMediaDir='))
    path = Path(media) / digest[:2] / digest[2:4] / digest
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Missing or corrupt v0.2.0 LFS object: {rel}')
    with Image.open(path) as im:
        return np.array(im)


def outside(name, size):
    if size == 1009:
        x = y = np.arange(size)-504
    elif name == 'Mask_InteriorDry':
        x,y = (np.arange(size)+0.5)*512/size-264, (np.arange(size)+0.5)*576/size-288
    else:
        x = y = (np.arange(size)+0.5)*1008/size-504
    return (x[None,:] <= -255) | (x[None,:] >= 235) | (abs(y[:,None]) >= 280)


def near_field(x, y, center, radius):
    cx, cy = center[:2]
    return np.s_[y.searchsorted(cy-radius):y.searchsorted(cy+radius,'right'),
                 x.searchsorted(cx-radius):x.searchsorted(cx+radius,'right')]


def port_fields(x, y, cfg, city, wet, vx, vy):
    """Blend water settings and tangent directions in metres before normalization."""
    speeds = np.asarray(city['Motion']['speedCmSec'])/100
    shore = x - np.interp(y, *np.transpose(cfg['coastXYm'])[::-1])
    # Keep the outside estuary, including its rough headlands, exactly as shipped.
    # Inside the port the quay follows the same authored line as the shore anchors.
    harbor = smooth(shore,-19,-7)
    edge = np.minimum.reduce([x+255,235-x,280-abs(y)])
    influence = smooth(edge,0,12)
    quay = 1-smooth(shore,-1.2,1.2)
    weight = smooth(-shore, -1, 6)
    tx, ty = -0.11*weight, weight
    speed = mix(speeds[0],speeds[1],harbor)
    for name, canal in cfg['canals'].items():
        width = canal['halfWidthM']
        strongest = np.zeros_like(x)
        cx, cy = np.zeros_like(x), np.zeros_like(y)
        points = np.asarray(canal['pointsM'])
        for a,b in zip(points,points[1:]):
            delta = b-a
            length = np.linalg.norm(delta)
            dx,dy = delta/length
            t = np.clip((x-a[0])*dx+(y-a[1])*dy,0,length)
            r = np.hypot(x-a[0]-t*dx,y-a[1]-t*dy)
            quay = np.maximum(quay, 1-smooth(r,width-0.7,width+0.7))
            blend = (1-smooth(r,width-3,width+1))*smooth(shore,-23,-10)
            stronger = blend > strongest
            cx[stronger],cy[stronger] = dx,dy
            np.maximum(strongest,blend,out=strongest)
        tx += cx*strongest
        ty += cy*strongest
        speed = mix(speed,speeds[3 if name=='Cross' else 2],strongest)
    axis = x[0]
    for link in city['Links']:
        if link['kind'] not in ('bridge','stair','landing'):
            continue
        a,b = np.asarray(link['pointsCm'])/100
        center = (a+b)/2 if link['kind']=='bridge' else b
        sl = near_field(axis,axis,center,8)
        dist = np.hypot(x[sl]-center[0],y[sl]-center[1])
        if link['kind'] != 'landing':
            target = speeds[4 if link['kind']=='bridge' else 5]
            speed[sl] = mix(speed[sl],target,1-smooth(dist,2.5,7))
    # Feather velocities as vectors, not angles. Preserve the historical
    # outer reach and never reduce depth in the navigation rectangle.
    u,v = (gaussian_filter(c*quay,1.1) for c in (tx,ty))
    norm = np.maximum(1e-6,np.hypot(u,v))
    speed *= smooth(quay,0,0.9)
    return (mix(wet,quay,influence),mix(vx,u*speed/norm,influence),mix(vy,v*speed/norm,influence),
            influence,harbor)


def contact_texture(heights, city, shelter):
    """Measure shore distance to interpolated H16 zero crossings, not the mask grid.

    Hull waterlines are oriented ellipses and pilings are 18 cm radius. Only
    near-field windows are evaluated per object; no full grid per vessel.
    """
    n = 2048
    axis = (np.arange(n)+0.5)*1008/n-504
    z = heights.astype(np.float32)-32768
    # Densify the actual bed in a narrow shoreline strip for sub-texel distances.
    rough = distance_transform_edt(z>0)+distance_transform_edt(z<=0)
    row,col = np.where(rough[:-1,:-1] <= 2)
    samples = []
    for t in np.arange(20)/20:
        for data,flip in ((z,False),(z.T,True)):
            j,i = (col,row) if flip else (row,col)
            a = mix(data[j,i],data[j+1,i],t)
            b = mix(data[j,i+1],data[j+1,i+1],t)
            hit = (a<=0) != (b<=0)
            pts = np.column_stack((i[hit]+a[hit]/(a[hit]-b[hit]),j[hit]+t))-504
            samples.append(pts[:,::-1] if flip else pts)
    shore = np.full((n,n),2,dtype=np.float32)
    grid = np.rint(axis+504).astype(int)
    v,u = np.where(rough[np.ix_(grid,grid)] <= 4)
    tree = cKDTree(np.vstack(samples))
    shore[v,u] = np.minimum(2, tree.query(np.column_stack((axis[u],axis[v])))[0])
    obstacle = np.full_like(shore,2)
    catalog = sj.build_catalog(city)

    def stamp(point, yaw, length, width):
        center = np.asarray(point)/100
        sl = near_field(axis,axis,center,max(length,width)+2)
        dx,dy = axis[sl[1]][None,:]-center[0],axis[sl[0]][:,None]-center[1]
        a = math.radians(yaw)
        p = np.abs(dx*math.cos(a)+dy*math.sin(a))
        q = np.abs(dy*math.cos(a)-dx*math.sin(a))
        # Closest point on an ellipse: monotone Lagrange multiplier outside;
        # return zero inside the obstacle footprint.
        lo,hi = np.zeros_like(p),np.full_like(p,2*(length+width)**2+20)
        for _ in range(18):
            k = (lo+hi)/2
            far = (p*length/(k+length**2))**2+(q*width/(k+width**2))**2 > 1
            lo,hi = np.where(far,k,lo),np.where(far,hi,k)
        dist = np.hypot(p*lo/(lo+length**2),q*lo/(lo+width**2))
        np.minimum(obstacle[sl],dist,out=obstacle[sl])

    for berth in city['Berths']:
        length,width,_ = catalog[berth['design']]['spanCm']
        stamp(berth['centerCm'],berth['yawDeg'],length/200,width/200)
        for key in ('shoreACm','shoreBCm'):
            stamp(berth[key],0,0.18,0.18)
    for link in city['Links']:
        is_port = link['design'].startswith('SM_Port_')
        if not is_port and not (link['kind'] == 'stair' and link['design'] == 'None'):
            continue
        a,b = link['pointsCm']
        yaw = math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        if link['kind'] in ('gallery', 'stair'):
            # Signed projection along the complete repeat run: masonry faces
            # and stair toes interrupt the water even between pile sockets.
            start, end = np.asarray([a[:2], b[:2]]) / 100
            length = np.linalg.norm(end-start)
            ux, uy = (end-start)/length
            sl = near_field(axis, axis, (start+end)/2, length/2+6)
            dx = axis[sl[1]][None,:]-start[0]
            dy = axis[sl[0]][:,None]-start[1]
            along = abs(dx*ux + dy*uy - length/2)-length/2
            half_w = catalog[link['design']]['spanCm'][1]/200 if is_port else link['widthCm']/200
            across = abs(dy*ux - dx*uy)-half_w
            dist = np.hypot(along.clip(0), across.clip(0))
            np.minimum(obstacle[sl], dist, out=obstacle[sl])
        if is_port:
            for key,point in catalog[link['design']]['sockets'].items():
                if key.startswith('Pile_'):
                    stamp(sj.transform_cm(point,a,yaw),0,0.18,0.18)
    chop = map_coordinates(shelter, np.meshgrid(axis+504,axis+504,indexing='ij'),order=1)
    # Keep a tight wavelet core while retaining the full 2 m distance fields.
    edge = np.maximum(1-smooth(shore,0,0.85),1-smooth(obstacle,0.3,1.55))
    return byte(np.dstack((shore/2,obstacle/2,np.maximum(chop*0.74,edge),edge)))


def _build_natural_base(cfg, controls, seed=None):
    """Build natural base terrain, waterways, flow, and pre-relief snapshot."""
    n = cfg['landscapeResolution']
    rng = np.random.default_rng(cfg['seed'] if seed is None else seed)
    x, y = np.meshgrid(np.arange(n, dtype=np.float32) - n // 2, np.arange(n, dtype=np.float32) - n // 2)

    def noise(scale):
        dim = round(n / scale) + 1
        return zoom(rng.standard_normal((dim, dim), dtype=np.float32), n / dim, order=3)

    z = inland(x, y, noise, controls)
    bed, wet, vx, vy = waterways(x, y, cfg, controls, noise)
    original = mix(z, bed, wet)
    return x, y, noise, z, bed, wet, vx, vy, original


def _is_real_numeric_2d(arr):
    return arr.ndim == 2 and (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating))


def _apply_local_relief(base, delta_m=None, weight=None, allowed_mask=None):
    """Apply an optional in-memory signed elevation delta within an explicit permission mask."""
    if delta_m is None and weight is None:
        return base
    if delta_m is None or weight is None:
        raise ValueError('Local relief requires both delta_m and weight')
    if allowed_mask is None:
        raise ValueError('Local relief requires an explicit allowed_mask')

    base_arr = np.asarray(base)
    delta_arr = np.asarray(delta_m)
    weight_arr = np.asarray(weight)
    mask_arr = np.asarray(allowed_mask)

    if base_arr.ndim != 2 or not np.issubdtype(base_arr.dtype, np.floating):
        raise ValueError('base must be a 2-D floating array')
    if not _is_real_numeric_2d(delta_arr) or not _is_real_numeric_2d(weight_arr):
        raise ValueError('delta_m and weight must be 2-D real numeric arrays')
    if mask_arr.ndim != 2 or mask_arr.dtype != np.bool_:
        raise ValueError('allowed_mask must be a 2-D boolean array')
    if not (delta_arr.shape == base_arr.shape == weight_arr.shape == mask_arr.shape):
        raise ValueError('Local relief inputs must have matching 2-D shapes')
    if not (np.all(np.isfinite(base_arr)) and np.all(np.isfinite(delta_arr)) and np.all(np.isfinite(weight_arr))):
        raise ValueError('Local relief inputs must be finite')
    if not np.all((weight_arr >= 0) & (weight_arr <= 1)):
        raise ValueError('Local relief weights must lie in [0, 1]')

    result = np.array(base_arr, copy=True)
    active = mask_arr & (weight_arr > 0)
    if np.any(active):
        with np.errstate(over='ignore'):
            result[active] = base_arr[active] + delta_arr[active] * weight_arr[active]
        if not np.all(np.isfinite(result)):
            raise ValueError('Local relief composition produced non-finite elevation')
    return result


D2_V0212_NEW_LINKS = frozenset({
    'LNK_D2_WarehouseFreightLane',
    'LNK_D2_EastTerraceLane',
    'LNK_D2_SouthProduceCrossLane',
    'LNK_D2_SouthHillsideTerraceWalk',
    'LNK_D2_NorthBorderCartway',
    'LNK_D2_WarehouseWaterStair',
})

D2_STAGE3_PATCH_BOUNDS = {
    'H16_Patch_CanalJunctionMiter': (-24, -9, -74, 82),
    'H16_Patch_WarehouseQuay': (-72, 56, -112, -86),
    'H16_Patch_EastTerraceStep': (42, 64, -36, 118),
    'H16_Patch_SouthHillsideTerrace': (-78, 62, 140, 158),
}


def _d2_baseline_city(city):
    """Filter out additive v0.2.12 D2 rows so D1/D3-D6 stay bit-identical (DEC-136)."""
    def is_new_numbered(row_id, prefix, start_num):
        return row_id.startswith(prefix) and row_id[len(prefix):].isdigit() and int(row_id[len(prefix):]) >= start_num

    return {
        **city,
        'Lots': [r for r in city['Lots'] if not is_new_numbered(r['id'], 'BLD_D2_', 82)],
        'Links': [r for r in city['Links'] if r['id'] not in D2_V0212_NEW_LINKS],
        'Connectives': [r for r in city['Connectives'] if not is_new_numbered(r['id'], 'CONN_D2_', 61)],
        'Stalls': [r for r in city['Stalls'] if not is_new_numbered(r['id'], 'STL_D2_', 85)],
        'Scenes': [r for r in city['Scenes'] if not is_new_numbered(r['id'], 'SCN_D2_', 33)],
    }


def _apply_d2_stage3_patches(z, x, y, wet, grade):
    """Apply the 4 localized Stage-3 D2 H16 patches strictly inside D2 interior masks (0 PRNG draws)."""
    z = np.array(z, copy=True)

    # 1. H16_Patch_CanalJunctionMiter (X in [-24, -9] m, Y in [-74, 82] m):
    # Smooth orthogonal bank intersection radii behind the mitered ashlar junctions
    # while leaving the navigable channel bed untouched, and clear beneath LNK_D2_WarehouseWaterStair.
    m1 = (x >= -24) & (x <= -9) & (y >= -74) & (y <= 82)
    z_smooth_m1 = gaussian_filter(z, 1.35)
    corner_w = np.zeros_like(z)
    for cx, cy in ((-22.3, -57.6), (-11.7, -57.6), (-22.3, 65.6), (-11.7, 65.6)):
        d = np.hypot(x - cx, y - cy)
        corner_w = np.maximum(corner_w, 1.0 - smooth(d, 1.0, 3.8))
    w1 = corner_w * m1 * (z > 0.25) * (wet < 0.25)
    z = mix(z, z_smooth_m1, 0.65 * w1)
    # Keep earthwork cleanly beneath LNK_D2_WarehouseWaterStair [-22,-74.65,3.18]->[-22,-70.50,0.40].
    stair_box = m1 & (np.abs(x + 22.0) <= 1.8) & (y >= -74.65) & (y <= -70.5)
    stair_t = np.clip((y + 74.65) / 4.15, 0.0, 1.0)
    stair_ceil = 3.18 + (0.40 - 3.18) * stair_t - 0.12
    z = np.where(stair_box & (z > stair_ceil), stair_ceil, z)

    # 2. H16_Patch_WarehouseQuay (X in [-72, 56] m, Y in [-112, -86] m):
    # Grade LM_CanalWarehouse freight court & BLD_D2_082..086 cleanly toward North Canal.
    m2 = (x >= -72) & (x <= 56) & (y >= -112) & (y <= -86)
    wx2 = smooth(x, -72.0, -68.0) * (1.0 - smooth(x, 52.0, 56.0))
    wy2 = smooth(y, -112.0, -109.0) * (1.0 - smooth(y, -89.0, -86.0))
    w2 = wx2 * wy2 * m2
    quay_target = np.interp(x, [-72.0, -52.5, -22.0, 6.5, 24.5, 51.5, 56.0],
                            [2.52, 2.74, 2.86, 3.53, 4.08, 4.74, 4.82])
    z = mix(z, quay_target, 0.72 * w2)

    # 3. H16_Patch_EastTerraceStep (X in [42, 64] m, Y in [-36, 118] m):
    # Bench V5, V1, V12 & BLD_D2_090..095 into two flat Song masonry terraces toward D4.
    m3 = (x >= 42) & (x <= 64) & (y >= -36) & (y <= 118)
    wx3 = smooth(x, 42.0, 45.0) * (1.0 - smooth(x, 62.0, 64.0))
    wy3 = smooth(y, -36.0, -32.0) * (1.0 - smooth(y, 114.0, 118.0))
    w3 = wx3 * wy3 * m3
    lower_bench = np.where(y < 72.0, 4.66, np.interp(y, [72.0, 95.0, 118.0], [4.62, 4.22, 4.48]))
    upper_bench = np.where(y < 72.0, 5.20, np.interp(y, [72.0, 95.0, 118.0], [5.12, 4.86, 5.02]))
    step_t = smooth(x, 56.5, 59.5)
    terrace_target = mix(lower_bench, upper_bench, step_t)
    # Feather up toward existing D4 slope near X = 62..64 m without touching X >= 65 m.
    terrace_target = mix(terrace_target, z, smooth(x, 60.5, 64.0))
    z = mix(z, terrace_target, 0.85 * w3)

    # 4. H16_Patch_SouthHillsideTerrace (X in [-78, 62] m, Y in [140, 158] m):
    # Cut a flat stone bench for LNK_D2_SouthHillsideTerraceWalk, CONN_D2_069 & CONN_D2_070.
    m4 = (x >= -78) & (x <= 62) & (y >= 140) & (y <= 158)
    wx4 = smooth(x, -78.0, -74.0) * (1.0 - smooth(x, 58.0, 62.0))
    wy4_bench = smooth(y, 140.0, 143.0) * (1.0 - smooth(y, 149.5, 153.5))
    walk_z = np.interp(x, [-72.0, -36.0, 0.0, 22.0, 56.0], [5.55, 5.55, 5.85, 6.15, 6.35])
    z = mix(z, walk_z, 0.92 * wx4 * wy4_bench * m4)
    # Smooth the steep transition toe between the bench (Y=150) and upper hillside (Y=158).
    wy4_toe = smooth(y, 149.0, 151.5) * (1.0 - smooth(y, 156.0, 158.0))
    z_toe = gaussian_filter(z, 1.4)
    z = mix(z, z_toe, 0.60 * wx4 * wy4_toe * m4)

    # Guarantee H16 stays below all paved link grades after local terrace smoothing.
    paved_grade = np.isfinite(grade)
    z = np.where(paved_grade, np.minimum(z, grade - 0.05), z)
    return z


def _integrate_city_pass(z, *, original, x, y, cfg, city, bed, wet, vx, vy, apply_d2_patches=False):
    z = np.array(z, copy=True)
    wet, vx, vy, influence, harbor = port_fields(x, y, cfg, city, wet, vx, vy)
    paving, banks, grade = paving_fields(x, y, city)
    grade_routes(z, grade)
    if apply_d2_patches:
        z = _apply_d2_stage3_patches(z, x, y, wet, grade)
    foundations = seat_pads(z, x, y, city)
    # Shore returns descend to the landing even where the shrine bench is high.
    for link in city['Links']:
        if link['kind'] in ('landing', 'bridge', 'stair'):
            for px, py, pz in link['pointsCm'][:2 if link['kind'] == 'bridge' else 1]:
                sl = near_field(x[0], y[:, 0], (px / 100, py / 100), 9)
                dist = np.hypot(x[sl] - px / 100, y[sl] - py / 100)
                blend = smooth(dist, 1.42, 7)
                z[sl] = mix((pz - 1) / 100, z[sl], blend)
                wet[sl] *= smooth(dist, 1.42, 2.3)
    # Grade after the shore returns: WaterStair_01 overlaps a lower shed.
    z = mix(z, bed, wet)
    if apply_d2_patches:
        # Ensure H16 stays cleanly beneath LNK_D2_WarehouseWaterStair treads
        # [-22,-74.65,3.18] -> [-22,-70.50,0.40] even after the shore-return blend,
        # and below paved D2 street/alley grades on both quad diagonals after lot pad feathering.
        stair_box = (np.abs(x + 22.0) <= 2.2) & (y >= -74.65) & (y <= -70.5)
        stair_t = np.clip((y + 74.65) / 4.15, 0.0, 1.0)
        stair_ceil = 3.18 + (0.40 - 3.18) * stair_t - 0.20
        z = np.where(stair_box & (z > stair_ceil), stair_ceil, z)
        # Apply paving ceiling only on newly added v0.2.12 D2 links so baseline links stay untouched.
        new_grade = np.full_like(x, np.inf)
        for link in city['Links']:
            if link['id'] not in D2_V0212_NEW_LINKS or link['kind'] not in STREETS:
                continue
            pts = np.asarray(link['pointsCm']) / 100
            rad = link['widthCm'] / 200 + math.sqrt(0.5) + 1.0
            for a_pt, b_pt in zip(pts, pts[1:]):
                dx_l, dy_l, dz_l = b_pt - a_pt
                sl = near_field(x[0], y[:, 0], (a_pt + b_pt) / 2, math.hypot(dx_l, dy_l) / 2 + rad)
                u, v = x[sl] - a_pt[0], y[sl] - a_pt[1]
                t = np.clip((u * dx_l + v * dy_l) / (dx_l * dx_l + dy_l * dy_l), 0, 1)
                inside = np.hypot(u - t * dx_l, v - t * dy_l) <= rad
                np.minimum(new_grade[sl], a_pt[2] + t * dz_l, out=new_grade[sl], where=inside)
        paved_new = np.isfinite(new_grade) & ~np.isfinite(foundations) & (wet < 0.25)
        z = np.where(paved_new, np.minimum(z, new_grade - 0.05), z)
    seat_pads(z, x, y, city, open_air=True)
    z = mix(original, z, smooth(np.minimum.reduce([x + 255, 235 - x, 280 - abs(y)]), 0, 4))
    # The outermost terrace is one vertex from the protected collar. Do not
    # let collar interpolation or adjacent boat-shed cuts bury a sill.
    np.copyto(z, foundations, where=np.isfinite(foundations))
    return z, vx, vy, influence, harbor, paving, banks, foundations


def _integrate_city_terrain(z, *, original, x, y, cfg, city, bed, wet, vx, vy):
    """Enforce port, route, foundation, landing, water, and perimeter city constraints."""
    z_ref, *_ = _integrate_city_pass(
        z, original=original, x=x, y=y, cfg=cfg, city=_d2_baseline_city(city),
        bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=False,
    )
    z_d2, vx, vy, influence, harbor, paving, banks, foundations = _integrate_city_pass(
        z, original=original, x=x, y=y, cfg=cfg, city=city,
        bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=True,
    )
    # Strictly clamp all v0.2.12 D2 earthwork & patches inside D2 interior so D1/D3-D6 have 0 H16 diff,
    # and protect zero-drift HUB_D2_01 / SCN_D2_04 / BLD_D2_012 from BLD_D2_088/089 pad feathering.
    d2_blend = (
        smooth(x, -80.0, -76.0)
        * (1.0 - smooth(x, 62.0, 65.0))
        * smooth(y, -145.0, -141.0)
        * (1.0 - smooth(y, 157.0, 160.0))
    )
    protected_hub = (
        smooth(x, -68.0, -64.0)
        * (1.0 - smooth(x, -24.0, -22.0))
        * smooth(y, -21.0, -18.0)
        * (1.0 - smooth(y, 25.0, 27.0))
    )
    d2_blend = d2_blend * (1.0 - protected_hub)
    z_out = np.where(d2_blend > 0.0, mix(z_ref, z_d2, d2_blend), z_ref)
    np.copyto(z_out, foundations, where=np.isfinite(foundations))
    return z_out, vx, vy, influence, harbor, paving, banks


def _derive_terrain_outputs(*, x, y, z, vx, vy, influence, harbor, paving, banks, cfg, districts, city, noise):
    """Quantize H16 and derive all 14 terrain, flow, shelter, and contact maps."""
    heights = np.rint(cfg['u16ZeroElevation'] + z * cfg['u16UnitsPerMeter'])
    if not np.all((heights >= 0) & (heights <= 65535)):
        raise ValueError('Landscape outside UE uint16 elevation range')
    masks = {f'Mask_{name}': mask for name, mask in zip(LAYERS, district_masks(x, y, districts), strict=True)}
    slope = np.hypot(*np.gradient(z))
    hollow = gaussian_filter(z, 2.8) - z
    flat = 1 - smooth(slope, 0.02, 0.115)
    flow = flow_texture(vx, vy)
    axis = (np.arange(1024) + 0.5) * 1008 / 1024
    dry = map_coordinates(heights, np.meshgrid(axis, axis, indexing='ij'), order=1) >= 32768
    flow[dry & ~outside('WaterFlowMap', 1024)] = (128, 128, 0)
    masks.update(
        H16=heights.astype(np.uint16),
        WaterFlowMap=flow,
        Mask_PavingExclude=byte(paving | (banks & (heights > 32768))),
        Mask_Flow=byte(np.hypot(vx, vy)),
        Mask_Cavity=byte(0.24 + hollow * 3),
        Mask_Puddle=byte(flat * (heights > 32768) * smooth(hollow * 12 + noise(2) * 0.38, 0.12, 0.83)),
        Mask_InteriorDry=shelter_texture(cfg, city['Cover']),
        ContactMap=contact_texture(heights, city, harbor),
    )
    # Cavity and puddle filters have support beyond the former eastern pads.
    # Restore the original boundary conditions, never read last run's outputs.
    for name in ('Mask_Cavity', 'Mask_Puddle'):
        masks[name] = np.rint(mix(baseline_map(name).astype(float), masks[name], influence)).astype(np.uint8)
    return masks


def generate(cfg, controls, districts, city, seed=None):
    """Generate all 14 Shuangjin terrain and water maps across four sequential stages."""
    x, y, noise, z, bed, wet, vx, vy, original = _build_natural_base(cfg, controls, seed=seed)
    z = _apply_local_relief(z)
    z, vx, vy, influence, harbor, paving, banks = _integrate_city_terrain(
        z, original=original, x=x, y=y, cfg=cfg, city=city, bed=bed, wet=wet, vx=vx, vy=vy
    )
    return _derive_terrain_outputs(
        x=x, y=y, z=z, vx=vx, vy=vy, influence=influence, harbor=harbor, paving=paving, banks=banks,
        cfg=cfg, districts=districts, city=city, noise=noise,
    )


def preview(maps, city, path):
    z = (maps['H16'].astype(float) - 32768) / 128
    dy, dx = np.gradient(z)
    light = (1 + 0.75 * dx + 0.52 * dy) / np.sqrt(1 + dx**2 + dy**2)
    buff, hill = np.array([207, 176, 129]), np.array([75, 101, 64])
    relief = mix(buff, hill, smooth(z, 4, 53)[..., None]) * light[..., None].clip(0.42, 1.2)
    relief[z <= 0] = np.array([65, 140, 134]) + z[z <= 0, None] * 4
    palette = [(116, 170, 157), (221, 198, 138), (147, 159, 174), (212, 132, 76), (147, 162, 99), (235, 225, 201)]
    districts = sum(maps['Mask_' + name][..., None] * np.array(col) / 255 for name, col in zip(LAYERS, palette))
    districts[z <= 0] *= 0.53
    # Crop both city panels to the same 576 m square, preserving the non-square roof projection.
    crop = np.s_[216:793, 208:785]
    overlay = Image.fromarray(relief[crop].astype('uint8')).resize((1152, 1152))
    roof = maps['Mask_InteriorDry']
    overlay.paste((181, 44, 24), (64, 0, 1088, 1152), Image.fromarray(roof[..., 0]).resize((1024, 1152)))
    sheet = Image.new('RGB', (2048, 2048), '#142c2a')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=24)
    panels = [('01   /   Elevation   +   shaded relief     ·     1008 m', relief),
              ('02   /   Wharf   Market   Civic   Tea   Lanes   Shrine', districts[crop]),
              ('03   /   Estuary   +   canal velocity     ·     RG tangent   B speed', maps['WaterFlowMap']),
              ('04   /   Highest cover     ·     512 x 576 m shelter bounds', overlay)]
    for index, (title, image) in enumerate(panels):
        x, y = 1024 * (index % 2), 1024 * (index // 2)
        draw.text((x + 32, y + 15), title, font=font, fill='#f0e2bc')
        if not isinstance(image, Image.Image):
            image = Image.fromarray(image.astype('uint8'))
        sheet.paste(image.resize((960, 960), Image.Resampling.LANCZOS), (x + 32, y + 54))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    # Downstream masonry coverage targets, not a claim of mesh placement.
    city_area = ~outside('H16', len(z))
    steep = (np.hypot(dx, dy) > math.tan(math.radians(18))) & city_area & (z > 0)
    banks = steep & (distance_transform_edt(z > 0) <= 3)
    slope = relief.copy()*0.66
    slope[steep] = (253, 161, 77)
    slope[banks] = (74, 212, 216)
    paving = relief.copy()*0.66
    paving[maps['Mask_PavingExclude'] > 0] = (248, 214, 150)
    for r in city['Connectives']:
        if r['treePitBoundsCm']:
            px,py,_ = np.rint(np.asarray(r['centerCm'])/100).astype(int)+504
            paving[py-1:py+2,px-1:px+2] = (58, 231, 125)
    draw.rectangle((0, 0, 2047, 2047), fill='#142c2a')
    for i,(title,pixels) in enumerate([
            ('Paving exclusion / green pit markers', paving),
            ('>18 deg cladding required / bank cyan / inland amber', slope)]):
        draw.text((1024*i+32, 12), title, font=font, fill='#f0e2bc')
        sheet.paste(Image.fromarray(pixels[crop].astype('uint8')).resize((960,960),Image.Resampling.NEAREST),
                    (1024*i+32,54))
    sheet.crop((0,0,2048,1024)).save(path.with_name('ART-020-paving-cladding.png'))
    print(f'Paving excluded: {np.count_nonzero(maps["Mask_PavingExclude"])} vertices; '
          f'cladding targets >18 deg: {banks.sum()} bank, {(steep & ~banks).sum()} inland')
    # Same projection for bed depth, flow seam, contact SDF and sill cuts.
    sheet = Image.new('RGB',(1800,1300),'#142c2a')
    draw = ImageDraw.Draw(sheet)
    water = maps['ContactMap']
    for i,(title,image) in enumerate([
            ('Bed depth 0-4 m / water sheet join',byte(-z/4)),
            ('Shore / obstruction / shelter',water[:,:,:3]),
            ('Edge + eddy sources',water[:,:,3]),
            ('Velocity / crossings',maps['WaterFlowMap']),
            ('Dry cuts / roof high + low',roof[:,:,:3]),
            ('Visibility under cover',roof[:,:,3])]):
        ox,oy = 600*(i%3),650*(i//3)
        panel = Image.fromarray(image).convert('RGB')
        if i < 4:
            n = len(image)
            box = tuple(round((p+504)*n/1008) for p in (-215,-115,55,155))
            panel = panel.crop(box)
        sheet.paste(panel.resize((590,590)),(ox,oy+47))
        draw.text((ox+8,oy+9),title,font=font,fill='#f0e2bc')
        if i==0:
            col = round((sj.SEAM_X_CM/100+215)*590/270)
            draw.line((col,47,col,636),fill='#e59756')
            for berth in city['Berths']:
                x,y,_ = berth['centerCm']
                if -11500 < y < 15500:
                    draw.circle(((x/100+215)*590/270,47+(y/100+115)*590/270),3,outline='#39bfb5')
    sheet.save(path.with_name('ART-021-contacts.png'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    inputs = load_inputs(args.config)
    if args.output.resolve() == OUTPUT.resolve() and args.seed not in (None, inputs[0]['seed']):
        parser.error('Use a separate --output directory for non-production seeds')
    maps = generate(*inputs, seed=args.seed)
    args.output.mkdir(parents=True, exist_ok=True)
    if args.output.is_symlink() or any((args.output/f'T_Shuangjin_{name}.png').is_symlink() for name in maps):
        parser.error('Refusing linked terrain output')
    if args.output.resolve() == OUTPUT.resolve():
        for name, arr in maps.items():
            if name not in ('ContactMap', 'Mask_PavingExclude'):
                collar = outside(name,len(arr))
                if not np.array_equal(arr[collar],baseline_map(name)[collar]):
                    raise ValueError(f'{name}: protected perimeter changed; no maps written')
    for name, arr in maps.items():
        Image.fromarray(arr).save(args.output / f'T_Shuangjin_{name}.png')
    preview(maps, inputs[3], PREVIEW)
    print(f'Baked {len(maps)} Shuangjin maps; {PREVIEW.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
