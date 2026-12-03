"""Regression evidence for the independent Designer review's three findings.

Reads exported raster pixels, not the generator's intended elevation profiles.
Camera sampling is source-level evidence, not a substitute for Unreal acceptance.
"""
from pathlib import Path
import json
import numpy as np
from scipy import ndimage
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=ROOT/"ArtSource/v0.1.0/Landform"


def check():
    h=(np.asarray(Image.open(ART/"T_HomeValley_Height.png"),dtype=np.float32)-32768)/128+100
    wet=np.asarray(Image.open(ART/"T_HomeValley_Water.png"))>0
    def sample(points):
        points=np.asarray(points)
        scalar=points.ndim==1
        points=np.atleast_2d(points)
        values=ndimage.map_coordinates(h,[2016-points[...,0]/2,2016+points[...,1]/2],order=1,mode="nearest")
        return values[0] if scalar else values
    paths=json.loads((HERE/"channel-centrelines.json").read_text())
    flows=[]
    for path in paths:
        p=np.asarray(path["points_north_east_m"])
        z=sample(p)
        drawup=z-np.minimum.accumulate(z)
        i=int(drawup.argmax())
        flows.append({"name":path["name"],"samples":len(p),
                      "max_downstream_rise_m":float(drawup[i]),
                      "rise_at_north_east_m":p[i].tolist(),
                      "source_elevation_m":float(z[0]),"mouth_elevation_m":float(z[-1])})
    # Check the former abrupt cap, excluding deliberately carved water banks.
    axis=(np.arange(4033,dtype=np.float32)-2016)*2
    x,y=np.broadcast_arrays(-axis[:,None],axis[None,:])
    inside=(x/800)**4+(y/600)**4<1
    outside_distance=ndimage.distance_transform_edt(~inside)*2
    water_distance=ndimage.distance_transform_edt(~wet)*2
    band=(outside_distance>=100)&(outside_distance<=240)&(water_distance>60)
    changes=[]
    for dimension in [0,1]:
        delta=np.abs(np.diff(h,axis=dimension))
        eligible=(band[:-1]&band[1:]) if dimension==0 else (band[:,:-1]&band[:,1:])
        masked=np.where(eligible,delta,0)
        row,col=np.unravel_index(masked.argmax(),masked.shape)
        changes.append({"axis":dimension,"max_adjacent_2m_step_m":float(masked[row,col]),
                        "north_east_m":[float((2016-row)*2),float((col-2016)*2)]})
    # Sample the last 60 m of channel and its end cap from allowed camera poses.
    river=np.asarray(next(p for p in paths if p["name"]=="River")["points_north_east_m"])
    length=np.cumsum(np.r_[0,np.linalg.norm(np.diff(river[::-1],axis=0),axis=1)])
    tail=river[::-1][length<=60][::4]
    tail=np.vstack([tail,river[-1]+[-6,0],river[-1]+[0,-6],river[-1]+[0,6]])
    targets=np.column_stack((tail,sample(tail)+1))
    focus=[]
    for xx in [-780,-400,0,400,780]:
        for yy in [-580,-300,0,300,580]:
            if (xx/800)**4+(yy/600)**4<=1:focus.append((xx,yy))
    for theta in np.linspace(0,2*np.pi,32,endpoint=False):
        focus.append((.999*800*np.sign(np.cos(theta))*np.sqrt(abs(np.cos(theta))),
                      .999*600*np.sign(np.sin(theta))*np.sqrt(abs(np.sin(theta)))))
    focus.append((-750,350)) # Reviewer reproduction pose.
    poses=0;in_frame=0;visible=[];least_block=float("inf")
    yaws=np.radians(np.arange(0,360,15))
    # Dense pitch sweep includes auto pitches and both permitted tilt limits.
    pitches=np.radians(sorted(set([12,18,21.5,25,30,35,40,45,50,56.4,60,68,75,80])))
    for fx,fy in focus:
        f=np.array([fx,fy,float(sample([fx,fy]))])
        for arm in [40,125,300,700,1200,1800,2350]:
            for pitch in pitches:
                effective=max(arm,26/np.sin(pitch))
                for yaw in yaws:
                    heading=np.array([np.cos(yaw),np.sin(yaw),0])
                    eye=f-heading*effective*np.cos(pitch)+np.array([0,0,effective*np.sin(pitch)])
                    footprint=eye[:2]+np.array([[0,0],[10,0],[-10,0],[0,10],[0,-10]])
                    eye[2]=max(eye[2],float(sample(footprint).max())+26)
                    forward=f-eye;forward/=np.linalg.norm(forward)
                    right=np.array([-np.sin(yaw),np.cos(yaw),0])
                    up=np.cross(right,forward)
                    vectors=targets-eye
                    depth=vectors@forward
                    horizontal=np.abs(np.arctan2(vectors@right,depth))
                    vertical=np.abs(np.arctan2(vectors@up,depth))
                    framed=(depth>0)&(horizontal<=np.radians(35))&(vertical<=np.radians(21.5))
                    poses+=1
                    for target in targets[framed]:
                        in_frame+=1
                        # Sample every <=4 m horizontally; ignore the last 12 m
                        # so the termination wall cannot hide its own endpoint.
                        distance=np.linalg.norm(target[:2]-eye[:2])
                        t=np.arange(4,max(4,distance-12),4)/distance
                        ray=eye[None,:]+t[:,None]*(target-eye)
                        clearance=sample(ray[:,:2])-ray[:,2]
                        obstruction=float(clearance.max(initial=-1e9))
                        least_block=min(least_block,obstruction)
                        if obstruction<=1 and len(visible)<20:
                            visible.append({"focus":[fx,fy],"arm_m":arm,"pitch_deg":float(np.degrees(pitch)),
                                            "yaw_deg":float(np.degrees(yaw)),"target":target.tolist(),
                                            "max_obstruction_m":obstruction})
    report={"scope":"Exported source geometry regression checks; sampled camera poses, no Unreal runtime claim",
            "channel_flow":flows,"cap_transition":changes,
            "river_termination":{"poses_tested":poses,"target_sightlines_in_frame":in_frame,
                                 "least_occlusion_margin_m":least_block if in_frame else None,
                                 "visible_reproductions":visible},
            "checks":{"downhill_channels_within_3cm_raster_tolerance":all(f["max_downstream_rise_m"]<=.03 for f in flows),
                      "no_5m_step_in_cap_transition":all(c["max_adjacent_2m_step_m"]<5 for c in changes),
                      "termination_occluded_in_sampled_views":in_frame>0 and not visible}}
    (HERE/"geometry-checks.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2),flush=True)
    return all(report["checks"].values())


if __name__=="__main__":
    raise SystemExit(0 if check() else 1)
