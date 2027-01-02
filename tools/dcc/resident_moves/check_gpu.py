"""The graphics card part of check.py: poses a figure, looks at its layers from every side and measures how deep things lie in it.

Orthographic pictures of SIZE x SIZE pixels, PIXEL metres each. A view is (degrees round the person, degrees above level), as in render.py.
"""
import moderngl
import numpy as np

PIXEL, SIZE = .00175, 1216                                 # metres, pixels: a square of 2.13 m
RANGE = 6.                                                 # metres of depth in a picture
VIEWS = tuple((a, e) for e in (8., 35.) for a in range(0, 360, 45))
EDGE = 5                                                   # pixels: nearer to the edge of a cloth nothing counts (9 mm, as in check_seen)
MOST = 400000                                              # pixels that one picture may report, as in JUDGE
GAP = .001                                                 # metres above a seat, as in settle.py
SKIM, WHOLE = .012, .09                                    # metres in front of the cloth: surely, together with that (check_seen)
SOFT, OUTER, COVER, GONE, SOLID, SHEET = 1, 2, 4, 8, 16, 32          # what a triangle is

SKIN = '''#version 460
layout(local_size_x=128) in;
layout(std430, binding=0) readonly buffer A { vec4 rest[]; };
layout(std430, binding=1) readonly buffer B { uint ids[]; };                          // eight a point
layout(std430, binding=2) readonly buffer C { float w[]; };
layout(std430, binding=3) readonly buffer D { vec4 rows[]; };
layout(std430, binding=4) writeonly buffer E { vec4 p[]; };
uniform uint count; uniform vec4 top; uniform vec2 span;
void main(){ uint i = gl_GlobalInvocationID.x; if(i >= count) return;
 vec4 q = vec4(rest[i].xyz, 1.); vec3 o = vec3(0.);
 for(uint k = i * 8u; k < i * 8u + 8u; k++) if(w[k] > 0.){ uint j = ids[k] * 3u; o += w[k] * vec3(dot(rows[j], q), dot(rows[j + 1u], q), dot(rows[j + 2u], q)); }
 float z = o.z; if(rest[i].w > .5 && top.w > .5 && z < top.z && abs(o.x - top.x) <= span.x && abs(o.y - top.y) <= span.y) o.z = top.z - .0008 * (1. - exp((z - top.z) / .06));      // SEAT in aside.py: what hung deeper stays lower

 p[i] = vec4(o, z); }'''                                    # the last number is the height before settle.py raised the point

STEPPED = '''uniform vec4 top; uniform vec2 span;
vec3 stepped(vec3 p, float go, vec3 eye){                  // aside.py has the same for Unreal. eye: towards the camera
 vec3 way = -eye; if(top.w > .5 && go > 0.){ way += vec3(lessThan(abs(way), vec3(1e-5))) * 1e-5; vec3 at = p - top.xyz;
  vec2 one = (-span - at.xy) / way.xy, two = (span - at.xy) / way.xy; float z = -at.z / way.z;
  float enter = max(max(min(one.x, two.x), min(one.y, two.y)), at.z > 0. ? (way.z < 0. ? z : 1e6) : -1e6);
  float leave = min(min(max(one.x, two.x), max(one.y, two.y)), at.z <= 0. && way.z > 0. ? z : 1e6);
  if(enter < leave && leave > 0.) go = min(go, max(enter, 0.) * (1. - exp(-go / .06))); }
 return p + way * go; }
'''

VERTEX = '''#version 460
''' + STEPPED + '''in vec4 p; in float u; uniform mat4 m; uniform vec3 eye; void main(){ gl_Position = m * vec4(stepped(p.xyz, u, eye), 1.); }'''       # u: under.py

FRONT = '''#version 460
layout(std430, binding=5) readonly buffer F { uint kind[]; };
layout(location=0) out uint o;
void main(){ if((kind[gl_PrimitiveID] & 8u) != 0u) discard; o = uint(gl_PrimitiveID) + 1u; }'''

