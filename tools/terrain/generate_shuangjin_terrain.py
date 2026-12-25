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
sys.path.insert(0, str(ROOT / 'tools/city'))
from shuangjin_east_rim import EAST_RIM_IDS
from shuangjin_lantern_court import COURT_IDS
from shuangjin_v0214_tables import V0214_CORRIDORS
import shuangjin_common as sj
from shuangjin_street_levels import PROTECTED_ALL, WEST_RIBBONS, warehouse_approach

BASELINE = '94cc98eafc04651ae144ae71672fabe337cbfab0'
CONFIG = ROOT / 'ArtSource/Terrain/Shuangjin.vars.json'
OUTPUT = ROOT / 'Staging/Terrain'
PREVIEW = ROOT / 'Saved/Previews/ARCH-003/ART-020-shuangjin-landmass.png'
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
        sl = np.s_[y.searchsorted(b):y.searchsorted(d,'right'), x.searchsorted(a):x.searchsorted(c,'right')]
        tile = roof[sl]
        if row['id'] == 'COV_CONN_D2_022':
            # Inverse yaw into the veranda frame. Keep the diagonal towpath
            # corners of the broad-phase cover box exposed to rain.
            angle = math.radians(174)
            co, si = math.cos(angle), math.sin(angle)
            u = x[sl[1]] - (a+c)/2
            v = y[sl[0], None] - (b+d)/2
            # Nearest sampling requires full board coverage at the gable
            # ends, but no texel may straddle the +258 cm drip outlets.
            half_u = (abs(co)*dx + abs(si)*dy)/2
            half_v = (abs(si)*dx + abs(co)*dy)/2
            along, across = co*u + si*v, co*v - si*u
            inside = (abs(along) <= 420+half_u) & (abs(across) <= 252) & (across+half_v < 258)
            np.maximum(tile, top, out=tile, where=inside)
            continue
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


def paving_fields(x, y, city, *, ribbons_only=False):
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
    if ribbons_only:
        return paved, banks, grade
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

D5_V0213_NEW_LINKS = frozenset({
    'LNK_D5_NorthCrestCross',
    'LNK_D5_WellSquareClimb',
    'LNK_D5_WestRimLookoutStep',
    'LNK_D5_CentralLoomSteps',
    'LNK_D5_ScholarCourtClimb',
    'LNK_D5_SouthMoonGateSteps',
    'LNK_D5_SouthOrchardCross',
    'LNK_D5_SouthTerraceCrest',
})

D5_STAGE3_PATCH_BOUNDS = {
    'H16_Repair_D5_WestAndLowerMidScarps': (150, 184, -278, 158),
    'H16_Repair_D5_MidScarpShift': (182, 212, -278, 158),
    'H16_Repair_D5_UpperBenchShift': (212, 235, -278, 158),
}

# Pre-v0.2.13 D5 coordinates restored strictly for the non-D5 baseline reference pass (DEC-141).
_D5_PRE_V0213_LOT_Z = {
    'BLD_D5_032': 2000, 'BLD_D5_033': 1980, 'BLD_D5_037': 1905, 'BLD_D5_038': 1818,
    'BLD_D5_039': 1853, 'BLD_D5_045': 2048, 'BLD_D5_048': 2085, 'BLD_D5_050': 2164,
    'BLD_D5_052': 2161, 'BLD_D5_054': 2211, 'BLD_D5_055': 2335, 'BLD_D5_056': 2370,
    'BLD_D5_059': 2441, 'BLD_D5_061': 2402, 'BLD_D5_063': 2132, 'BLD_D5_064': 2106,
    'BLD_D5_079': 2200, 'BLD_D5_081': 2285, 'BLD_D5_087': 2490, 'BLD_D5_089': 2595,
}
_D5_PRE_V0213_BLD_057 = ([21480, 4450, 2391], 88)
_D5_PRE_V0213_MID_NODES = {2: 1900, 4: 2040}
_D5_PRE_V0213_HUB_02_Z = 1981
_D5_PRE_V0213_STALLS = {
    'STL_D5_002': ([19361, -2398, 1888], 266),
    'STL_D5_004': ([18692, -2357, 1889], 86),
    'STL_D5_006': ([18712, -2037, 1894], 86),
    'STL_D5_008': ([18732, -1718, 1898], 86),
    'STL_D5_010': ([18752, -1398, 1903], 86),
    'STL_D5_012': ([18772, -1079, 1907], 86),
    'STL_D5_014': ([18792, -760, 1912], 86),
}
_D5_PRE_V0213_SCENE_Z = {
    'SCN_D5_05': 2000, 'SCN_D5_06': 1980, 'SCN_D5_10': 1905, 'SCN_D5_11': 1818,
    'SCN_D5_12': 1853, 'SCN_D5_18': 2048, 'SCN_D5_21': 2085, 'SCN_D5_23': 2164,
}


def _is_new_numbered(row_id, prefix, start_num):
    return row_id.startswith(prefix) and row_id[len(prefix):].isdigit() and int(row_id[len(prefix):]) >= start_num


