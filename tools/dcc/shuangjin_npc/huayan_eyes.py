"""Shape the visible eyes on the upright Peach Vale chart, in source pigment."""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from huayan_relief import EYES, upper_y, _curve


def smooth(a,b,x):
    t = np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)


def mix(base,target,alpha):
    return base+(np.asarray(target)-base)*alpha[...,None]


def spot(d,s):
    return np.exp(-.5*(d/s)**2)


def refine(maps,source):
    # Preserve the original sweep and hue around the opening. Resample
    # dark, middle and sunlit pigments from each original eye separately.
    for side,(knots,above,below,cx,cy,radius) in enumerate(EYES):
        region = np.s_[130:353, 126:450] if not side else np.s_[130:353, 572:902]
        d, n, orm, mask = (maps[tag][region] for tag in ('D','N','ORM','MSK'))
        y,x = np.mgrid[region].astype('f')
        outer = 1 if side else -1
        vx = outer*(x-cx)
        u = (x-knots[0])/(knots[-1]-knots[0])
        end = np.minimum(x-knots[0],knots[-1]-x)
        arc = np.clip(4.*u*(1.-u),0.,1.)
        top = y-upper_y(side,x)
        low = _curve(knots,below,x)-y
        border = np.minimum(top,low)
        aperture = smooth(-1.,1.,border)*smooth(-2.,2.,end)
        frame = smooth(-39.,-5.,end)*smooth(-61.,-29.,top)*smooth(-69.,-27.,low)
        frame *= smooth(132.,158.,y)
        paint = source[region]
        ink = np.median(paint[(vx>63)&(vx<85)&(y>206)&(y<220)],axis=0)
        gold = np.median(paint[(abs(vx)<6)&(y>=245)&(y<=252)],axis=0)
        dark = np.median(paint[(abs(vx)<9)&(y>216)&(y<224)],axis=0)
        base = d.copy()
        # Fill blown-out islands and diffuse the prior baked reflection
        # under the lid using adjacent skin, keeping her outer wing intact.
        surrounding = smooth(5.,21.,-border)
        pure = surrounding * smooth(48.,124.,base[...,0])
        pure *= 1.-smooth(218.,241.,base[...,1])
        broad = gaussian_filter(base*pure[...,None], (14.,19.,0.))
        broad /= np.maximum(.0001,gaussian_filter(pure,(14.,19.)))[...,None]
        base = mix(base,broad,.74*smooth(19.,2.,-border))
        base = mix(base,broad,.62*smooth(34.,6.,-low)*smooth(-5.,6.,-low))
        base = mix(base,broad,smooth(169.,234.,base[...,1])*smooth(-43.,-8.,border))
        # The source has a clipped bright arc over a second, much darker
        # crescent below each waterline. Continue the cheek into this area,
        # carrying the warm shadow from the outer corner with it.
        cheek = smooth(72.,123.,vx)*.3+.64
        spread = smooth(-56.,-7.,end)*smooth(-86.,-44.,low)*smooth(2.,-9.,low)
        sample = np.stack([map_coordinates(ch,(np.clip(347.+.16*low,323.,354.),x),
                           order=1,mode='nearest') for ch in source.transpose(2,0,1)],axis=-1)
        sample = gaussian_filter(sample,(1.,4.,0.))
        skin = .69*sample + .31*np.array([242.,193.,169.])
        shade = (.36+.36*smooth(-38.,76.,vx))*spot(low+3.,19.)*cheek
        skin = mix(skin,[116.,47.,39.],shade)
        skin += (spot(low+15.,4.6)*arc)[...,None]*[6.,8.,7.]
        skin -= (spot(low+23.,2.3)*arc)[...,None]*[5.,8.,7.]
        base = mix(base,skin,spread*.96)
        frame = np.maximum(frame,spread)
        # Ease the upper makeup gradient into the measured crease.
        crease = smooth(-36.,-4.,end)*smooth(4.,-12.,top)*smooth(-53.,-25.,top)
        base = mix(base,gaussian_filter(base,(5.,8.,0.)),.75*crease)
        fold = top+13.+9.*arc
        lid = smooth(-5.,4.,end)
        shadow = smooth(-40.,-7.,top)*smooth(4.,-2.,top)*lid
        warm = np.array([153.,77.,62.])
        base = mix(base,warm,shadow*.42)
        base *= (1.-.24*spot(fold,1.72)*lid*arc+.074*spot(fold-4.8,2.5)*arc)[...,None]
        # Scalloped root line narrows continuously to the tear duct.
        width = 2.3+4.7*arc+6.7*smooth(-42.,75.,vx)
        wing = smooth(-11.,8.,end)*smooth(-width-1.6,-width+1.6,top)
        base = mix(base,ink,wing*smooth(1.9,-.24,top)*.95)
        base = mix(base,[120.,54.,44.],.56*spot(low+1.2,1.95)*lid)
        base += (lid*(26.*spot(low+4.6,1.75)-12.*spot(low+11.,2.6))*arc)[...,None]*[1.,.82,.69]
        # Continue the liner in a slender taper along the existing wing.
        tail = vx-94.
        wing_y = 223. - .52*tail - .005*tail*tail
        strength = smooth(-10.,5.,tail)*smooth(39.,13.,tail)
        width = np.maximum(.4,5.3-.132*tail)
        base = mix(base,ink,.93*strength*spot(y-wing_y,width))
        # A cool, slightly shadowed sclera with warmer corners.
        corner = smooth(25.,0.,end)
        light = 1.-.33*np.exp(-np.maximum(0.,top)/10.)-.16*corner-.06*(vx/radius)**2
        white = light[...,None]*[241.,218.,207.]
        white = mix(white,[174.,89.,80.],.53*corner)
        # Amber fibres radiate from the pupil towards a darker limbal ring.
        # Keep the original pupil centre and the lower crescent of light.
        dx,dy = x-cx,y-cy
        r = np.hypot(dx,dy)/radius
        a = np.arctan2(dy,dx)
        phase = a + .013*np.sin(5.*a+10.*r) + .009*np.sin(17.*a-3.*r)
        rng = np.random.default_rng(2003+side)
        ray = np.zeros_like(x)
        for k in (13,23,29,37,41,56,69,84,93):
            ray += np.cos(k*phase+rng.uniform(0.,6.28)+r*rng.uniform(-4.,4.))
        ray *= .030*smooth(.34,.59,r)*smooth(1.,.79,r)
        lower = smooth(-.24,.74,dy/radius)
        shine = .13+.54*lower+.24*spot((dx-3.)/radius,.51)*lower
        shine *= .63+.37*smooth(0.,16.,top)
        shine *= 1.-.17*spot(r-.52,.07)
        shine = np.clip(shine+ray,.015,1.08)
        iris = dark + (gold-dark)*shine[...,None]
        iris = mix(iris,dark, .86*smooth(.82,.99,r))
        pupil = smooth(.468,.408, r+.006*np.sin(11.*a))
        iris = mix(iris,dark*.79,pupil)
        # No catchlight here. The wet film in ORM and MSK reflects the scene.
        eye = mix(white,iris,smooth(1.024,.963,r))
        eye *= (1.-.34*spot(top,4.4)-.28*spot(low,2.1))[...,None]
        eye += (spot(low-1.3,.85)*arc*(.58+.42*np.sin(x*.213)))[...,None]*[28.,23.,21.]
        base = mix(base,eye,aperture)
        # Fine tapered pigment between the separately modeled lash roots.
        for j in range(31):
            x0 = cx+outer*(-79.+j*5.53+rng.uniform(-1.6,1.6))
            length = rng.uniform(5.5,12.6)*(1.+.30*j/30)
            t = -top / length
            wisp = np.abs(x-x0-outer*(2.4+8.*j/30)*t)
            strength = smooth(1.2,.06,wisp+.54*t)*smooth(0.,.15,t)*smooth(1.,.48,t)
            base = mix(base,dark,.79*strength)
        for j in range(13):
            # Short, broken hairs at the outer lower lid.
            x0 = cx+outer*(12.+5.7*j+rng.uniform(-1.4,1.4))
            t = (-low-2.)/rng.uniform(4.8,10.5)
            delta = np.abs(x-x0-outer*4.*t)
            fine = smooth(1.,.12,delta+.53*t)*smooth(0.,.16,t)*smooth(.97,.41,t)
            base = mix(base,ink,.38*fine)
        d[:] = mix(d,base,frame)
        film = aperture*smooth(-.3,2.,border)
        # Remove the old dark and light islands from the response maps.
        # New reflection, relief and colour all share one continuous outline.
        amount = np.maximum(frame*smooth(-37.,-10.,border),spread)
        mat = np.zeros_like(mask)
        mat[...,0] = 209.*(1.-film)
        mat[...,1] = 255.*film
        mask[:] = mix(mask,mat,amount)
        orm[:] = mix(orm,mix(np.array([235.,120.,0.]),np.array([252.,30.,0.]),film),amount)
        height = (.94*spot(top+4.,3.8) + .86*spot(low+5.,3.7)
                  -.46*spot(fold,2.5) + .53*spot(low+3.,1.6))*arc
        height += .83*aperture*spot(dx,51.)*spot(dy,37.)
        hy,hx = np.gradient(gaussian_filter(height,.86))
        # A slight bulge lets a light move across the lens. More would send the
        # reflection up into the shadow of the lid. Add the slope after
        # filtering, or the lid edge would become a deep step.
        lens = 2.3*np.maximum(0.,1.-(r/1.25)**2)**2
        ly,lx = np.gradient(lens)
        hy,hx = hy+aperture*ly, hx+aperture*lx
        normal = np.stack((hy,hx,np.ones_like(hx)),axis=-1)
        normal /= np.linalg.norm(normal,axis=2,keepdims=True)
        n[:] = mix(n,127.5*(normal+1.),np.maximum(frame*smooth(-36.,-13.,border),spread*.9))