# In front only the outer side of a layer counts. Who sees the inner side looks up a hem or into a sleeve.
BEHIND = '''#version 460
layout(std430, binding=5) readonly buffer F { uint kind[]; };
layout(std430, binding=6) readonly buffer G { uint layer[]; };
layout(std430, binding=7) readonly buffer H { uint over[]; };
layout(std430, binding=8) readonly buffer I { uint which[]; };
uniform usampler2D front; uniform sampler2D deep; uniform uint layers;
layout(location=0) out uint o;
void main(){ ivec2 at = ivec2(gl_FragCoord.xy); uint f = texelFetch(front, at, 0).x; if(f == 0u) discard;
 uint t = which[gl_PrimitiveID]; if((kind[t] & 8u) != 0u) discard;
 if((kind[f - 1u] & 3u) != 2u || over[layer[t] * layers + layer[f - 1u]] == 0u) discard;
 if(gl_FragCoord.z <= texelFetch(deep, at, 0).x) discard;
 o = t + 1u; }'''

PEEL = '''#version 460
uniform sampler2D deep; layout(location=0) out uint o;
layout(std430, binding=5) readonly buffer F { uint kind[]; };
void main(){ if((kind[gl_PrimitiveID] & 9u) != 0u) discard; if(gl_FragCoord.z <= texelFetch(deep, ivec2(gl_FragCoord.xy), 0).x + 1e-6) discard;
 o = (uint(gl_PrimitiveID) + 1u) * 2u + (gl_FrontFacing ? 1u : 0u); }'''

JUDGE = '''#version 460
#define HITS 400000u
layout(local_size_x=16, local_size_y=16) in;
layout(std430, binding=5) readonly buffer F { uint kind[]; };
layout(std430, binding=6) readonly buffer G { uint layer[]; };
layout(std430, binding=7) readonly buffer H { uint over[]; };
layout(std430, binding=15) readonly buffer P { float back_by[]; };  // under.py: metres back per triangle
layout(std430, binding=9) buffer J { uint many; uint sure; uvec2 none; uvec4 hits[]; };
uniform usampler2D front; uniform sampler2D deep; uniform usampler2D back; uniform sampler2D far;
uniform uint layers; uniform float range; uniform float skim; uniform float whole; uniform int edge;
bool inside(ivec2 q, uint b, float z){
 uint f = texelFetch(front, q, 0).x; if(f == 0u) return false;
 uint c = texelFetch(back, q, 0).x;                         // between two panels is an edge as well, but cloth goes on under what covers it
 if(c != 0u){ uint l = layer[c - 1u]; return l == b || over[l * layers + b] != 0u; }
 uint l = layer[f - 1u]; if(l == b) return true;
 if(over[b * layers + l] != 0u) return false;               // the same inner thing with no cloth behind it: past the edge
 return texelFetch(deep, q, 0).x < z + .004 / range; }      // something else stands before the cloth: no telling
void main(){ ivec2 at = ivec2(gl_GlobalInvocationID.xy); uint c = texelFetch(back, at, 0).x, r = 0u;
 if(c != 0u){ float z = texelFetch(far, at, 0).x, gap = (z - texelFetch(deep, at, 0).x) * range; uint b = layer[c - 1u];
  gap += back_by[texelFetch(front, at, 0).x - 1u] - back_by[c - 1u];   // as deep as the cloth really lies
  if(gap < whole){ r = gap < skim ? 2u : 1u;
   for(int k = 0; k < 16 && r != 0u; k++){ float a = 6.2831853 * float(k) / 16.; if(!inside(at + ivec2(round(float(edge) * vec2(cos(a), sin(a)))), b, z)) r = 0u; }
   for(int k = 0; k < 8 && r != 0u; k++){ float a = 6.2831853 * float(k) / 8.; if(!inside(at + ivec2(round(.5 * float(edge) * vec2(cos(a), sin(a)))), b, z)) r = 0u; } } }
 if(r == 2u) atomicAdd(sure, 1u);
 if(r != 0u){ uint k = atomicAdd(many, 1u); if(k < HITS) hits[k] = uvec4(uint(at.x) | uint(at.y) << 12 | (r - 1u) << 24, texelFetch(front, at, 0).x - 1u, c - 1u, floatBitsToUint(texelFetch(deep, at, 0).x)); } }'''

