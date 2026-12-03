"""Read back the exported art, measure it, and render review evidence.

These source checks supplement, and do not replace, Unreal T-ENG-08.
"""
from pathlib import Path
import json
import os
os.environ.setdefault("MPLCONFIGDIR", "/tmp/murim-matplotlib")
import numpy as np
from scipy import ndimage
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ART = ROOT / "ArtSource/v0.1.0/Landform"


def inspect():
    h = np.asarray(Image.open(ART/"T_HomeValley_Height.png"), dtype=np.float32)
    h = (h-32768)/128+100
    names = ["Turf", "ForestFloor", "Earth", "Scree", "Gravel"]
    weights = np.stack([np.asarray(Image.open(ART/f"T_HomeValley_Layer_{n}.png")) for n in names])
    water = np.asarray(Image.open(ART/"T_HomeValley_Water.png"))
    axis = (np.arange(4033, dtype=np.float32)-2016)*2
    x, y = np.broadcast_arrays(-axis[:, None], axis[None, :])
    r = np.hypot(x, y)
    inside = (x/800)**4+(y/600)**4 < 1
    d0,d1 = np.gradient(h, 2)
    slope = np.degrees(np.arctan(np.hypot(d0,d1)))

    def components(mask):
        labels, count = ndimage.label(mask)  # Conservative edge-connected areas.
        areas = np.bincount(labels.ravel())[1:]*4/10000
        return sorted(areas.tolist(), reverse=True)

    meadow = inside & (slope <= 6) & (weights[0] >= 128)
    meadow_areas = components(meadow)
    shelf = inside & (y < -250) & (h >= 40) & (h <= 160) & (slope <= 8)
    dominant = np.argmax(weights, axis=0)
    shelf &= (dominant == 0) | (dominant == 2)
    shelf_areas = components(shelf)
    # Independent boundary-normal transects against approved analytic curve.
    angle = np.linspace(0,2*np.pi,720,endpoint=False)
    bx = 800*np.sign(np.cos(angle))*np.sqrt(np.abs(np.cos(angle)))
    by = 600*np.sign(np.sin(angle))*np.sqrt(np.abs(np.sin(angle)))
    nx, ny = bx**3/800**4, by**3/600**4
    mag = np.hypot(nx,ny)
    nx,ny = nx/mag,ny/mag
    offsets = np.arange(-100,101,2)
    tx,ty = bx[:,None]+nx[:,None]*offsets,by[:,None]+ny[:,None]*offsets
    samples = ndimage.map_coordinates(h,[(2016-tx/2).ravel(),(2016+ty/2).ravel()],order=1).reshape(720,-1)
    highest = np.argmax(samples,axis=1)
    crest = samples[np.arange(720),highest]
    crest_offset = offsets[highest]
    non_gap = np.hypot(bx+776,by-350)>60
    west = by < -470
    low = by > -240
    # Actual crossings of the authored water with the mathematical boundary.
    boundary = inside & ~ndimage.binary_erosion(inside)
    crossings, n_crossings = ndimage.label(ndimage.binary_dilation((water>0)&boundary,iterations=2))
    cross_centres = ndimage.center_of_mass(crossings>0,crossings,range(1,n_crossings+1))
    cross_world = [[float((2016-a)*2),float((b-2016)*2)] for a,b in cross_centres]
    connected_water = ndimage.label(water>0,structure=np.ones((3,3)))[1]
    sample = lambda a,b: float(ndimage.map_coordinates(h,[[2016-a/2],[2016+b/2]],order=1)[0])
    report = {
        "scope": "ART-001 source geometry and raster checks only; not Unreal acceptance or final art approval",
        "shape": list(h.shape),
        "height_range_m": [float(h.min()),float(h.max())],
        "weight_sum_range": [int(weights.sum(axis=0).min()),int(weights.sum(axis=0).max())],
        "water_values": np.unique(water).tolist(),
        "turf_or_forest_on_water_pixels": int(np.count_nonzero((water>0)&((weights[0]>0)|(weights[1]>0)))),
        "largest_connected_meadow_ha": meadow_areas[0],
        "shelf_areas_at_least_0_6_ha": [a for a in shelf_areas if a>=.6],
        "ridge_max_crest_offset_outside_gap_m": int(np.abs(crest_offset[non_gap]).max()),
        "west_crest_range_m": [float(crest[west&non_gap].min()),float(crest[west&non_gap].max())],
        "low_ridge_crest_range_m": [float(crest[low&non_gap].min()),float(crest[low&non_gap].max())],
        "ridge_transition_note": "Mountain-to-low-ridge shoulders between east coordinates -470 and -240 m are gradual; inspect classification in Unreal.",
        "water_connected_components_8_neighbour": connected_water,
        "water_boundary_crossings": cross_world,
        "cascade_channel_top_m": sample(-776,350),
        "cascade_channel_bottom_m": sample(-796,354),
        "outer_3500_3800_m_elevation_range": [float(h[(r>=3500)&(r<=3800)].min()),float(h[(r>=3500)&(r<=3800)].max())],
        "outer_beyond_3800_m_values": np.unique(h[r>3800]).tolist(),
    }
    report["checks"] = {
        "all_maps_4033_square": h.shape==(4033,4033) and weights.shape==(5,4033,4033) and water.shape==(4033,4033),
        "weights_sum_255": report["weight_sum_range"]==[255,255],
        "no_turf_or_forest_under_water": report["turf_or_forest_on_water_pixels"]==0,
        "meadow_at_least_28_ha": meadow_areas[0]>=28,
        "at_least_three_shelves": len(report["shelf_areas_at_least_0_6_ha"])>=3,
        "crest_within_30_m": report["ridge_max_crest_offset_outside_gap_m"]<=30,
        "one_connected_water_network": connected_water==1,
        "one_outlet_within_50_m": n_crossings==1 and np.hypot(cross_world[0][0]+776,cross_world[0][1]-350)<50,
        "cascade_drop_6_to_10_m": 6<=report["cascade_channel_top_m"]-report["cascade_channel_bottom_m"]<=10,
        "outer_annulus_0_to_40_m": 0<=report["outer_3500_3800_m_elevation_range"][0]<=report["outer_3500_3800_m_elevation_range"][1]<=40,
        "buried_border_minus_20_m": report["outer_beyond_3800_m_values"]==[-20.0],
    }
    report["checks"] = {k: bool(v) for k,v in report["checks"].items()}
    (HERE/"source-checks.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2),flush=True)

    # Render exported height/layer data, without invented vegetation or material detail.
    colors = np.array([[.42,.51,.28],[.18,.29,.20],[.43,.36,.26],[.54,.53,.47],[.61,.59,.51]])
    crop = (slice(1541,2492),slice(1591,2442))
    hc=h[crop]
    rgb=np.einsum("khw,kc->hwc",weights[:,crop[0],crop[1]].astype(np.float32)/255,colors)
    rgb[water[crop]>0]=[.20,.43,.47]
    shade=LightSource(315,48).shade_rgb(rgb,hc,vert_exag=1,dx=2,dy=2,blend_mode="soft")
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"figure.facecolor":"#f5f0e5","axes.facecolor":"#f5f0e5"})
    fig,ax=plt.subplots(1,2,figsize=(15,10),gridspec_kw={"width_ratios":[1.35,1]})
    extent=[-850,850,-950,950]
    ax[0].imshow(shade,extent=extent)
    ax[0].plot(by,bx,color="#f0dcb0",lw=.7,ls="--")
    ax[0].set(title="Authored ground layers + shaded elevation",xlabel="East (m)",ylabel="North (m)")
    ax[1].imshow(np.where(meadow[crop],1,np.where(shelf[crop],2,0)),extent=extent,cmap=matplotlib.colors.ListedColormap(["#e8e2d5","#78a66b","#b18851"]),vmin=0,vmax=2)
    ax[1].contour(np.linspace(-850,850,hc.shape[1]),np.linspace(950,-950,hc.shape[0]),hc,levels=[0,40,80,120,160,240,280,320],colors="#6b675e",linewidths=.4)
    ax[1].plot(by,bx,color="#6b675e",lw=.7,ls="--")
    ax[1].set(title="Green: connected meadow candidates\nOchre: open shelf candidates",xlabel="East (m)")
    for a in ax:a.set_aspect("equal")
    fig.suptitle("CRESCENT MEADOW · FIRST TERRAIN SOURCE PASS",fontsize=19,y=.98)
    fig.text(.5,.025,"Exported ART-001 data · dashed line = approved ridge/camera boundary · reference only, not an Unreal capture\nNo trees, production materials or water shaders are shown. ART-017 extends beyond this cropped view.",ha="center",fontsize=10)
    fig.tight_layout(rect=[0,.11,1,.95])
    fig.savefig(HERE/"terrain-overview.png",dpi=140)
    plt.close(fig)
    fig=plt.figure(figsize=(15,10))
    ax=fig.add_subplot(111,projection="3d")
    step=3
    xx=x[crop][::step,::step]; yy=y[crop][::step,::step]
    ax.plot_surface(yy,xx,hc[::step,::step],facecolors=shade[::step,::step],rcount=318,ccount=284,shade=False,linewidth=0,antialiased=False)
    ax.view_init(elev=43,azim=-90)
    ax.set_box_aspect((1700,1900,370))
    ax.set(xlabel="East (m)",ylabel="North (m)",zlabel="Elevation (m)",zlim=(-20,350))
    ax.set_axis_off()
    ax.set_position([0,.08,1,.88])
    fig.suptitle("Crescent Meadow · terrain viewed from the river-gap end",y=.95,fontsize=18)
    fig.text(.5,.045,"Actual exported height and layer data · original source-art study, not a runtime screenshot\nMountain left, open inward shelves, crescent meadow, eastern river · vegetation and materials pending",ha="center")
    fig.savefig(HERE/"terrain-perspective.png",dpi=140)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(14,6))
    for a,centre,title in zip(axes,[(420,-420),(-776,350)],
                              ["Northern mountain shelf", "Single outlet and cascade"]):
        north,east=centre
        row,col=int(2016-north/2),int(2016+east/2)
        sub=(slice(row-90,row+91),slice(col-90,col+91))
        hh=h[sub]
        color=np.einsum("khw,kc->hwc",weights[:,sub[0],sub[1]].astype(np.float32)/255,colors)
        color[water[sub]>0]=[.20,.43,.47]
        a.imshow(LightSource(315,48).shade_rgb(color,hh,dx=2,dy=2,blend_mode="soft"),
                 extent=[east-180,east+180,north-180,north+180])
        a.set(title=title,xlabel="East (m)",ylabel="North (m)")
    fig.suptitle("Terrain detail · exported source data, before materials and vegetation",fontsize=16)
    fig.tight_layout(rect=[0,0,1,.94])
    fig.savefig(HERE/"terrain-detail.png",dpi=140)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,9))
    shown=ax.imshow(h[::4,::4],extent=[-4032,4032,-4032,4032],cmap="terrain",vmin=-20,vmax=340)
    ax.plot(by,bx,color="#3f3327",lw=.7)
    for rr in [3500,3800]:
        ax.add_patch(plt.Circle((0,0),rr,fill=False,ls="--",lw=.6,color="#3f3327"))
    ax.set(title="Full ART-001 heightmap · ART-017 outer-land base\nDashed: 3,500 / 3,800 m · outer border awaits ART-007 cover",xlabel="East (m)",ylabel="North (m)")
    fig.colorbar(shown,ax=ax,label="Elevation (m)",shrink=.72)
    fig.tight_layout()
    fig.savefig(HERE/"outer-land.png",dpi=120)
    plt.close(fig)
    if not all(report["checks"].values()):
        raise SystemExit("Source checks failed; see source-checks.json")


if __name__=="__main__":
    inspect()
