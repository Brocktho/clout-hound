"""Pembroke Corgi, on the same sheet layout as the chicken.

    blender -b --factory-startup --python make_corgi.py               rebuilds corgi.blend
    blender -b --factory-startup --python make_corgi.py -- --repaint  also resets the paint!

The mesh only carries the breed's outline: long and low, stubby legs, big upright ears, fox-like wedge head,
chest ruff, fluffy rump with a nub tail. Markings belong on the sheet.
The sheet's "comb" area is the ears (left half inside, right half back), "wing" the front legs, "foot" the paws.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from dog_parts import Sheet, ears, head, leg, mix, part, rgb
from make_chicken import main


def corgi(m):
    return [
        # wide flat skull narrowing to a pointed muzzle
        part("head.corgi", (0, -1.10, 1.62), m,
             lambda p: head(p, (-1.58, 1.86, .36, .31), [(-1.40, 1.91, .46, .38), (-1.16, 1.89, .45, .39), (-.96, 1.73, .38, .37), (-.92, 1.50, .25, .22)],
                            [(.05, .08, .58, .56), (.33, .11, .34, .36)]),
             lambda p: ears(p, [(.07, -1.30, 2.18), (.13, -1.32, 2.46), (.29, -1.29, 2.74), (.40, -1.27, 2.75), (.52, -1.22, 2.44), (.42, -1.18, 1.98)],
                            (.31, -1.17, 2.24), (.28, -.98, 2.14))),
        # neck: thick, spilling into a ruff that pushes out ahead of the chest
        part("neck.corgi", (0, -.84, 1.12), m,
             lambda p: p.tube("neck", [(-1.12, 1.80, .34, .33), (-1.10, 1.60, .40, .41), (-1.02, 1.36, .49, .50), (-.86, 1.10, .55, .55), (-.50, .90, .47, .40)], cap_end=False)),
        # body: long and level; a barrel ribcage that stays deep well past the elbows, then tucks up at the stomach
        part("body.corgi", (0, 0, .88), m,
             lambda p: p.tube("body", [(-1.12, .78, .13, .13), (-1.00, .79, .38, .36), (-.70, .84, .53, .52), (-.25, .82, .56, .54), (.20, .84, .55, .51), (.60, .91, .50, .43), (.90, .91, .54, .50), (1.22, .92, .49, .47), (1.42, .90, .29, .31)], cap_start=True)),
        part("front_legs.corgi", (.34, -.76, .86), m,
             lambda p: leg(p, "wing", [(-.76, 1.14, .08, .20, .34), (-.76, .90, .19, .33, .40), (-.75, .60, .19, .26, .41), (-.73, .36, .14, .155, .38), (-.76, .11, .125, .13, .38)])),
        part("back_legs.corgi", (.34, .92, .86), m,
             lambda p: leg(p, "leg", [(.92, 1.14, .08, .24, .34), (.92, .88, .21, .40, .42), (.93, .60, .20, .34, .42), (1.05, .38, .13, .17, .38), (1.07, .11, .12, .125, .38)])),
        # tail: just a nub
        part("tail.corgi", (0, 1.20, 1.18), m,
             lambda p: p.tube("tail", [(1.12, 1.18, .17, .15), (1.40, 1.27, .14, .13), (1.53, 1.37, .06, .06)], sides=5)),
    ]


def paint():
    sheet = Sheet()
    coat, light, deep = rgb(204, 122, 54), rgb(234, 164, 92), rgb(138, 74, 34)
    white, dark, pink = rgb(240, 230, 212), rgb(30, 20, 20), rgb(214, 142, 128)

    furry = lambda c, f: mix(c, light if f > 0 else deep, abs(f) * .28)
    snowy = lambda f: mix(white, rgb(196, 176, 150), max(0, -f) * .5)

    def body(u, v, f):  # red back, white belly, pale fluff on the seat
        if v > .74 + .03 * math.sin(u * 25) + f * .05 or u > .93 + f * .03:
            return snowy(f)
        return furry(mix(mix(deep, coat, .45 + v * 1.6), light, max(0, u - .72) * 2), f)

    def neck(u, v, f):  # white ruff wrapping the throat and chest
        return snowy(f) if v > .56 - .10 * u + f * .07 else furry(mix(deep, coat, .5 + v * 2), f)

    def head(u, v, f):
        return snowy(f) if v > .70 + f * .06 else furry(mix(coat, deep, .2 - v * .3), f)

    def face(u, v, f):
        x, y = u - .5, v - .5
        side = abs(x)
        if (x / .10) ** 2 + ((y + .06) / .075) ** 2 < 1:  # nose
            return mix(dark, rgb(120, 110, 116), .8 if y < -.09 and side < .04 else 0)
        if (side < .018 and 0 < y < .10) or abs(y - .09 - .3 * side) < .016 and side < .20:
            return dark  # mouth
        e = math.hypot(side - .30, y + .20)
        if .262 < side < .30 and -.245 < y < -.20:
            return rgb(255, 255, 255)
        if e < .066:
            return dark
        if math.hypot(side - .22, (y + .35) * 1.4) < .05:  # pale brow spots soften the look
            return light
        if side < .05 + max(0, y + .22) * .45 or y > .10 + f * .03:  # blaze widening into a white muzzle and cheeks
            return snowy(f)
        return furry(coat, f)

    def ear(u, v, f):
        if u < .5:  # inside
            edge = abs(u * 2 - .5) > .36 or v < .16
            return furry(coat, f) if edge else mix(pink, white, max(0, v - .55) * 1.5 + f * .12)
        return furry(mix(deep, coat, .2 + v), f)

    front = lambda u, v, f: snowy(f) if u > .50 + f * .05 else furry(mix(coat, light, v * .4), f)
    back = lambda u, v, f: snowy(f) if u > .66 + f * .05 else furry(mix(coat, light, u * .6), f)

    def paw(u, v, f):
        return deep if u < .36 and v < .8 and (abs(v - .28) < .04 or abs(v - .56) < .04) else snowy(f)

    def tail(u, v, f):
        return snowy(f) if v > .6 else furry(mix(coat, light, u), f)

    sheet.fill("face", face, 3); sheet.fill("head", head); sheet.fill("comb", ear, 6, True); sheet.fill("body", body, 6); sheet.fill("neck", neck, 6)
    sheet.fill("wing", front); sheet.fill("leg", back, 4); sheet.fill("foot", paw, 3); sheet.fill("tail", tail)
    return sheet.img


if __name__ == "__main__":
    main("corgi", corgi, paint, "corgi_template.png")