# For every asked point: how far to the nearest solid and whether inside (winding number), and the nearest outer cloth and on which side.
DEPTH = '''#version 460
layout(local_size_x=64) in;
struct Ask { uvec4 tri; vec4 at; };                        // tri: three points and the bits it is measured against. at: shares and the index of the group
layout(std430, binding=4) readonly buffer E { vec4 p[]; };
layout(std430, binding=10) readonly buffer K { Ask ask[]; };
layout(std430, binding=11) readonly buffer L { uvec4 goal[]; };      // three points, bits: 0..15 what it belongs to, 16 solid, 17 sheet, 18.. unused
layout(std430, binding=12) writeonly buffer M { vec4 found[]; };     // winding, distance to solid, signed distance to sheet, unused
layout(std430, binding=13) writeonly buffer N { ivec4 near[]; };     // nearest solid, nearest sheet
struct Lot { vec4 low; vec4 high; uvec4 span; };            // the box round a run of surfaces, and the run: from, to
layout(std430, binding=14) readonly buffer O { Lot lots[]; };
uniform uint first; uniform uint count; uniform uint many;
vec3 closest(vec3 q, vec3 a, vec3 b, vec3 c){
 vec3 ab = b - a, ac = c - a, ap = q - a; float d1 = dot(ab, ap), d2 = dot(ac, ap); if(d1 <= 0. && d2 <= 0.) return a;
 vec3 bp = q - b; float d3 = dot(ab, bp), d4 = dot(ac, bp); if(d3 >= 0. && d4 <= d3) return b;
 float vc = d1 * d4 - d3 * d2; if(vc <= 0. && d1 >= 0. && d3 <= 0.) return a + d1 / (d1 - d3) * ab;
 vec3 cp = q - c; float d5 = dot(ab, cp), d6 = dot(ac, cp); if(d6 >= 0. && d5 <= d6) return c;
 float vb = d5 * d2 - d1 * d6; if(vb <= 0. && d2 >= 0. && d6 <= 0.) return a + d2 / (d2 - d6) * ac;
 float va = d3 * d6 - d5 * d4; if(va <= 0. && d4 - d3 >= 0. && d5 - d6 >= 0.) return b + (d4 - d3) / ((d4 - d3) + (d5 - d6)) * (c - b);
 float s = 1. / (va + vb + vc); return a + ab * vb * s + ac * vc * s; }
void main(){ uint i = first + gl_GlobalInvocationID.x; if(i >= count) return;
 Ask k = ask[i]; vec3 q = k.at.x * p[k.tri.x].xyz + k.at.y * p[k.tri.y].xyz + k.at.z * p[k.tri.z].xyz; uint want = k.tri.w;
 float wind = 0., ds = 1e9, dc = 1e9, side = 0.; int ns = -1, nc = -1;
 for(uint l = 0u; l < many; l++){                          // outside its box nothing can be inside a surface. Bit 18 asks for distances all the same
  if((want & 0x40000u) == 0u && (any(lessThan(q, lots[l].low.xyz)) || any(greaterThan(q, lots[l].high.xyz)))) continue;
  if((goal[lots[l].span.x].w & want & 0xffffu) == 0u) continue;
 for(uint t = lots[l].span.x; t < lots[l].span.y; t++){ uvec4 g = goal[t];
  if((g.w & 0x20000u) != 0u && (want & 0x20000u) == 0u) continue;
  vec3 a = p[g.x].xyz, b = p[g.y].xyz, c = p[g.z].xyz; vec3 v = q - closest(q, a, b, c); float d = dot(v, v);
  if((g.w & 0x10000u) != 0u){ if(d < ds){ ds = d; ns = int(t); }
   vec3 x = a - q, y = b - q, z = c - q; float lx = length(x), ly = length(y), lz = length(z);
   wind += 2. * atan(dot(x, cross(y, z)), lx * ly * lz + dot(x, y) * lz + dot(y, z) * lx + dot(z, x) * ly); }
  if((g.w & 0x20000u) != 0u && d <= dc + 1e-9){ vec3 n = cross(b - a, c - a); float s = dot(v, n) / max(length(n) * sqrt(max(d, 1e-20)), 1e-20);
   if(d < dc - 1e-9 || abs(s) > abs(side)){ side = s; dc = min(d, dc); nc = int(t); } } } }
 found[i] = vec4(wind / 12.5663706, sqrt(ds), sqrt(dc), side); near[i] = ivec4(ns, nc, 0, 0); }'''

SHOW_V = '''#version 460
''' + STEPPED + '''in vec4 p; in vec3 c; in float u; uniform mat4 m; uniform vec3 eye; out vec3 vc; out vec3 vp; void main(){ gl_Position = m * vec4(stepped(p.xyz, u, eye), 1.); vc = c; vp = p.xyz; }'''
SHOW_F = '''#version 460
layout(std430, binding=5) readonly buffer F { uint kind[]; };
in vec3 vc; in vec3 vp; out vec4 f; uniform vec3 eye;
void main(){ if((kind[gl_PrimitiveID] & 8u) != 0u) discard; vec3 n = normalize(cross(dFdx(vp), dFdy(vp))); if(dot(n, eye) < 0.) n = -n;
 float key = max(0., dot(n, normalize(eye + vec3(.35, 0., .75)))); f = vec4(pow(vc, vec3(.7)) * (.35 + .25 * n.z + .7 * key), 1.); }'''


