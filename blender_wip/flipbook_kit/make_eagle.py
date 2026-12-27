"""Bald eagle, on the same sheet layout as every other animal.

    blender -b --factory-startup --python make_eagle.py               rebuilds eagle.blend
    blender -b --factory-startup --python make_eagle.py -- --repaint  also resets the paint!

Outline: chest up and tail down (the chicken is the reverse), smooth flat head, heavy hooked beak, wings folded past
the tail, feathered trousers, big talons. The sheet's "comb" area is unused.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from mathutils import Vector
from dog_parts import Sheet, mix, part, rgb
from make_chicken import main, uv


def head(p):
    mid, w, h = Vector((0, -1.00, 2.58)), .23, .22
    ring = p.tube("head", [(mid.y, mid.z, w, h), (-.82, 2.63, .28, .27), (-.60, 2.60, .28, .28), (-.48, 2.44, .25, .26), (-.46, 2.26, .19, .20)])[0]
    spot = lambda q, k: uv("face", .5 + (q.x / w) * .5 * k, .5 - ((q.z - mid.z) / h) * .5 * k)
    base = [Vector((q.x * .56, mid.y - .05, mid.z - .04 + (q.z - mid.z) * .58)) for q in ring]
    beak = [Vector((q.x * .34, mid.y - .23, mid.z - .06 + (q.z - mid.z) * .50)) for q in ring]
    hook = Vector((0, mid.y - .33, mid.z - .29))
    loops = [(ring, 1), (base, .52), (beak, .34)]
    for (a, sa), (b, sb) in zip(loops, loops[1:]):
        for k in range(8):
            n = (k + 1) % 8
            p.face([a[n], a[k], b[k], b[n]], [spot(ring[n], sa), spot(ring[k], sa), spot(ring[k], sb), spot(ring[n], sb)])
    for k in range(8):  # the beak's end turns down into the hook
        n = (k + 1) % 8
        p.face([beak[n], beak[k], hook], [spot(ring[n], .34), spot(ring[k], .34), uv("face", .5, .58)])


def wing(p):  # a big card folded along the side, its long feathers reaching past the tail
    rows = [(0, [(0, .36, -.54, 1.84), (.5, .33, .02, 1.78), (1, .16, .66, 1.40)]),
            (.42, [(0, .50, -.60, 1.52), (.5, .57, .04, 1.42), (1, .34, .88, 1.16)]),
            (1, [(.06, .44, -.40, 1.14), (.5, .53, .24, 1.02), (1, .20, 1.46, .76)])]
    for (v1, a), (v2, b) in zip(rows, rows[1:]):
        for k in (0, 1):
            quad = [(v1, a[k]), (v1, a[k + 1]), (v2, b[k + 1]), (v2, b[k])]
            p.face([q[1:] for _, q in quad], [uv("wing", q[0], v) for v, q in quad])


def leg(p):  # shaggy trousers, bare shin, spread talons
    rim = p.tube("leg", [(.06, 1.28, .20, .30, .27), (.10, .94, .20, .27, .29), (.17, .60, .14, .16, .29), (.17, .48, .07, .075, .28), (.12, .04, .065, .07, .27)], sides=6, cap_end=False)[0]
    for k in range(6):
        n = (k + 1) % 6
        p.face([rim[n], rim[k], (.14, .06, 1.52)], [uv("leg", 0, 1 - abs(1 - 2 * q / 6)) for q in (k + 1, k, k + .5)])
    ridge = lambda v: .02 + .18 * v / .66 if v < .66 else .20 - .14 * (v - .66) / .34
    for side in (1, -1):
        for shape in ([(0, 0), (.10, 0), (.14, .28), (.36, .08), (.46, .18), (.16, .66), (0, .66)], [(0, .66), (.16, .66), (.10, .98), (0, .98)]):
            p.face([(.27 + d * side * .60, -.46 + v * .80, ridge(v) * (1 - 1.9 * d)) for d, v in shape], [uv("foot", .5 + d * side, v) for d, v in shape])


def tail(p):  # a wedge fan, roofed along the middle so it shows from the side
    fan = [(0, 0), (1, 0), (.94, .20), (.98, .32), (.90, .52), (.94, .66), (.84, .84), (.87, 1), (0, 1)]
    for d in (1, -1):
        p.card("tail", [(0, .56, 1.30), (0, 1.62, .90), (.40 * d, 1.56, .72), (.17 * d, .62, 1.10)], fan)


def eagle(m):
    return [
        part("head.eagle", (0, -.64, 2.40), m, head),
        part("neck.eagle", (0, -.44, 1.82), m,
             lambda p: p.tube("neck", [(-.68, 2.56, .24, .25), (-.68, 2.34, .29, .30), (-.63, 2.10, .37, .40), (-.50, 1.84, .46, .49), (-.18, 1.54, .43, .34)], cap_end=False)),
        part("body.eagle", (0, 0, 1.4), m,
             lambda p: p.tube("body", [(-.80, 1.62, .11, .12), (-.69, 1.61, .35, .37), (-.40, 1.53, .50, .54), (.02, 1.41, .50, .53), (.42, 1.24, .39, .37), (.76, 1.12, .24, .21), (.98, 1.05, .07, .07)], cap_start=True)),
        part("front_legs.eagle", (.46, -.34, 1.66), m, wing),
        part("back_legs.eagle", (.27, .10, 1.22), m, leg),
        part("tail.eagle", (0, .76, 1.14), m, tail),
    ]


def paint():
    sheet = Sheet(5)
    brown, light, dark = rgb(92, 62, 42), rgb(140, 102, 68), rgb(46, 32, 28)
    white, shade = rgb(242, 238, 228), rgb(192, 184, 178)
    yellow, amber, black = rgb(246, 190, 48), rgb(206, 126, 24), rgb(22, 16, 16)
    snowy = lambda f: mix(white, shade, max(0, -f) * .8)

    def feathers(u, v, f, across, down):  # overlapping, each with a pale rim
        row = int(v * down)
        x, y = (u * across + row % 2 * .5) % 1 - .5, v * down % 1
        d = (x * 2) ** 2 * .7 + y * .75
        return mix(light, brown, .2 + f * .2) if d > .88 else mix(dark, brown, .45 + d * .6 + f * .15)

    body = lambda u, v, f: feathers(u, v, f, 9, 8)
    crown = lambda u, v, f: snowy(f)

    def neck(u, v, f):  # white hackles ending in a ragged edge over the brown
        return snowy(f) if u < .50 + .07 * math.sin(v * 44) + f * .05 else feathers(u, v, f, 6, 8)

    def face(u, v, f):
        x, y = u - .5, v - .5
        side = abs(x)
        if math.hypot(x, y) < .265:  # beak
            if abs(y - .085 - side * .25) < .014:
                return rgb(120, 66, 14)  # mouth
            if abs(side - .07) < .02 and abs(y + .10) < .018:
                return rgb(120, 66, 14)  # nostril
            return mix(yellow, amber, max(0, y + .02) * 4 + f * .08)
        e = math.hypot(side - .325, y + .12)
        if y < -.165 - (side - .3) * .45:  # flat, angled eyelid: stern without a brow
            return snowy(f)
        if e < .034:
            return black
        if e < .068:
            return yellow
        if e < .086:
            return black
        return snowy(f)

    def wing(u, v, f):
        if v > .93 - .07 * abs(math.sin(u * math.pi * 5)):
            return None
        if v < .46:
            return feathers(u, v, f, 6, 9)
        lane = (v - .46) * 9 + u * .8  # long flight feathers, running back along the wing
        return light if lane % 1 < .16 else mix(dark, brown, .35 - u * .3 + f * .12)

    def leg(u, v, f):
        if u < .56 + f * .05:
            return feathers(u, v, f, 5, 6)
        return mix(yellow, amber, (.8 if int(u * 24) % 2 else .1) + f * .1)

    def foot(u, v, f):
        for a, l in ((-.58, .64), (0, .66), (.58, .64), (math.pi, .30)):  # toes, each ending in a black talon
            dx, dy = u - .5, .66 - v
            along, across = dx * math.sin(a) + dy * math.cos(a), abs(dx * math.cos(a) - dy * math.sin(a))
            if -.03 < along < l and across < .105 - along * .06:
                return black if along > l - .15 else mix(yellow, amber, .7 if int(along * 26) % 3 == 0 else .1)
        return None

    def tail(u, v, f):
        return mix(dark, brown, .5) if u < .16 + f * .04 else shade if v * 4 % 1 < .13 else snowy(f)

    sheet.fill("face", face, 2); sheet.fill("head", crown); sheet.fill("body", body); sheet.fill("neck", neck)
    sheet.fill("wing", wing); sheet.fill("leg", leg); sheet.fill("foot", foot, 2); sheet.fill("tail", tail)
    return sheet.img


if __name__ == "__main__":
    main("eagle", eagle, paint, "eagle_template.png")