def _v0212_city(city):
    """Strip additive and reseated v0.2.13 D5 mutations while preserving v0.2.12 D2 state."""
    lots = []
    for r in city['Lots']:
        if _is_new_numbered(r['id'], 'BLD_D5_', 93):
            continue
        if r['id'] in _D5_PRE_V0213_LOT_Z:
            c = list(r['centerCm'])
            c[2] = _D5_PRE_V0213_LOT_Z[r['id']]
            lots.append({**r, 'centerCm': c})
        elif r['id'] == 'BLD_D5_057':
            old_c, old_yaw = _D5_PRE_V0213_BLD_057
            lots.append({**r, 'centerCm': list(old_c), 'yawDeg': old_yaw})
        else:
            lots.append(r)

    links = []
    for r in city['Links']:
        if r['id'] in D5_V0213_NEW_LINKS:
            continue
        if r['id'] == 'LNK_D5_MidTerraceHutong':
            pts = [list(p) for p in r['pointsCm']]
            for idx, old_z in _D5_PRE_V0213_MID_NODES.items():
                pts[idx][2] = old_z
            links.append({**r, 'pointsCm': pts})
        elif r['id'] == 'HUB_D5_02':
            c = list(r['centerCm'])
            c[2] = _D5_PRE_V0213_HUB_02_Z
            pts = [[p[0], p[1], _D5_PRE_V0213_HUB_02_Z] for p in r['pointsCm']]
            links.append({**r, 'centerCm': c, 'pointsCm': pts})
        else:
            links.append(r)

    stalls = []
    for r in city['Stalls']:
        if _is_new_numbered(r['id'], 'STL_D5_', 15):
            continue
        if r['id'] in _D5_PRE_V0213_STALLS:
            old_c, old_yaw = _D5_PRE_V0213_STALLS[r['id']]
            stalls.append({**r, 'centerCm': list(old_c), 'yawDeg': old_yaw})
        else:
            stalls.append(r)

    scenes = []
    for r in city['Scenes']:
        if _is_new_numbered(r['id'], 'SCN_D5_', 25):
            continue
        if r['id'] in _D5_PRE_V0213_SCENE_Z:
            c = list(r['centerCm'])
            c[2] = _D5_PRE_V0213_SCENE_Z[r['id']]
            scenes.append({**r, 'centerCm': c})
        else:
            scenes.append(r)

    return {
        **city,
        'Lots': lots,
        'Links': links,
        'Connectives': [r for r in city['Connectives'] if not _is_new_numbered(r['id'], 'CONN_D5_', 71)],
        'Stalls': stalls,
        'Scenes': scenes,
    }


