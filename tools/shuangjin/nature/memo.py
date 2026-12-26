"""Survey ground with remembered point queries. A single exact query costs milliseconds and placement asks about 100,000.

Answers are kept in Saved/nature and thrown away whenever the survey code, city.json or the height grid changes.
"""
from __future__ import annotations

import zlib

import numpy as np

from tools.shuangjin.common import cache_data
from tools.shuangjin.common.frame import ROOT, SOURCE, STAGE
from tools.shuangjin.survey import ground as survey


class Memo:
    EXTENT = survey.EXTENT
    load = staticmethod(survey.load)
    soil = staticmethod(survey.soil)

    def __init__(self):
        crc = 0
        for f in (SOURCE / "city.json", STAGE / "Survey/ground_base.npz", *sorted((ROOT / "tools/shuangjin/survey").glob("*.py"))):
            crc = zlib.crc32(f.read_bytes(), crc)
        self.path = ROOT / f"Saved/nature/ground_{crc:08x}.sjc"
        self.known = cache_data.loads(self.path.read_bytes()) if self.path.is_file() else {}

    def surface(self, e, s):
        e, s = np.asarray(e, float), np.asarray(s, float)
        if e.size > 64:
            return survey.load().surface(e, s)
        keys = list(zip(e.ravel().round(5).tolist(), s.ravel().round(5).tolist()))
        new = [k for k in dict.fromkeys(keys) if k not in self.known]
        if new:
            q = np.array(new)
            h, z = survey.load().surface(q[:, 0], q[:, 1])
            self.known.update(zip(new, zip(h.tolist(), z.tolist())))
        a = [self.known[k] for k in keys]
        return np.array([v[0] for v in a]).reshape(e.shape), np.array([v[1] for v in a]).reshape(e.shape)

    def height(self, e, s):
        h = self.surface(e, s)[0]
        return float(h) if np.ndim(e) == 0 else h

    def zone(self, e, s):
        return self.surface(e, s)[1]

    def save(self):
        for f in self.path.parent.glob("ground_*.sjc"):
            if f != self.path:
                f.unlink()
        self.path.write_bytes(cache_data.dumps(self.known))


ground = Memo()
