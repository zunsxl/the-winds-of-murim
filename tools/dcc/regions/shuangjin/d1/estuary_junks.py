"""The twelve freight junks working Shuangjin's four main landings."""

from build_shuangjin_vessels import Hull
from build_shuangjin_world_infra import SIDES

from . import junk_hulls


class Junk(Hull):
    """Keep the issued keel, draft, fairlead pins and four tapered solids."""

    def rail(self,t):
        # A rope off either quarter must clear the cap even on the
        # high side of a rolling boat. Open the rail around each bight.
        z = super().rail(t)
        if .5 < abs(t) < 1:
            f = max((.681-abs(t))/.181,0,(abs(t)-.769)/.231)
            sill = self.beam*.251
            return sill+(z-sill)*f*f*(3-2*f)
        return z

    def plank_bed(self,frame):
        # Rebate just the rendering skin by the thickness of a plank.
        # This leaves the original outer dimensions for simple collision.
        # The transoms have a separate end plate over the caulking.
        r = [(x*.985 if abs(x)==self.half else x,y,z) for x,y,z in frame]
        for i,ratio in ((4,.92/.975),(5,.93),(10,.93),(11,.92/.975)):
            x,y,z = r[i]
            r[i] = (x,y*ratio,z)
        return r

    def rubbing_strakes(self,s,ts):
        junk_hulls.strakes(self,s,ts)

    def end_board(self,s):
        junk_hulls.end_board(self,s)

    def end_battens(self):
        junk_hulls.finish(self)

    def thwarts(self):
        for s in SIDES:
            junk_hulls.thwart(self,s)

    def outfit(self):
        from .junk_cabins import cabin, gallery
        from .junk_outfit import stow
        from .junk_rigs import set_rig
        set_rig(self)
        if self.n in (1,3):
            cabin(self)
        else:
            gallery(self)
        stow(self)
