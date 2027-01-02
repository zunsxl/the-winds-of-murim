"""Draw posed residents fast on the graphics card: contact sheets for judging a movement by eye.

    sheet(person, worlds, 'out.png', views=(0, 90), labels=[...])

worlds: a list of joint motions, one per frame. A view is the camera's angle round the person in degrees:
0 from the front, 90 from the person's left, 180 from behind. Extra solids (seat, bed, door) go in as boxes.
"""
import moderngl
import numpy as np
from PIL import Image, ImageDraw

VERTEX = '''#version 330
in vec3 p; in vec3 n; in vec3 c; uniform mat4 m; out vec3 vn; out vec3 vc;
void main(){ gl_Position = m * vec4(p, 1.); vn = n; vc = c; }'''
FRAGMENT = '''#version 330
in vec3 vn; in vec3 vc; out vec4 f; uniform vec3 eye;
void main(){ vec3 n = normalize(vn); if(dot(n, eye) < 0.) n = -n;
 float key = max(0., dot(n, normalize(eye + vec3(.35, 0., .75)))); float sky = .5 + .5 * n.z;
 vec3 c = pow(vc, vec3(.75)); f = vec4(c * (.22 + .30 * sky + .75 * key), 1.); }'''


class Stage:
    _one = None

    @classmethod
    def get(cls):
        cls._one = cls._one or cls()
        return cls._one

    def __init__(self):
        self.gl = moderngl.create_standalone_context()
        self.program = self.gl.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.gl.enable(moderngl.DEPTH_TEST)
        self.size = None

    def target(self, size):
        if self.size != size:
            self.size = size
            self.many = self.gl.framebuffer([self.gl.renderbuffer(size, 4, samples=4)], self.gl.depth_renderbuffer(size, samples=4))
            self.flat = self.gl.framebuffer([self.gl.renderbuffer(size, 4)])

    def draw(self, v, tri, rgb, view, size, middle, high, up=8., back=(.62, .64, .66)):
        """One picture: orthographic, `high` metres tall, looking at `middle` from angle `view`, `up` degrees above level."""
        self.target(size)
        a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
        face = np.cross(b - a, c - a)
        n = np.zeros_like(v)
        for k in range(3):
            for d in range(3):
                n[:, d] += np.bincount(tri[:, k], face[:, d], len(v))
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        q, e = np.radians(view), np.radians(up)
        eye = np.array([np.sin(q) * np.cos(e), -np.cos(q) * np.cos(e), np.sin(e)])
        right = np.array([np.cos(q), np.sin(q), 0.])
        top = np.cross(eye, right)
        wide = high * size[0] / size[1]
        m = np.eye(4)
        m[0, :3], m[1, :3], m[2, :3] = right * 2. / wide, top * 2. / high, -eye / 8.
        m[:3, 3] = -m[:3, :3] @ np.asarray(middle, 'd')
        self.program['m'].write(m.T.astype('f4').tobytes())
        self.program['eye'].write(eye.astype('f4').tobytes())
        block = self.gl.buffer(np.hstack((v, n, rgb / 255.)).astype('f4').tobytes())
        index = self.gl.buffer(tri.astype('i4').tobytes())
        shape = self.gl.vertex_array(self.program, [(block, '3f 3f 3f', 'p', 'n', 'c')], index)
        self.many.use()
        self.gl.clear(*back, 1.)
        shape.render()
        self.gl.copy_framebuffer(self.flat, self.many)
        shot = Image.frombytes('RGB', size, self.flat.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM)
        for thing in (shape, block, index):
            thing.release()
        return shot


def box(low, high, rgb=(120, 96, 70)):
    """A solid block as (points, triangles, colours)."""
    x = np.array([[a, b, c] for a in (0, 1) for b in (0, 1) for c in (0, 1)], 'd')
    v = np.asarray(low, 'd') + x * (np.asarray(high, 'd') - np.asarray(low, 'd'))
    quads = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    v = np.concatenate([v[list(q)] for q in quads])
    tri = np.concatenate([[[4 * k, 4 * k + 1, 4 * k + 2], [4 * k, 4 * k + 2, 4 * k + 3]] for k in range(6)])
    return v, tri, np.tile(np.array(rgb, 'u1'), (len(v), 1))


FLOOR = box((-1.6, -1.6, -.02), (1.6, 1.6, 0.), (150, 146, 138))


def joined(blocks):
    v, tri, rgb, n = [], [], [], 0
    for a, b, c in blocks:
        v.append(a); tri.append(b + n); rgb.append(c); n += len(a)  # noqa: E702
    return np.concatenate(v), np.concatenate(tri), np.concatenate(rgb)


def figure(person, world, hide=()):
    """The whole figure in one pose. hide: {part: mask of points to leave out}."""
    out = []
    for name, part in person.parts.items():
        tri = part.tri
        if name in dict(hide):
            tri = tri[~dict(hide)[name][tri].any(axis=1)]
        out.append((part.posed(world), tri, part.rgb))
    return out


def sheet(person, worlds, dest, views=(0, 90), labels=None, solids=(), size=(300, 420), middle=(0., 0., .9), high=2.0, up=8.,
          hide=(), columns=None, floor=True):
    """Rows of views, columns of frames."""
    stage = Stage.get()
    columns = columns or len(worlds)
    shots = []
    for k, world in enumerate(worlds):
        extra = list(solids[k]) if solids and isinstance(solids, dict) is False and isinstance(solids[0], list) else list(solids)
        v, tri, rgb = joined(figure(person, world, hide) + extra + ([FLOOR] if floor else []))
        at = middle(world) if callable(middle) else middle
        shots.append([stage.draw(v, tri, rgb, view, size, at, high, up) for view in views])
    rows = -(-len(worlds) // columns)
    out = Image.new('RGB', (columns * size[0], rows * len(views) * size[1]), (30, 30, 30))
    pen = ImageDraw.Draw(out)
    for k, column in enumerate(shots):
        for r, shot in enumerate(column):
            at = (k % columns * size[0], ((k // columns) * len(views) + r) * size[1])
            out.paste(shot, at)
            pen.text((at[0] + 5, at[1] + 4), f'{labels[k] if labels else k} | {views[r]}', fill=(0, 0, 0))
    out.save(dest)
    return dest
