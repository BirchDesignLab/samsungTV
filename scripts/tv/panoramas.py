"""Rebuild the static Gulf panoramas with Python, Pillow and numpy.
Only the small WebP files ship. Noise, reflections, trees and clouds are
generated here so the 2019 TV doesn't need a shader or a scene graph.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageColor

OUT = Path(__file__).resolve().parents[2] / "shell" / "sky"
W, H, SEA = 1920, 1080, 616
SS = 2
Y, X = np.ogrid[:SEA, :W]
D = (Y / SEA).astype('f')
rng = np.random.default_rng(423)
r = random.Random()


def noise(width, height, shape=(W, SEA)):
    w, h = shape
    tile = rng.normal(size=(max(2, int(h / height)), max(2, int(w / width)))).astype('f')
    return np.asarray(Image.fromarray(tile).resize(shape, Image.Resampling.BICUBIC))


def fbm(w, h, rough=.6, count=7, size=(W, SEA)):
    return sum(rough ** i * noise(w / 2 ** i, h / 2 ** i, size) for i in range(count))


def color(s):
    return np.array(ImageColor.getrgb('#' + s), dtype='f')


def mix(a, b, f):
    return a + (b - a) * np.asarray(f, dtype='f')[..., None]


def saturate(t):
    return np.clip(t, 0, 1)


def image(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype('uint8'))


def glow(x, y, w, h):
    return np.exp(-((X - x) / w)**2 - ((Y - y) / h)**2).astype('f')


mist = fbm(300, 58)
curl = fbm(183, 134, .67, 8)
cloud = fbm(350, 120, .57, 8)
haze = fbm(190, 13, .59, 5)
# zenith, mid, horizon, lit horizon, shadow and sunlight on the clouds,
# haze, near land, leaf, white paint, deck lights, cloud density
PALETTE = {
    'day':   '083972 218ade b4eeff fff4c2 85addd fffefa 86c7d4 0c2539 1d5962 fff9de 0 0.16',
    'gold':  '22205b d66378 ffaf51 fff3a4 744376 ffd18c c96350 180f27 542137 ffbd88 0.65 0.29',
    'dusk':  '060e34 45388e ff806e ffd49d 272061 dc70a0 86436c 060d22 25193e 8c79a2 1 0.24',
    'night': '020719 101b51 255faf 5de3e9 0a1241 5a6eb0 244b85 02081a 0c2044 778bbc 1 0.12',
    'rain':  '101c36 465474 9fbccb fbe4c6 243453 8cabb6 567388 07192c 12323e a6c6d3 0.6 0.72',
}


def atmosphere(name, palette):
    zen, mid, low, sun, shade, highlight = palette[:6]
    night = name == 'night'
    storm = name == 'rain'
    s = mix(zen, mid, D**1.34)
    s = mix(s, low, D**4)
    s = s + np.zeros((1, W, 1), dtype='f')
    s = mix(s, sun, glow(1260, 646, 540, 198 if not night else 131) * .97)
    s += glow(426, 515, 505, 180)[..., None] * color('592456') * (.9 if night else .25)
    if night or name == 'dusk':
        # A dust lane and high-stellar-density band curving over the left bank.
        t = (X - 354 - Y * .62 - Y**2 * .00096 + 29 * curl + 25 * mist).astype('f')
        band = np.exp(-(t / 219)**2)
        core = np.exp(-(t / 107)**2)
        gas = np.maximum(.04, .75 + .53 * curl + .16 * mist + .1 * haze)
        shadow = 1 - .86 * np.exp(-((t + 27 + 37 * cloud) / 34)**2)
        stars = np.random.default_rng(85)
        power = (1 - D ** 3) * (1 if night else .16)
        field = band * power * gas * shadow
        s += field[..., None] * color('20377f')
        s += (core * field * (.3 + D) * gas)[..., None] * color('593237')
        s += (np.exp(-((t + 190) / 165)**2) * power * gas)[..., None] * color('0e4151')
        sparkle = np.power(stars.random((SEA, W), dtype='f'), 68)
        s += (sparkle * (.06 + 1.18 * core + .6 * band) * power * shadow)[..., None] * color('7786a5')
        n = 2300
        x, y = stars.integers(2, W-2, n), stars.integers(2, SEA-12, n)
        l = (stars.random(n) ** 5 * 185 + 30) * power[y, 0]
        s[y, x] += l[:, None]
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            s[y + dy, x + dx] += (l**2 / 650)[:, None]
        for x, y in [(158, 218), (527, 150), (637, 341), (1489, 90), (1820, 292), (1401, 372), (1172, 83)]:
            star = 1.6*glow(x, y, 1.5, 1.5) + .52*(glow(x, y, .62, 9)+glow(x, y, 8, .6)) + .26*glow(x, y, 9, 9)
            s += (star * power)[..., None] * color('cbf3ff')
    density = float(PALETTE[name].split()[-1])
    # A wind-sheared high layer, a dense billowing rim along the horizon
    # and narrow cirrus that catch the last warm light.
    for layer, size, relief in [(mist, .7, .36), (cloud, 1., 1.), (haze, .35, .53)]:
        if layer is cloud:
            f = layer * .61 + .15 * curl + .54 * (np.abs(X - 980) / 940) ** 1.5
            f += (D - .85) * 4.35 - .87 + density
            if storm:
                f += 1.62 * (1 - D) + .4
        elif layer is mist:
            f = layer * .54 - 1.17 + density + (D - .4) * .7
        else:
            f = layer * .56 - 1.58 + density + D**3 * 1.15
        alpha = saturate(f * 3) * saturate((1 - D) * 14) * size
        light = saturate(.46 + f * -.58 + .28 * layer + .2 * np.roll(layer, -6, axis=0) -
                         .62 * np.roll(f, -9, axis=0) + D**2 * .43)
        if name == 'day':
            light = saturate(.98 - f * .36 + .15 * curl)
        if night:
            alpha *= .68
            light *= .52
        lit = mix(shade, highlight, light * relief)
        s = mix(s, lit, alpha)
    s += rng.normal(scale=1.15, size=(SEA, W, 1)).astype('f')
    return image(s)


def sea(sky):
    # Reflect the coast in perspective. Stretch the waves toward the viewer.
    size = (W, H - SEA)
    turbulence = fbm(34, 2.3, .61, 5, size) + .44 * fbm(108, 5.6, .57, 4, size)
    j, i = np.ogrid[0:H-SEA, 0:W]
    dist = j / (H - SEA)
    dy = j * 1.10 + turbulence * (2.1 + 52 * dist) + dist * 76
    dx = np.roll(turbulence, 30, axis=1) * (4 + dist * 23)
    sea = np.asarray(sky)[(SEA-1-np.abs(dy)).clip(0, SEA-1).astype(int),
                          (i + dx).clip(0, W-1).astype(int)].astype('f')
    sea = sea * (.79 - .51 * dist)[..., None]
    sea += (turbulence * 5.6)[..., None]
    return mix(sea, color('020817'), saturate(dist * 1.14) ** .85)


def panorama(name):
    parts = PALETTE[name].split()
    palette = [color(c) for c in parts[:10]]
    zen, mid, low, sun, shade, highlight, haze, land, leaf, wall = palette
    lamps = float(parts[10])
    sky = atmosphere(name, palette)
    r.seed(633)
    layer = Image.new('RGBA', (W*SS, H*SS))
    pen = ImageDraw.Draw(layer)
    lights = []

    def rgb(c):
        return tuple(np.clip(c, 0, 255).astype(int)) if isinstance(c, np.ndarray) else c

    def line(coords, c, w=1):
        pen.line([round(a * SS) for a in coords], fill=rgb(c), width=max(1, round(w*SS)), joint="curve")

    def poly(coords, c):
        pen.polygon([round(a * SS) for a in coords], fill=rgb(c))

    def box(x, y, w, h, c):
        pen.rectangle([int(a * SS) for a in [x, y, x+w, y+h]], fill=rgb(c))

    def dot(x, y, w, h, c):
        pen.ellipse([int(a * SS) for a in [x-w, y-h, x+w, y+h]], fill=rgb(c))

    bulb = rgb(mix(leaf, color('fff2be'), lamps))

    def light(x, y, radius, strength=1.):
        if lamps:
            lights.append((x, y, radius, strength * lamps))
            dot(x, y, radius, radius, bulb)

    # Distant inlets and the high span of the causeway.
    for base, tint, height in [(599, .64, 25), (610, .4, 26), (616, .16, 20)]:
        for i in range(-10, W+10):
            h = height * (.39 + .29*math.sin(i*.007+base) + .19*math.sin(i*.043) + r.random()*.23)
            h = max(0, h) * min(1, abs(i-1000)/670)
            box(i, base-h, 1, SEA-base+h, mix(haze, low, tint))
    far = mix(haze, land, .44)
    for x in range(964, 1780, 2):
        y = 615 - 9 * min(1, (x - 964) / 210) - (1 + math.cos(min(math.pi, abs(x-1344)*.017))) * 11
        box(x, y, 2, 2.5, far)
        if x % 26 == 0:
            box(x, y, 2, SEA-y, far)
            line([x, y, x, y-5, x+2, y-6], far, .7)
            light(x+2, y-6, .9)
    for _ in range(145):
        x = r.uniform(566, 1450)
        light(x, 614-r.random()*3, r.uniform(.4,1.4), .56)
    # Lighthouse, white stone and slate stripes, lantern room with gallery.
    x = 1652
    slate = mix(land, leaf, .5)
    poly([x-34,648,x-18,459,x+18,459,x+34,648], wall)
    poly([x+4,459,x+18,459,x+34,648,x+6,648], mix(wall, slate, .54))
    for y, half in [(493,21),(560,27)]:
        poly([x-half,y,x+half,y,x+half+3,y+29,x-half-3,y+29], slate)
    for y in range(474, 613, 34):
        box(x-7,y,5,10,slate)
        light(x-5, y+5, 1.8, .53)
    box(x-24, 454, 48, 8, slate)
    box(x-30, 450, 60, 4, land)
    box(x-16, 424, 32, 26, slate)
    box(x-13, 427, 26, 20, mix(wall,color('ffde93'),lamps))
    for j in range(-2,3):
        box(x+6*j, 427, 1, 20, land)
    for j in range(-4,5):
        box(x+j*7, 438, 1, 12, land)
    box(x-28,438,56,1,land)
    poly([x-22,424,x-7,413,x,406,x+7,413,x+22,424],land)
    box(x-1,388,2,23,land)
    dot(x,401,3,3,land)
    light(x,437,5,1.4)

    def house(x, y, w, h):
        box(x,y,w,h,slate)
        box(x,y,w*.33,h,mix(leaf, wall, .64))
        poly([x-6,y,x+w*.16,y-h*.52,x+w*.84,y-h*.52,x+w+6,y+1],land)
        poly([x,y,x+w*.16,y-h*.46,x+w*.33,y],wall)
        box(x+w*.76,y-h*.69,6,h*.45,slate)
        for i in (1, 3, 4, 5):
            a = x+w*i/6-3
            box(a,y+6,6,9,land)
            if lamps:
                box(a+1,y+7,4,7,mix(land,color('ffba60'),lamps))
                light(a+3,y+10,1.6,.71)

    house(1536,604,95,39)
    house(1681,596,130,51)
    poly([1430,646,1520,634,1784,630,1920,588,1920,650],slate)
    for i in range(300):
        x = r.uniform(1430, 1940)
        h = max(0, x-1710)*.38 + r.random()*19
        y = 647 - h
        if x < 1540:
            y -= (1540 - x) * .22
        dot(x,y,6,6,slate)
        box(x,y,5,649-y,slate)
    for i in range(90):
        x = r.uniform(1420, 1960)
        dot(x,644+r.uniform(-3,8),r.uniform(8,38),r.uniform(2,11),land)
    # Pier and boathouse, reflected in warm pools of light.
    house(438,612,94,32)
    for x in range(80, 656, 21):
        t = (x-80)/576
        y = 709-75*t
        box(x,y,6-3*t,33-15*t,land)
        if x % 3 == 2:
            box(x, y-20, 2, 22, land)
    poly([60,706,660,630,660,637,60,722],land)
    line([60,691,660,616],land,1.6)
    for x in range(216, 657, 87):
        y = 709-75*(x-80)/576
        box(x-1,y-32,3,32,land)
        light(x,y-34,2.4)
    # Peninsulas, foreground rocks and grasses.
    poly([0,711,300,708,399,722,310,747,0,799],land)
    for i in range(440):
        x = r.uniform(-50, 407)
        y = 734 - x*.06 + 6*math.sin(x*.036) + r.uniform(0,16)
        dot(x,y,r.uniform(5,36),r.uniform(5,19),land)
        line([x,y,x+r.uniform(-16,14),y-r.uniform(4,44)],land,r.uniform(1,3))

    # Live oak. Hand-placed main boughs fork into recursively tapered limbs.
    def foliage(x, y, radius):
        for i in range(18):
            a = r.random()*math.pi*2
            px = x+math.cos(a)*radius*r.random()
            py = y+math.sin(a)*radius*.5*r.random()
            w = radius*r.uniform(.2,.52)
            tint = mix(land,leaf,r.random()*.55)
            dot(px,py,w,w*.48,tint)
            for _ in range(12):
                xx, yy = r.uniform(-1,1), r.uniform(-.75,.75)
                dot(px+xx*w,py+yy*w,r.uniform(1,5),r.uniform(.5,3),tint)
            if i == 0:
                for j in range(7):
                    u = px+r.uniform(-12,12)
                    length = r.random()*86+12
                    line([u,py,u+3,py+length*.56,u-1,py+length], mix(land,leaf,.4),r.uniform(.5,2.3))

    def limb(x, y, angle, length, w, n):
        for j in range(4):
            ang = angle + r.uniform(-.42,.42)
            x1, y1 = x+math.cos(ang)*length/4, y+math.sin(ang)*length/4
            line([x,y,x1,y1],land,w)
            dot(x,y,w/2,w/2,land)
            w *= .88
            x,y = x1,y1
            if j == 1 and n:
                limb(x,y,angle-r.uniform(.22,1.2),length*.61,w*.73,n-1)
        if n:
            for turn in (-.42,.38):
                limb(x,y,angle+turn,length*r.uniform(.49,.76),w,n-1)
        else:
            foliage(x,y,r.uniform(22,51))

    poly([-30,742,30,653,51,548,14,430,120,515,140,642,190,735],land)
    for angle,length,width in [(-2.1,148,64),(-1.53,135,64),(-1.03,164,57),(-.52,213,44),(-.18,197,37),(.03,145,30)]:
        limb(88,539,angle,length,width,3)

    coast = layer.resize((W,H), Image.Resampling.LANCZOS)
    base = Image.new('RGB', (W,H))
    base.paste(sky)
    base.paste(coast, mask=coast)
    water = sea(base.crop((0,0,W,SEA)))
    # Broken reflections from near objects below the skyline.
    a = np.asarray(base)
    j,i = np.ogrid[SEA:H,:W]
    surface = np.where(i<665, 744-i*.143, np.where(i>1400, 656, SEA))
    jitter = fbm(25, 2, count=4, size=(W,H-SEA))
    yy = (2*surface-j + jitter*(2 + (j-SEA)*.085)).clip(0,H-1).astype(int)
    alpha = np.asarray(coast)[yy, (i + jitter * 7).clip(0,W-1).astype(int), 3]/255
    water = mix(water, a[yy,i].astype('f')*.58, alpha*saturate(1-(j-surface)/165)*.65*(j>surface))
    base.paste(image(water), (0,SEA))
    base.paste(coast, mask=coast)
    bloom = np.asarray(base).astype('f')
    for x,y,radius,strength in lights:
        # A nearer building, tree or bank can cover a lamp drawn earlier.
        # Test its center before antialiasing, using the original paint color.
        # A hidden bulb casts neither a halo nor a streak on the water.
        if layer.getpixel((int(x * SS), int(y * SS)))[:3] != bulb:
            continue
        x, y = int(x), int(y)
        extent = int(radius * 10)
        head = max(0,x-extent)
        area = bloom[y-extent:y+extent,head:x+extent]
        dy,dx = np.ogrid[:area.shape[0],:area.shape[1]]
        falloff = np.exp(-np.hypot(dy-extent,dx+head-x)/(radius*2.45))
        area += falloff[...,None]*strength*color('ffa547')
        if y > 570:
            y0 = (747-x*.143 if x<665 else 659 if x>1430 else SEA)
            for _ in range(38):
                depth = r.random()**2 * radius*60
                sy = int(y0+depth)
                sx = int(x + r.uniform(-1,1)*(radius*2+depth*.06))
                width = int(1+r.random()*(2+depth*.08))
                bloom[sy:sy+1, max(0,sx-width):sx+width] += color('ff953e')*strength*r.uniform(.08,.45)*math.exp(-depth/62)
    image(bloom).save(OUT / (name + '.webp'), quality=90, method=5)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for scene in PALETTE:
        panorama(scene)