def camera(view, middle, half=None):
    """(matrix, right, up, towards the eye) of a view."""
    half = half or .5 * SIZE * PIXEL
    q, e = np.radians(view[0]), np.radians(view[1])
    eye = np.array([np.sin(q) * np.cos(e), -np.cos(q) * np.cos(e), np.sin(e)])
    right = np.array([np.cos(q), np.sin(q), 0.])
    top = np.cross(eye, right)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = right / half, top / half, -eye * 2. / RANGE
    m[:3, 3] = -m[:3, :3] @ np.asarray(middle, 'd')
    return m, right, top, eye


class Card:
    """One context and its programs, shared by every figure of a process."""
    _one = None

    @classmethod
    def get(cls):
        cls._one = cls._one or cls()
        return cls._one

    def __init__(self):
        self.gl = gl = moderngl.create_standalone_context(require=460)
        gl.enable(moderngl.DEPTH_TEST)
        self.skin, self.judge, self.depth = (gl.compute_shader(s) for s in (SKIN, JUDGE, DEPTH))
        self.front, self.behind, self.peel = (gl.program(vertex_shader=VERTEX, fragment_shader=f) for f in (FRONT, BEHIND, PEEL))
        self.show = gl.program(vertex_shader=SHOW_V, fragment_shader=SHOW_F)
        self.boards = {}
        self.tally = gl.buffer(reserve=16 + 16 * MOST)

    def board(self, name, size=SIZE):
        """(framebuffer, picture of triangle numbers, picture of depth)."""
        if (name, size) not in self.boards:
            ids = self.gl.texture((size, size), 1, dtype='u4')
            deep = self.gl.depth_texture((size, size))
            deep.compare_func = ''
            for t in (ids, deep):
                t.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self.boards[name, size] = self.gl.framebuffer([ids], deep), ids, deep
        return self.boards[name, size]