def _d2_baseline_city(city):
    """Filter out additive v0.2.12 D2 and v0.2.13 D5 rows so D1/D3/D4/D6 stay bit-identical."""
    base = _v0212_city(city)
    return {
        **base,
        'Lots': [r for r in base['Lots'] if not _is_new_numbered(r['id'], 'BLD_D2_', 82)],
        'Links': [r for r in base['Links'] if r['id'] not in D2_V0212_NEW_LINKS],
        'Connectives': [r for r in base['Connectives'] if not _is_new_numbered(r['id'], 'CONN_D2_', 61)],
        'Stalls': [r for r in base['Stalls'] if not _is_new_numbered(r['id'], 'STL_D2_', 85)],
        'Scenes': [r for r in base['Scenes'] if not _is_new_numbered(r['id'], 'SCN_D2_', 33)],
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


def _apply_d5_stage3_patches(z, x, y, grade):
    """Apply the 3 localized Stage-3 D5 terrace scarp repairs strictly inside D5 (0 PRNG draws)."""
    z = np.array(z, copy=True)

    lower = 13.0 + np.clip((y + 230.0) / 80.0, 0.0, 4.5)
    upper = 20.0 + np.clip((y + 190.0) / 60.0, 0.0, 5.5)
    mid = lower + 0.46 * (upper - lower)

    # Analytical three-tier D5 profile:
    # 1. H16_Repair_D5_WestAndLowerMidScarps (X in [150, 184] m): clean D4->Lower lip and Lower->Mid scarp.
    # 2. H16_Repair_D5_MidScarpShift (X in [182, 212] m): broad flat Mid terrace, Mid->Upper shifted east to X=205.5..210.5 m.
    # 3. H16_Repair_D5_UpperBenchShift (X in [212, 235] m): flat Upper bench with foothill rise shifted east to X=232..238 m.
    west_rise = mix(z, lower, smooth(x, 150.0, 157.5))
    lower_to_mid = mix(west_rise, mid, smooth(x, 176.5, 183.5))
    mid_to_upper = mix(lower_to_mid, upper, smooth(x, 205.5, 210.5))
    # Tiny eastward crown on the Upper bench preserves monotonic y=0 profile while keeping all east lots flush;
    # shift the +1.6 m outer foothill rise east to X = 232..238 m (feathered smoothly to collar X >= 235 m).
    upper_bench = mid_to_upper + 0.005 * np.clip(x - 210.5, 0.0, 21.5) + 1.6 * smooth(x, 231.0, 237.5)

    # Blend each of the 3 localized zones cleanly inside Y in [-278, 158] m.
    wy_d5 = smooth(y, -278.5, -275.5) * (1.0 - smooth(y, 151.0, 158.0))
    # Zone 1: West & Lower->Mid scarps (X in [150, 184] m)
    m1 = (x >= 150.0) & (x <= 184.0) & (y >= -278.0) & (y <= 158.0)
    w1 = smooth(x, 150.0, 156.5) * (1.0 - smooth(x, 182.0, 184.5)) * wy_d5 * m1
    z = mix(z, lower_to_mid, w1)

    # Zone 2: Mid-Terrace scarp shift (X in [182, 212] m)
    m2 = (x >= 182.0) & (x <= 212.0) & (y >= -278.0) & (y <= 158.0)
    w2 = smooth(x, 181.5, 184.0) * (1.0 - smooth(x, 210.5, 212.5)) * wy_d5 * m2
    z = mix(z, mid_to_upper, w2)

    # Zone 3: Upper-Ridge outer bench shift (X in [212, 235] m)
    m3 = (x >= 212.0) & (x <= 235.0) & (y >= -278.0) & (y <= 158.0)
    w3 = smooth(x, 210.5, 212.5) * (1.0 - smooth(x, 232.0, 235.0)) * wy_d5 * m3
    z = mix(z, upper_bench, w3)

    # Smooth the south D5->D6 hillside margin (Y in [151, 158] m) along X so the
    # narrow band south of SM_Street_D5_Connections (Y > 153.6 m) avoids steep unclad scarps.
    south_strip = (x >= 150.0) & (x <= 234.0) & (y >= 151.0) & (y <= 158.0)
    ws = (
        smooth(x, 150.0, 153.0)
        * (1.0 - smooth(x, 231.0, 234.5))
        * smooth(y, 151.0, 153.5)
        * (1.0 - smooth(y, 157.5, 159.0))
        * south_strip
    )
    z = mix(z, gaussian_filter(z, (1.5, 6.0)), 0.92 * ws)

    # Guarantee H16 stays below all paved link grades after local terrace smoothing.
    paved_grade = np.isfinite(grade)
    z = np.where(paved_grade, np.minimum(z, grade - 0.05), z)
    return z


def _integrate_city_pass(z, *, original, x, y, cfg, city, bed, wet, vx, vy,
                         apply_d2_patches=False, apply_d5_patches=False):
    z = np.array(z, copy=True)
    wet, vx, vy, influence, harbor = port_fields(x, y, cfg, city, wet, vx, vy)
    paving, banks, grade = paving_fields(x, y, city)
    grade_routes(z, grade)
    if apply_d2_patches:
        z = _apply_d2_stage3_patches(z, x, y, wet, grade)
    if apply_d5_patches:
        z = _apply_d5_stage3_patches(z, x, y, grade)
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
    if apply_d5_patches:
        # Ensure H16 stays strictly below all 11 D5 ground links and leveled HUB_D5_02
        # on both quad diagonals even after adjacent lot pad feathering.
        d5_grade = np.full_like(x, np.inf)
        for link in city['Links']:
            if link['ownerId'] != 'D5':
                continue
            if link['kind'] == 'hub' and link['id'] == 'HUB_D5_02':
                cx_h, cy_h, h_h = np.asarray(link['centerCm']) / 100
                hx_h, hy_h = np.asarray(link['halfCm']) / 100
                area = (np.abs(x - cx_h) <= hx_h + 1.5) & (np.abs(y - cy_h) <= hy_h + 1.5)
                # Gentle N-S grade across HUB_D5_02 matching LNK_D5_MidTerraceHutong (19.18..19.62 m).
                hub_z = np.interp(y, [cy_h - hy_h, cy_h + hy_h], [19.18, 19.62])
                np.minimum(d5_grade, hub_z, out=d5_grade, where=area)
                continue
            if link['kind'] not in STREETS:
                continue
            pts = np.asarray(link['pointsCm']) / 100
            rad = link['widthCm'] / 200 + math.sqrt(0.5) + 1.0
            for a_pt, b_pt in zip(pts, pts[1:]):
                dx_l, dy_l, dz_l = b_pt - a_pt
                sl = near_field(x[0], y[:, 0], (a_pt + b_pt) / 2, math.hypot(dx_l, dy_l) / 2 + rad)
                u, v = x[sl] - a_pt[0], y[sl] - a_pt[1]
                t = np.clip((u * dx_l + v * dy_l) / (dx_l * dx_l + dy_l * dy_l), 0, 1)
                inside = np.hypot(u - t * dx_l, v - t * dy_l) <= rad
                np.minimum(d5_grade[sl], a_pt[2] + t * dz_l, out=d5_grade[sl], where=inside)
        paved_d5 = np.isfinite(d5_grade) & ~np.isfinite(foundations) & (wet < 0.25)
        z = np.where(paved_d5, np.minimum(z, d5_grade - 0.05), z)
    seat_pads(z, x, y, city, open_air=True)
    z = mix(original, z, smooth(np.minimum.reduce([x + 255, 235 - x, 280 - abs(y)]), 0, 4))
    # The outermost terrace is one vertex from the protected collar. Do not
    # let collar interpolation or adjacent boat-shed cuts bury a sill.
    np.copyto(z, foundations, where=np.isfinite(foundations))
    return z, vx, vy, influence, harbor, paving, banks, foundations


def _integrate_v0213(z, *, original, x, y, cfg, city, bed, wet, vx, vy):
    """Enforce port, route, foundation, landing, water, and perimeter city constraints."""
    z_ref, *_ = _integrate_city_pass(
        z, original=original, x=x, y=y, cfg=cfg, city=_d2_baseline_city(city),
        bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=False, apply_d5_patches=False,
    )
    z_d2, *_ = _integrate_city_pass(
        z, original=original, x=x, y=y, cfg=cfg, city=_v0212_city(city),
        bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=True, apply_d5_patches=False,
    )
    z_d5, vx, vy, influence, harbor, paving, banks, foundations = _integrate_city_pass(
        z, original=original, x=x, y=y, cfg=cfg, city=city,
        bed=bed, wet=wet, vx=vx, vy=vy, apply_d2_patches=True, apply_d5_patches=True,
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
    z_v0212 = np.where(d2_blend > 0.0, mix(z_ref, z_d2, d2_blend), z_ref)

    # Strictly clamp all v0.2.13 D5 scarp repairs & earthwork inside D5 (X in [150, 235) m, Y in [-278, 158] m)
    # so D1/D2/D3/D4/D6 and the protected outer collar have 0 H16 diff, while preserving HUB_D5_01 odd stalls.
    d5_inside = (x >= 150.0) & (x < 235.0) & (y >= -278.0) & (y <= 158.0)
    d5_blend = (
        smooth(x, 149.5, 154.0)
        * (1.0 - smooth(x, 232.0, 235.0))
        * smooth(y, -278.5, -275.5)
        * (1.0 - smooth(y, 156.5, 158.5))
        * d5_inside
    )
    protected_d5_hub = (
        smooth(x, 154.0, 156.0)
        * (1.0 - smooth(x, 170.0, 172.0))
        * smooth(y, -146.0, -144.0)
        * (1.0 - smooth(y, -122.0, -120.0))
    )
    d5_blend = d5_blend * (1.0 - protected_d5_hub)
    z_out = np.where(d5_blend > 0.0, mix(z_v0212, z_d5, d5_blend), z_v0212)
    # Keep D5 perimeter scarps inside SM_Street_D5_Connections Z cladding envelope [10.80, 26.83] m
    # and relax the unbuilt south transition margin (Y in [153, 158] m) without touching D1-D4/D6.
    south_margin = (x >= 150.0) & (x <= 234.0) & (y >= 153.0) & (y <= 158.0) & ~np.isfinite(foundations)
    for _ in range(30):
        z_avg = 0.25 * (
            np.roll(z_out, 1, 0) + np.roll(z_out, -1, 0) + np.roll(z_out, 1, 1) + np.roll(z_out, -1, 1)
        )
        z_out[south_margin] = z_avg[south_margin]
    d5_west_edge = (x == 150.0) & (y >= -278.0) & (y <= 158.0) & ~np.isfinite(foundations)
    d5_east_edge = (x == 234.0) & (y >= -278.0) & (y <= 158.0) & ~np.isfinite(foundations)
    z_out[d5_west_edge] = np.maximum(z_out[d5_west_edge], 10.81)
    z_out[d5_east_edge] = np.minimum(z_out[d5_east_edge], 26.81)
    np.copyto(z_out, foundations, where=np.isfinite(foundations))
    return z_out, vx, vy, influence, harbor, paving, banks


V0214_STAGE3_PATCH_BOUNDS = {
    'H16_Repair_D1_SouthToeAndHarborBeds': (-160, -82, 138, 158),
    'H16_Repair_D2_SouthSlopeCladAnd8ADryMask': (-78, 64, 138, 158),
    'H16_Repair_D3_EastRimAndGuildBench': (110, 148, -276, -148),
    'H16_Repair_D4_TeahouseCourtAndRidgeBench': (84, 148, -48, 152),
    'H16_Repair_D6_HeadlandBenches': (-168, 228, 164, 272),
}

_PRE_V0214_Z = {
    'BLD_D2_085': 407, 'BLD_D2_095': 381, 'BLD_D4_040': 905, 'BLD_D4_046': 1007,
    'BLD_D4_048': 984, 'BLD_D4_050': 1041, 'BLD_D6_002': 2239, 'BLD_D6_003': 2253,
    'BLD_D6_007': 2228, 'BLD_D6_008': 2440,
}


def _v0213_city(city):
    """Rebuild pre-expansion grade inputs without reading a previous bake."""
    additions = {row['id'] for row in V0214_CORRIDORS} | set(sj.SHIPYARD_ROADS) | sj.WHARF_ROADS
    lots = []
    for row in city['Lots']:
        key = row['id']
        if key.startswith('BLD_') and int(key[-3:]) > (53, 97, 36, 52, 110, 19)[int(key[5])-1]:
            continue
        if key in _PRE_V0214_Z:
            row = dict(row, centerCm=[*row['centerCm'][:2], _PRE_V0214_Z[key]])
        lots.append(row)
    return dict(city, Lots=lots, Links=[r for r in city['Links'] if r['id'] not in additions],
                Connectives=[r for r in city['Connectives'] if int(r['id'][-3:]) <= 84])


def _protected_routes(x, y, city):
    mask = np.zeros_like(x, bool)
    for link in city['Links']:
        if link['id'] in ('HUB_D1_01', 'HUB_D2_01', 'HUB_D3_01', 'HUB_D4_01', 'HUB_D5_01', 'HUB_D6_02'):
            cx, cy, _ = np.asarray(link['centerCm']) / 100
            hx, hy = np.asarray(link['halfCm']) / 100
            mask |= (abs(x-cx) <= hx) & (abs(y-cy) <= hy)
    # Fork curb, west loop, pier sail bench and shrine procession.
    mask |= (abs(x-96.5) <= 9) & (abs(y+63.8) <= 10)
    mask |= (x >= -58) & (x <= -39) & (y >= 231) & (y <= 262)
    for row in city['Scenes'] + city['Stalls']:
        if row['id'] in PROTECTED_ALL:
            cx, cy, _ = np.rint(np.asarray(row['centerCm'])/100)
            mask[near_field(x[0], y[:, 0], (cx, cy), 2)] = True
    return mask


def _apply_v0214_stage3_patches(z, x, y, grade, fixed):
    """Bench the built side of each retaining line, feathering into native rock."""
    for name, (west, east, north, south) in V0214_STAGE3_PATCH_BOUNDS.items():
        sl = np.s_[north+504:south+505, west+504:east+505]
        u, v, h = x[sl], y[sl], z[sl]
        edge = np.minimum.reduce([u-west, east-u, v-north, south-v])
        weight = smooth(edge, 0, 3) * ~fixed[sl]
        target = gaussian_filter(h, 2.0)
        if name.startswith(('H16_Repair_D1_', 'H16_Repair_D2_')):
            # Hold a shallow toe from the last built row to the ashlar.
            target = mix(h[:1] + .07*(v-north), target, smooth(v, 146, 151))
        elif name.startswith(('H16_Repair_D3_', 'H16_Repair_D4_')):
            rim = h[:, -15:-14] + .14*(u-134)
            target = mix(target, rim, smooth(u, 134, 139)*(1-smooth(u, 143, 147)))

        else:
            # Only dress the D6 walk shoulders. Preserve the seaward rock below.
            weight *= 1 - smooth(distance_transform_edt(~np.isfinite(grade[sl])), 1, 6)
        target = np.minimum(target, grade[sl] - .05)
        if name.startswith('H16_Repair_D4_'):
            # Replace the flat hub constraint between the protected western
            # strip and the raised door. Each metre rises at most 16 cm.
            approach = (v >= -44) & (v <= -12) & (u >= 91) & (u <= 97)
            west_edge = h[:, 91-west:92-west]
            ramp = mix(west_edge, 7.98, (u-91)/6)
            # Return to the protected 032 pitch and the north shop plinths.
            blend = smooth(v, -31, -29) * (1-smooth(v, -16, -12))
            target = np.where(approach, mix(h, ramp, blend), target)
        if name.startswith('H16_Repair_D6_'):
            # Two shoulders along East Ridge Village serve four reseated
            # lots. Let the street builder ride the higher finished bench.
            for cx, cy, seat in ((20, 195, 22.90), (67, 201, 23.48)):
                falloff = smooth(np.hypot(u-cx, v-cy), 3, 12)
                target = np.maximum(target, mix(seat, target, falloff))
        # A dry toe beside the harbor must not pick up a submerged neighbour.
        h[:] = np.where(weight > 0, mix(h, np.maximum(.01, target), weight), h)


D3_BANKS = {
    'H16_Repair_D3_EastCliff': (142, 150, -270, -150),
    'H16_Repair_D3_WestBank': (-78, -64, -250, -205),
}


def _dress_d3_banks(z, x, y, fixed):
    """Relax each bank between fixed rim samples and the embedded soles."""
    for west, east, north, south in D3_BANKS.values():
        rows, cols = np.nonzero((x >= west) & (x <= east) & (y >= north) & (y <= south))
        if not rows.size:
            continue
        region = np.s_[rows.min():rows.max()+1, cols.min():cols.max()+1]
        bank = z[region]
        core = bank[1:-1, 1:-1]
        free = ~fixed[region][1:-1, 1:-1]
        if west == 142:
            # H16_Repair_D3_EastCliff: hold the dressed wall face clear
            # of soil, including the triangles spanning the end piers.
            for centre, sill in ((-242, 870), (-206, 925), (-174, 910)):
                seat = ((x[region][1:-1, 1:-1] <= 144) &
                        (abs(y[region][1:-1, 1:-1] - centre) <= 6) & free)
                # The approach is lower at the street mouths. Ease up
                # from its fixed edge rather than leaving a vertical lip.
                rise = .64 * (x[region][1:-1, 1:-1] - west)
                ramp = bank[1:-1, :1] + rise
                core[seat] = np.minimum((sill - 3) / 100, ramp[seat])
                free[seat] = False
        else:
            # Extend the upper porter landing to the cut edge of 037.
            # Its unloading strip and 2 m aisle must share one grade.
            landing = ((x[region][1:-1, 1:-1] >= -66) &
                       (abs(y[region][1:-1, 1:-1] + 214) <= 2) & free)
            core[landing] = np.where(x[region][1:-1, 1:-1][landing] == -66, 3.24, 3.66)
            free[landing] = False
            # Cut back the uphill toe beneath 038's stair apron without
            # notching the flanking bank at y=-239 in front of ENV_WestBank_SnowSlope.
            toe = ((abs(y[region][1:-1, 1:-1] + 236) <= 2) &
                   (x[region][1:-1, 1:-1] >= -66) & free)
            core[toe] = np.where(x[region][1:-1, 1:-1][toe] == -66, 3.12, 3.52)
            free[toe] = False
        # Harmonic infill keeps the end heights and removes the abrupt
        # shoulder without smearing any samples onto the dock or D5.
        for _ in range(48):
            mean = (bank[:-2, 1:-1] + bank[2:, 1:-1] +
                    bank[1:-1, :-2] + bank[1:-1, 2:]) * .25
            np.copyto(core, mean, where=free)


def _dress_d5_orchard(z, x, y, rows, protected):
    """Cut seats into the dressed banks for the orchard stair and the gate return."""
    def lower(row, extent, ceiling):
        west, east, north, south = extent
        area = np.s_[y[:, 0].searchsorted(north):y[:, 0].searchsorted(south+1),
                     x[0].searchsorted(west):x[0].searchsorted(east+1)]
        u, v = x[area], y[area]
        limit = (row['centerCm'][2] + ceiling(u, v))/100
        np.minimum(z[area], limit, out=z[area], where=~protected[area])

    for row in rows:
        if row['id'] == 'CONN_D5_082':
            # Through the whole 7.8 m wall. Leave seven centimetres under
            # the sill for mortar and carry the cut into the garden behind.
            # Return to the high bench below 090 without touching its pad.
            def gate(u, v):
                east = np.maximum(u-211, 0)*114
                fore = np.maximum(88-v, 0)*(36+10*np.maximum(u-208, 0))
                rear = np.maximum(v-94, 0)*62
                corner = np.clip(v-91, 0, 3)*np.maximum(u-208, 0)*30
                return -7 + east + fore + rear + corner

            lower(row, (205, 213, 86, 99), gate)
        elif row['id'] == 'CONN_D5_118':
            # The shrine has a 20 cm buried shoe. Hold the low kerb with
            # the planter and flask and step back into the high side.
            lower(row, (180, 183, 80, 83), lambda u, v: -27)
        elif row['id'] == 'CONN_D5_084':
            # Uncover the two eastern newels. Keep the seated tea table
            # and the upper tread heights while setting back the bank.
            def overlook(u, v):
                return -8 + 94*np.maximum(0, u-185) + 52*np.maximum(0, v-147)

            lower(row, (176, 187, 145, 152), overlook)


def _dress_d6_crest(z, x, y, lots, protected):
    """Fit the four shrine-cross foundations and the two lower stone aprons."""
    if not lots:
        return
    # Fixed rim above the offerings, west of the cart and inside the crest kerb.
    region = np.s_[y[:, 0].searchsorted(226):y[:, 0].searchsorted(254),
                   x[0].searchsorted(105):x[0].searchsorted(141)]
    bed = z[region]
    u, v = x[region], y[region]
    fixed = protected[region].copy()
    # Leave the cairn, retained crown, east return and shrine route in place.
    fixed |= ((abs(u-121) <= 1) | (abs(u-136) <= 1)) & (abs(v-232) <= 1)
    fixed |= (u >= 138) & (v >= 251)
    fixed |= (u <= 112) & (v == 252)  # west kerb below the tea landing
    # Retain the low side of the last riser beyond the eastern cairn.
    fixed |= (u >= 120) & (u <= 121) & (v >= 234) & (v <= 235)
    fixed |= abs(u - (118 + np.maximum(v-232, 0)*6/22)) < .9
    for lot in lots:
        sl, _, cells = lot_field(u, v, lot)
        np.copyto(bed[sl], (lot['centerCm'][2]-2)/100, where=cells)
        fixed[sl] |= cells
    for lot in lots:
        if lot['streetLinkId'] != 'LNK_D6_SouthHeadlandCrestWalk':
            continue
        # The first tread drops 15 cm. Leave another 4 cm for the joint
        # and continue downhill under the flags, clear of either diagonal.
        cx, _, sill = np.asarray(lot['centerCm'])/100
        if lot['id'] == 'BLD_D6_037':
            # The eastern tray ledge stays at sill height round its
            # corner, allowing a gradual return to the headland bank.
            corner = (u == 136) & (v == 250) & ~fixed
            np.copyto(bed, sill-.02, where=corner)
            fixed |= corner
        toe = (v >= 250) & (v <= 251) & (abs(u-round(cx)) <= 2) & ~fixed
        np.copyto(bed, sill-.19-.085*(v-250), where=toe)
        fixed |= toe
    core = bed[1:-1, 1:-1]
    free = ~fixed[1:-1, 1:-1]
    for _ in range(72):
        mean = (bed[1:-1, :-2] + bed[1:-1, 2:] +
                bed[:-2, 1:-1] + bed[2:, 1:-1]) * .25
        np.copyto(core, mean, where=free)
def _east_rim_bench(lot):
    """Seat the two uphill entries through the apron and the first 44 cm of flags."""
    if lot['id'] not in ('BLD_D3_060', 'BLD_D3_063'):
        return lot
    # Add 96 cm on the street side only. The local front is negative Y.
    cx, cy, z = lot['centerCm']
    angle = math.radians(lot['yawDeg'])
    w, d = lot['footprintCm'][2]
    return dict(lot, centerCm=[cx+48*math.sin(angle), cy-48*math.cos(angle), z],
                footprintCm=[[-w, -d-48], [w, -d-48], [w, d+48], [-w, d+48]])


def _quay_paving(x, y, city):
    """Earlier ribbons and fitted cross alleys, before the shipyard lanes."""
    streets = [r for r in city['Links'] if r['id'] not in sj.SHIPYARD_ROADS]
    paving, banks, grade = paving_fields(x, y, dict(city, Links=streets))
    additions = {r['id'] for r in V0214_CORRIDORS}
    new_links = [r for r in streets if r['id'] in additions and r['kind'] in STREETS]
    fitted = [dict(r, pointsCm=WEST_RIBBONS.get(r['id'], r['pointsCm'])) for r in new_links]
    flags, _, ribbon = paving_fields(x, y, dict(Links=fitted), ribbons_only=True)
    return paving | flags, banks, np.minimum(grade, ribbon), ribbon


def shoreline_seed_mask(city, height):
    """Reconstruct the issued order of candidate banks for seeded sampling."""
    y, x = np.indices(height.shape, dtype=float) - 504
    lots = [r for r in city['Lots'] if r['id'] not in sj.SHIPYARD_LOTS and r['id'] not in sj.WHARF_LOTS]
    links = [r for r in city['Links'] if r['id'] not in sj.WHARF_ROADS]
    arcades = [r for r in city['Connectives'] if r['id'] not in sj.WHARF_BAYS]
    paving, banks, _, _ = _quay_paving(x, y, dict(city, Lots=lots, Links=links, Connectives=arcades))
    return paving | (banks & (height > 32768))


def _seat_wharf_lanes(out, paving, x, y, shops, lanes, protected, foundations, original):
    """Bed the new floors and cut high spots in the lengths of running pavement.

    The pier-end masonry and the bridge approach carry their own beds.
    Where skirts share a landscape vertex the lower threshold must win.
    """
    flags, _, grade = paving_fields(x, y, dict(Links=lanes), ribbons_only=True)
    paving |= flags
    # The alley end caps overlap the existing stone of the bridge apron
    # and the stock at the fish stall east of the shipwrights' crossing.
    # Preserve all four samples of the occupied ground cells.
    landing = (abs(x + 124) <= 4) & (y <= -48) & (y >= -52)
    fish_stall = (x >= -118) & (x <= -114) & (y >= -198) & (y <= -194)
    np.minimum(out, grade - .04, out=out,
               where=flags & ~protected & ~landing & ~fish_stall & (out > 0) & ~np.isfinite(foundations))
    for lot in shops:
        sl, distance, cells = lot_field(x, y, lot)
        # A negative local relief edit may lower dry land below sea level.
        # Check the surveyed shore, then restore the standing pad as usual.
        if not cells.any() or (cells & ((original[sl] <= 0) | protected[sl])).any():
            raise ValueError(f"{lot['id']}: missing dry wharf foundation")
        paving[sl] |= distance <= 2
        np.minimum(foundations[sl], (lot['centerCm'][2] - 2)/100, out=foundations[sl], where=cells)
        np.copyto(out[sl], foundations[sl], where=cells)


def _integrate_city_terrain(z, *, original, x, y, cfg, city, bed, wet, vx, vy):
    # Preserve the original terrace and quay relaxation, including its
    # weighting beyond the district boundary. Seat infill after that pass.
    shops = [r for r in city['Lots'] if r['id'] in sj.WHARF_LOTS]
    lanes = [r for r in city['Links'] if r['id'] in sj.WHARF_ROADS]
    city = dict(city, Lots=[r for r in city['Lots'] if r['id'] not in sj.WHARF_LOTS],
                Links=[r for r in city['Links'] if r['id'] not in sj.WHARF_ROADS])
    legacy = _v0213_city(city)
    out, vx, vy, influence, harbor, _, _ = _integrate_v0213(
        z, original=original, x=x, y=y, cfg=cfg, city=legacy, bed=bed, wet=wet, vx=vx, vy=vy)
    # Grade the earlier quays before seating the two lanes between them.
    # Their round end caps overlap the bridge landing and the tally alley.
    yard = [r for r in city['Links'] if r['id'] in sj.SHIPYARD_ROADS]
    paving, banks, grade, ribbon = _quay_paving(x, y, city)
    protected = _protected_routes(x, y, city)
    # Additive street ribbons and exact pad seats are independent of the five
    # slope treatments. Never let their 10/22 m feather reach historic routes.
    new = np.isfinite(ribbon) & ~protected
    out[new] = grade[new] - .05
    if yard:
        # The flags carry their own masonry bed. Cut only high spots inside
        # the workyard and leave the existing approaches and bank at grade.
        flags, _, seat = paving_fields(x, y, dict(Links=yard), ribbons_only=True)
        paving |= flags
        apron = (x >= -139) & (x <= -105) & (y >= 9) & (y <= 60)
        np.minimum(out, seat - .04, out=out, where=apron & flags & ~protected & ~np.isfinite(grade))
    # Carry 085's lower seat across its approach to the opposite kerb.
    approach = (y >= -96) & (y <= -91) & (x >= 13) & (x <= 38)
    ceiling = np.array([warehouse_approach(u*100)-6 for u in x[approach]])/100
    out[approach] = np.minimum(out[approach], ceiling)
    # The opposite 095 approach needs fill beneath its raised stone apron.
    produce = (x >= 37) & (x <= 42) & (y >= 99) & (y <= 107)
    out[produce] = np.maximum(out[produce], 4.33)
    # Fit the new benches after the original shoulder treatment. Including
    # their flat pads in the old relaxation would move the cairn bedding.
    crest = [r for r in city['Lots'] if r['design'] in sj.CREST_HOUSES]
    # Keep the pre-seat samples where the cartway reaches the customs boundary.
    # The 2.8 m weathering filter sees beyond the edge of the district. Its
    # northern side must still see the former grade, including the old paving.
    cartway = []
    for lot in city['Lots']:
        if lot['id'] in ('BLD_D2_102', 'BLD_D2_103', 'BLD_D2_104'):
            sl, _, cells = lot_field(x, y, lot)
            if np.any(y[sl][cells] <= -143):
                raise ValueError(f"{lot['id']}: footing beyond the cartway")
            cartway.append((sl, cells, out[sl][cells]))
    # The east bank takes its reference height from x=134 m. Feeding the
    # new paper shop into that pass would lift the entire wall behind it.
    # Preserve the surveyed bank, then cut only cells bearing these floors.
    # Keep the six workshop pads separate too. The foothill paths,
    # older seats and city grades must remain independent of their order.
    infill = EAST_RIM_IDS | COURT_IDS
    built = [row for row in city['Lots'] if row['id'] not in infill and row['design'] not in sj.CREST_HOUSES]
    foundations = seat_pads(out.copy(), x, y, dict(city, Lots=built))
    pads = np.isfinite(foundations)
    np.copyto(out, foundations, where=pads)
    _apply_v0214_stage3_patches(out, x, y, grade, protected | pads | (out <= 0))
    fixed = protected | pads | np.isfinite(grade)
    _dress_d3_banks(out, x, y, fixed)
    for row in city['Lots']:
        if row['id'] not in EAST_RIM_IDS:
            continue
        sl, _, cells = lot_field(x, y, _east_rim_bench(row))
        inside = (x[sl] >= 101) & (x[sl] <= 134) & (y[sl] >= -231) & (y[sl] <= -178)
        if not cells.any() or (cells & (~inside | fixed[sl])).any():
            raise ValueError(f"{row['id']}: east rim foundation outside its bench or on an existing seat")
        out[sl][cells] = (row['centerCm'][2] - 2) / 100
        fixed[sl][cells] = True
    for row in city['Lots']:
        if row['id'] not in COURT_IDS:
            continue
        sl, _, cells = lot_field(x, y, row)
        inside = (x[sl] >= 89) & (x[sl] <= 130) & (y[sl] >= -141) & (y[sl] <= -96)
        if not cells.any() or (cells & (~inside | fixed[sl])).any():
            raise ValueError(f"{row['id']}: makers' court overlaps a path, pad or bench edge")
        out[sl][cells] = (row['centerCm'][2] - 2) / 100
        fixed[sl][cells] = True
    _dress_d6_crest(out, x, y, crest, protected | pads)
    _dress_d5_orchard(out, x, y, city['Connectives'], protected | pads | (out <= 0))
    # Cut the receiving arcade and narrow gate shoes below their flags.
    # Keep the customs yard axis and all existing floor seats intact.
    for row in city['Connectives']:
        if row['id'] in ('CONN_D3_109', 'CONN_D3_110', 'CONN_D3_111'):
            cx, cy, level = row['centerCm']
            w, d = (260, 420) if row['id'] == 'CONN_D3_109' else (58, 270)
            shoe = (abs(x*100-cx) < w+100) & (abs(y*100-cy) < d+100)
            np.minimum(out, (level-6)/100, out=out, where=shoe & ~protected & ~pads)
    # Like the standing floors, each offshore shoe needs its own bearing
    # even outside the slope envelopes. Round up to keep both diagonals
    # embedded at the four corners of the 76 cm foot, never across a slip.
    for lot in city['Lots']:
        if lot['kind'] != 'OpenAir' or not lot['id'].startswith('OA_D1_'):
            continue
        design = int(lot['design'][-2:])
        bed_cm = {1: -244, 2: -198, 3: -135}[design]
        seat = math.ceil(bed_cm * 1.28) / 128
        for u in np.linspace(-268, 268, design+2):
            for v in (-193, 193):
                px, py, _ = sj.transform_cm((u, v, 0), lot['centerCm'], lot['yawDeg'])
                sl = near_field(x[0], y[:, 0], (px/100, py/100), 2)
                foot = (abs(x[sl]*100-px) < 138) & (abs(y[sl]*100-py) < 138)
                np.maximum(out[sl], seat, out=out[sl], where=foot)
    before_wharf = None
    if shops or lanes:
        # Keep a clean shoulder for both weathering kernels. Include the
        # eleven-vertex Gaussian support beyond the east and north edges.
        window = np.s_[504-300:504+181, 504-190:504-58]
        before_wharf = (window, out[window].copy(), protected[window])
        _seat_wharf_lanes(out, paving, x, y, shops, lanes, protected, foundations, original)
    return out, vx, vy, influence, harbor, paving, banks, cartway, before_wharf


def _derive_terrain_outputs(*, x, y, z, vx, vy, influence, harbor, paving, banks, cfg, districts, city, noise,
                            cartway=(), before_wharf=None):
    """Quantize H16 and derive all 14 terrain, flow, shelter, and contact maps."""
    heights = np.rint(cfg['u16ZeroElevation'] + z * cfg['u16UnitsPerMeter'])
    if not np.all((heights >= 0) & (heights <= 65535)):
        raise ValueError('Landscape outside UE uint16 elevation range')
    masks = {f'Mask_{name}': mask for name, mask in zip(LAYERS, district_masks(x, y, districts), strict=True)}
    slope = np.hypot(*np.gradient(z))
    hollow = gaussian_filter(z, 2.8) - z
    if cartway:
        before = z.copy()
        for sl, cells, samples in cartway:
            before[sl][cells] = samples
        north = y < -143
        hollow[north] = (gaussian_filter(before, 2.8) - before)[north]
    if before_wharf is not None:
        window, earlier, protected = before_wharf
        u, v = x[window], y[window]
        keep = protected | (u >= -81) | (u < -168) | (v < -278) | (v > 158)
        # Discard the window's filter border. It lies beyond all modified
        # cells and must retain the original full-landscape samples.
        keep[:12] = keep[-12:] = False
        keep[:, :12] = keep[:, -12:] = False
        np.copyto(hollow[window], gaussian_filter(earlier, 2.8) - earlier, where=keep)
        np.copyto(slope[window], np.hypot(*np.gradient(earlier)), where=keep)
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
    z, vx, vy, influence, harbor, paving, banks, cartway, before_wharf = _integrate_city_terrain(
        z, original=original, x=x, y=y, cfg=cfg, city=city, bed=bed, wet=wet, vx=vx, vy=vy
    )
    return _derive_terrain_outputs(
        x=x, y=y, z=z, vx=vx, vy=vy, influence=influence, harbor=harbor, paving=paving, banks=banks,
        cfg=cfg, districts=districts, city=city, noise=noise, cartway=cartway, before_wharf=before_wharf,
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
