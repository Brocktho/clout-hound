"""Minimal dog, on the same sheet layout as the chicken.

    blender -b --factory-startup --python make_dog.py               rebuilds dog.blend
    blender -b --factory-startup --python make_dog.py -- --repaint  also resets the paint!

The sheet's "comb" area is the ears, "wing" the front legs and "foot" the paws.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Vector
from make_chicken import Part, SHEET, SIZE, main, uv


def dog(material):
    out = []
    # head: the pug's blunt capsule, with the middle of the flat face pulled out into a muzzle
    p = Part()
    mid, size = Vector((0, -1.52, 2.42)), .32
    ring = p.tube("head", [(mid.y, mid.z, size, size), (-1.28, 2.47, .40, .40), (-1.02, 2.42, .40, .41), (-.82, 2.24, .36, .38), (-.80, 2.00, .23, .22)])[0]
    base = [mid + (q - mid) * .62 + Vector((0, -.03, -.06)) for q in ring]
    nose = [mid + Vector((q.x * .48, -.28, (q.z - mid.z) * .42 - .08)) for q in ring]
    spot = lambda q, k: uv("face", .5 + (q.x / size) * .5 * k, .5 - ((q.z - mid.z) / size) * .5 * k)
    loops = [(ring, 1), (base, .62), (nose, .40)]
    for (a, sa), (b, sb) in zip(loops, loops[1:]):
        for k in range(8):
            n = (k + 1) % 8
            p.face([a[n], a[k], b[k], b[n]], [spot(ring[n], sa), spot(ring[k], sa), spot(ring[k], sb), spot(ring[n], sb)])
    p.face(nose[::-1], [spot(q, .40) for q in ring[::-1]])
    for d in (1, -1):  # floppy ears: one trimmed card each
        p.card("comb", [(.27 * d, -1.44, 2.82), (.27 * d, -1.02, 2.82), (.58 * d, -.98, 2.20), (.58 * d, -1.44, 2.20)],
               [(.18, 0), (.82, 0), (.95, .3), (.99, .62), (.88, .86), (.62, 1), (.38, 1), (.12, .86), (.01, .62), (.05, .3)])
    out.append(p.finish("head.dog", (0, -1.0, 2.20), material))

    p = Part()  # neck: widens all the way into the shoulders, like the pug's hood
    p.tube("neck", [(-1.12, 2.32, .32, .32), (-1.02, 2.10, .37, .39), (-.84, 1.86, .45, .49), (-.58, 1.63, .53, .56), (-.24, 1.38, .44, .38)], cap_end=False)
    out.append(p.finish("neck.dog", (0, -.62, 1.68), material))

    p = Part()  # body: deep chest, tucked belly, back sloping down to a round rump
    p.tube("body", [(-.88, 1.24, .12, .12), (-.79, 1.26, .36, .36), (-.54, 1.39, .55, .60), (-.10, 1.45, .55, .57), (.42, 1.48, .50, .50), (.86, 1.46, .48, .47), (1.16, 1.40, .37, .38), (1.30, 1.36, .15, .17)], cap_start=True)
    out.append(p.finish("body.dog", (0, 0, 1.45), material))

    def leg(name, area, rings, joint):
        """A thigh that starts inside the body and swells just past its side, so it grows out of it."""
        p = Part()
        p.tube(area, rings, sides=8, cap_end=False)
        y, x = rings[-1][0], rings[-1][4]
        p.tube("foot", [(y - .27, .07, .085, .06, x), (y - .14, .10, .135, .10, x), (y + .12, .12, .125, .12, x)], sides=6, cap_start=True)
        for v in p.verts:
            v.z = max(v.z, 0)
        out.append(p.finish(name, joint, material))

    leg("front_legs.dog", "wing", [(-.60, 1.78, .08, .20, .32), (-.60, 1.46, .21, .36, .39), (-.58, 1.10, .21, .29, .37), (-.54, .78, .15, .18, .34), (-.50, .46, .115, .125, .33), (-.54, .12, .11, .12, .33)], (.34, -.60, 1.45))
    leg("back_legs.dog", "leg", [(.84, 1.72, .08, .24, .28), (.86, 1.40, .20, .36, .36), (.84, 1.06, .19, .29, .36), (.94, .76, .13, .17, .33), (1.10, .50, .10, .115, .32), (1.05, .12, .10, .115, .32)], (.32, .86, 1.42))

    p = Part()
    p.tube("tail", [(1.02, 1.60, .12, .12), (1.34, 1.76, .10, .10), (1.52, 2.02, .07, .07), (1.50, 2.30, .02, .02)], sides=5)
    out.append(p.finish("tail.dog", (0, 1.12, 1.62), material))
    return out


def paint():
    rng = np.random.default_rng(7)
    img = np.zeros((SIZE, SIZE, 4))
    V = lambda *c: np.array(c) / 255
    coat, light, deep = V(190, 124, 66), V(222, 166, 104), V(112, 66, 38)
    cream, dark, pink = V(240, 224, 196), V(30, 20, 20), V(206, 116, 116)
    mix = lambda a, b, t: a + (b - a) * max(0, min(1, t))

    # short fur strokes: noise smeared along the direction the fur lies
    def strokes(h, w, length, across=False):
        n = rng.random((h + length, w + length))
        n = sum(n[k:k + h, :w] if across else n[:h, k:k + w] for k in range(length)) / length
        return (n - n.mean()) / (n.std() * 2.2)

    def fill(area, fn, length=5, across=False):
        x, y, w, h = SHEET[area]
        fur = strokes(h, w, length, across)
        for j in range(h):
            for i in range(w):
                c = fn((i + .5) / w, (j + .5) / h, fur[j, i])
                if c is not None:
                    img[y + j, x + i] = [*np.clip(c, 0, 1), 1]

    def furry(base, f):
        return mix(base, light if f > 0 else deep, abs(f) * .32)

    def body(u, v, f):  # darker saddle, pale belly
        c = mix(deep, coat, .35 + v * 1.9)
        edge = .72 + .05 * math.sin(u * 21) + f * .05
        return furry(mix(coat, cream, .85) if v > edge else c, f)

    def neck(u, v, f):  # v=0 is the back of the neck, v=1 the throat
        return furry(cream if v > .66 + f * .06 else mix(deep, coat, .35 + v * 2), f)

    def head(u, v, f):
        return furry(mix(cream, coat, .15) if v > .74 + f * .05 else mix(coat, deep, .25 - v * .3), f)

    def face(u, v, f):
        x, y = u - .5, v - .5
        side = abs(x)
        if (x / .115) ** 2 + ((y + .065) / .075) ** 2 < 1:  # nose
            return mix(dark, V(120, 110, 116), .8 if y < -.09 and side < .05 else 0)
        if (side < .018 and 0 < y < .11) or abs(y - .10 - .35 * side * (1 if side < .1 else .2)) < .016 and side < .20:
            return dark  # mouth
        e = math.hypot(side - .265, y + .185)
        if side - .265 < -.005 and side > .22 and -.235 < y < -.20:
            return V(255, 255, 255)
        if e < .068:
            return dark
        if e < .092:
            return deep
        if math.hypot(side - .235, (y + .33) * 1.6) < .06:  # eyebrow dots
            return cream
        if math.hypot(x * .95, y - .05) < .31 or side < .055:  # muzzle and blaze
            return furry(mix(cream, coat, .12 if y > .16 else 0), f * .6)
        return furry(coat, f)

    def ear(u, v, f):
        half = .47 * math.sin(math.pi * min(1, .22 + v * .55)) if v < .6 else .47 * math.sqrt(max(0, 1 - ((v - .6) / .39) ** 2))
        if abs(u - .5) > half:
            return None
        return furry(mix(deep, dark, .15 + v * .35), f)

    def leg(u, v, f):  # cream sock
        return furry(cream if u > .66 + f * .04 else mix(coat, deep, .2 - u * .2), f)

    def paw(u, v, f):
        if u < .36 and v < .8 and (abs(v - .28) < .04 or abs(v - .56) < .04):
            return deep
        return furry(cream if v < .82 else pink, f * .6)

    def tail(u, v, f):
        return furry(cream if u > .74 + f * .05 else mix(deep, coat, .3 + v), f)

    fill("face", face, 3); fill("head", head); fill("comb", ear, 6, True); fill("body", body, 6); fill("neck", neck, 6)
    fill("wing", leg); fill("leg", leg, 4); fill("foot", paw, 3); fill("tail", tail)
    return img


if __name__ == "__main__":
    main("dog", dog, paint, "dog_template.png")