class Posed:
    """A figure on the card. rest, ids, w: points with four joints each. tri: triangles, kind and layer one number each.

    over: (layers, layers) whether the first covers the second in the stance. sinks: points that settle.py may raise onto a seat.
    """

    def __init__(self, rest, ids, w, tri, kind, layer, over=None, rgb=None, sinks=None, back=None):
        self.card = card = Card.get()
        gl = card.gl
        four = lambda x, t: np.ascontiguousarray(x, t).tobytes()
        self.count, self.tri = len(rest), tri
        self.rest = gl.buffer(four(np.c_[rest, np.zeros(len(rest)) if sinks is None else sinks], 'f4'))
        wide = lambda k: k if k.shape[1] == 8 else np.concatenate((k, np.zeros((len(k), 8 - k.shape[1]), k.dtype)), axis=1)
        self.ids, self.w = gl.buffer(four(wide(ids), 'u4')), gl.buffer(four(wide(w), 'f4'))
        self.p = gl.buffer(reserve=16 * self.count, dynamic=True)
        self.rows = None
        self.kind, self.layer = gl.buffer(four(kind, 'u4')), gl.buffer(four(layer, 'u4'))
        self.kinds = np.asarray(kind).copy()
        index = gl.buffer(four(tri, 'i4'))
        self.back = gl.buffer(four(np.zeros(len(rest)) if back is None else back, 'f4'))
        self.steps = gl.buffer(four(np.zeros(len(tri)) if back is None else np.asarray(back)[tri].mean(axis=1), 'f4'))
        self.draw_front = gl.vertex_array(card.front, [(self.p, '4f', 'p'), (self.back, '1f', 'u')], index)
        self.draw_peel = gl.vertex_array(card.peel, [(self.p, '4f', 'p'), (self.back, '1f', 'u')], index)
        if rgb is not None:
            self.draw_show = gl.vertex_array(card.show, [(self.p, '4f', 'p'), (gl.buffer(four(rgb / 255., 'f4')), '3f', 'c'), (self.back, '1f', 'u')], index)
        if over is not None:
            self.layers = len(over)
            self.over = gl.buffer(four(over, 'u4'))
            which = np.flatnonzero((kind & COVER) > 0)
            self.which = gl.buffer(four(which if len(which) else np.zeros(1, 'i'), 'u4'))
            self.draw_behind = gl.vertex_array(card.behind, [(self.p, '4f', 'p'), (self.back, '1f', 'u')], gl.buffer(four(tri[which] if len(which) else np.zeros((1, 3), 'i'), 'i4')))

    def hide(self, gone):
        """Leave out the triangles of a mask."""
        self.kind.write(np.where(gone, self.kinds | GONE, self.kinds & ~GONE).astype('u4').tobytes())

    def pose(self, world, top=None):
        """top: a settle.Top. Everything lower over its footprint is raised onto it, as the game's surfaces do."""
        gl, skin = self.card.gl, self.card.skin
        data = np.ascontiguousarray(world[:, :3, :], 'f4').tobytes()
        if self.rows is None or self.rows.size != len(data):
            self.rows = gl.buffer(reserve=len(data), dynamic=True)
        self.rows.write(data)
        for k, b in enumerate((self.rest, self.ids, self.w, self.rows, self.p)):
            b.bind_to_storage_buffer(k)
        skin['count'].value = self.count
        skin['top'].value = (top.x, top.y, top.z + GAP, 1.) if top else (0., 0., 0., 0.)
        skin['span'].value = (top.half_x, top.half_y) if top else (0., 0.)
        self.bench = skin['top'].value, skin['span'].value
        skin.run((self.count + 127) // 128)
        gl.memory_barrier()

    def points(self):
        """Places, and as a fourth number the height before a seat raised the point."""
        return np.frombuffer(self.p.read(), 'f4').reshape(-1, 4)

    def look(self, view, middle):
        """Draw the nearest layer, and behind it the nearest cloth that covers it in the stance. Returns (pixels that shine through, sure ones)."""
        card, gl = self.card, self.card.gl
        m, _, _, eye = camera(view, middle)
        m = m.T.astype('f4').tobytes()
        for program in (card.front, card.behind):
            program['eye'].write(eye.astype('f4').tobytes())
            program['top'].value, program['span'].value = self.bench
        for k, b in ((5, self.kind), (6, self.layer), (7, self.over), (8, self.which), (15, self.steps)):
            b.bind_to_storage_buffer(k)
        (first, ids, deep), (second, back, far) = card.board('front'), card.board('back')
        first.use()
        gl.disable(moderngl.CULL_FACE)
        first.clear(depth=1.)
        card.front['m'].write(m)
        self.draw_front.render()
        second.use()
        second.clear(depth=1.)
        gl.enable(moderngl.CULL_FACE)
        ids.use(0)
        deep.use(1)
        card.behind['m'].write(m)
        card.behind['front'].value, card.behind['deep'].value, card.behind['layers'].value = 0, 1, self.layers
        self.draw_behind.render()
        gl.disable(moderngl.CULL_FACE)
        card.tally.write(b'\0' * 16)
        card.tally.bind_to_storage_buffer(9)
        back.use(2)
        far.use(3)
        j = card.judge
        j['front'].value, j['deep'].value, j['back'].value, j['far'].value = 0, 1, 2, 3
        j['layers'].value, j['range'].value, j['skim'].value, j['whole'].value, j['edge'].value = self.layers, RANGE, SKIM, WHOLE, EDGE
        j.run(SIZE // 16, SIZE // 16)
        gl.memory_barrier()
        return np.frombuffer(card.tally.read(8), 'u4')

    def hits(self, count):
        """The pixels that the last look() counted: column, row from below, whether sure, front triangle, triangle behind, depth."""
        a = np.frombuffer(self.card.tally.read(16 * int(min(count, MOST)), offset=16), 'u4').reshape(-1, 4)
        return a[:, 0] & 4095, a[:, 0] >> 12 & 4095, a[:, 0] >> 24 > 0, a[:, 1].astype('i8'), a[:, 2].astype('i8'), a[:, 3].copy().view('f4')

    def depth(self):
        """The depth picture of the last look(), rows from below."""
        return np.frombuffer(self.card.board('front')[2].read(), 'f4').reshape(SIZE, SIZE)

    def layers_along(self, view, middle, deepest=14, size=512, half=1.):
        """Triangle numbers (-1: none), front sides and depths in metres of every surface behind each pixel."""
        card, gl = self.card, self.card.gl
        m, _, _, eye = camera(view, middle, half)
        m = m.T.astype('f4').tobytes()
        card.peel['eye'].write(eye.astype('f4').tobytes())
        card.peel['top'].value, card.peel['span'].value = self.bench
        self.kind.bind_to_storage_buffer(5)
        out, front, deep = [], [], []
        last = card.board('even', size)
        last[0].use()
        last[0].clear(depth=0.)
        for k in range(deepest):
            now = card.board('odd' if k % 2 == 0 else 'even', size)
            now[0].use()
            now[0].clear(depth=1.)
            last[2].use(0)
            card.peel['m'].write(m)
            card.peel['deep'].value = 0
            self.draw_peel.render()
            one = np.frombuffer(now[1].read(), 'u4').astype('i8')
            if not one.any():
                break
            out.append((one >> 1) - 1)
            front.append(one & 1)
            deep.append(np.frombuffer(now[2].read(), 'f4') * RANGE)
            last = now
        return np.array(out), np.array(front, bool), np.array(deep)

    def picture(self, view, middle, half, size=640, back=(.62, .64, .66)):
        """A shaded picture as (size, size, 3), rows from the top down."""
        card, gl = self.card, self.card.gl
        name = ('show', size)
        if name not in card.boards:
            card.boards[name] = gl.framebuffer([gl.renderbuffer((size, size), 4, samples=4)], gl.depth_renderbuffer((size, size), samples=4)), gl.framebuffer([gl.renderbuffer((size, size), 4)])
        many, flat = card.boards[name]
        m, _, _, eye = camera(view, middle, half)
        self.kind.bind_to_storage_buffer(5)
        many.use()
        many.clear(*back, 1., depth=1.)
        card.show['m'].write(m.T.astype('f4').tobytes())
        card.show['eye'].write(eye.astype('f4').tobytes())
        card.show['top'].value, card.show['span'].value = self.bench
        self.draw_show.render()
        gl.copy_framebuffer(flat, many)
        return np.frombuffer(flat.read(components=3), 'u1').reshape(size, size, 3)[::-1].copy()


class Depths:
    """How deep chosen points of a figure lie in chosen parts of it.

    points: (n, 3) corners of the triangle a point lies on, shares: (n, 3), want: bits of what it is measured against (bit 17: cloth too).
    goals: (m, 3) triangles, bits: what they belong to, plus SOLID or SHEET at bit 16 or 17. lot: a number that is the same for each run of
    goals with equal bits. Give measure() a box for every lot.
    """
    LOT = 2048

    def __init__(self, figure, points, shares, want, goals, bits, lot):
        self.figure, self.n = figure, len(points)
        gl = figure.card.gl
        self.goals, self.bits = goals, bits
        rows = np.zeros(self.n, dtype=[('tri', '4u4'), ('at', '4f4')])
        rows['tri'][:, :3], rows['tri'][:, 3], rows['at'][:, :3] = points, want, shares
        self.ask = gl.buffer(rows.tobytes())
        self.goal = gl.buffer(np.ascontiguousarray(np.c_[goals, bits], 'u4').tobytes())
        self.start = np.flatnonzero(np.r_[True, lot[1:] != lot[:-1]])
        self.lots = np.zeros(len(self.start), dtype=[('low', '4f4'), ('high', '4f4'), ('span', '4u4')])
        self.lots['span'][:, 0], self.lots['span'][:, 1] = self.start, np.r_[self.start[1:], len(lot)]
        self.boxes = gl.buffer(reserve=self.lots.nbytes, dynamic=True)
        self.found, self.near = gl.buffer(reserve=16 * self.n), gl.buffer(reserve=16 * self.n)

    def measure(self, low, high):
        """(winding number, metres to the nearest solid, its triangle, metres to the nearest outer cloth, cosine to its front, its triangle)."""
        card = self.figure.card
        self.lots['low'][:, :3], self.lots['high'][:, :3] = low, high
        self.boxes.write(self.lots.tobytes())
        for k, b in ((4, self.figure.p), (10, self.ask), (11, self.goal), (12, self.found), (13, self.near), (14, self.boxes)):
            b.bind_to_storage_buffer(k)
        run = card.depth
        run['count'].value, run['many'].value = self.n, len(self.lots)
        for k in range(0, self.n, self.LOT):
            run['first'].value = k
            run.run(self.LOT // 64)
        card.gl.memory_barrier()
        a, b = np.frombuffer(self.found.read(), 'f4').reshape(-1, 4), np.frombuffer(self.near.read(), 'i4').reshape(-1, 4)
        return a[:, 0], a[:, 1], b[:, 0], a[:, 2], a[:, 3], b[:, 1]
