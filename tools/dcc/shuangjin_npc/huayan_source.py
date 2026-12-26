"""Read the approved Peach Vale body without editing the original files."""
from pathlib import Path
import json
import struct

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
REF = ROOT / 'ArtSource' / 'Characters' / 'CHAR_PeachVale_HuaYan'
WORK = ROOT / 'Saved' / 'ShuangjinNPC' / 'huayan'


def read():
    data = (REF / 'clean' / 'body.glb').read_bytes()
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+size])
    buf = memoryview(data)[28+size:]
    def array(idx):
        entry = doc['accessors'][idx]
        view = doc['bufferViews'][entry['bufferView']]
        count = entry['count']
        dim = dict(SCALAR=1, VEC3=3, VEC2=2)[entry['type']]
        offset = view.get('byteOffset',0) + entry.get('byteOffset',0)
        dtype = np.dtype({5126:'<f4', 5123:'<u2', 5125:'<u4'}[entry['componentType']])
        stride = view.get('byteStride', dim * dtype.itemsize)
        return np.ndarray((count,dim),dtype,buf,offset,(stride,dtype.itemsize))
    verts, faces, uv, mats = [], [], [], []
    for prim in doc['meshes'][0]['primitives']:
        attrs = prim['attributes']
        vertices = array(attrs['POSITION'])[:, [0,2,1]] * [1.,-1.,1.]
        triangles = array(prim['indices']).astype('i').reshape(-1,3)
        face_uv = array(attrs['TEXCOORD_0'])[triangles]
        face_uv[:,:,1] = 1. - face_uv[:,:,1]
        faces.append(triangles + sum(map(len,verts)))
        uv.append(face_uv)
        mats.append(np.full(len(triangles), prim['material'], dtype='i'))
        verts.append(vertices)
    v = np.vstack(verts)
    _, original, weld = np.unique(v.round(7),axis=0,return_index=True,return_inverse=True)
    tri = weld.ravel()[np.vstack(faces)]
    e = np.concatenate([tri[:, [j,(j+1)%3]] for j in range(3)])
    return dict(v=v[original], tri=tri, uv=np.vstack(uv), mat=np.concatenate(mats),
                e=np.unique(np.sort(e,axis=1), axis=0),
                names=np.array([r['name'] for r in doc['materials']]))


if __name__ == '__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    part = read()
    print('Body', len(part['v']), len(part['tri']), part['names'])
    np.savez(WORK / 'body.npz', **part)
