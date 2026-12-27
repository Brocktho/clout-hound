"""German Shepherd, on the same sheet layout as every other animal.

    blender -b --factory-startup --python make_german_shepherd.py               rebuilds german_shepherd.blend
    blender -b --factory-startup --python make_german_shepherd.py -- --repaint  also resets the paint!

The mesh only carries the breed's outline: back sloping from high shoulders to a low rump, deep chest with a
clear tuck, angled hocks, tall pointed ears, long strong muzzle, bushy tail hanging low. Markings belong on the sheet.
The sheet's "comb" area is the ears (left half inside, right half back), "wing" the front legs, "foot" the paws.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from dog_parts import Sheet, ears, head, leg, mix, part, rgb
from make_chicken import main


def german_shepherd(m):
    return [
        # long head: narrower skull than the Corgi, running into a deep, strong muzzle
        part("head.german_shepherd", (0, -1.20, 2.30), m,
             lambda p: head(p, (-1.66, 2.56, .32, .29), [(-1.48, 2.63, .39, .35), (-1.22, 2.62, .39, .37), (-1.02, 2.45, .34, .36), (-.98, 2.22, .24, .22)],
                            [(.05, .05, .64, .74), (.46, .11, .40, .50)]),
             lambda p: ears(p, [(.05, -1.40, 2.90), (.09, -1.43, 3.16), (.22, -1.40, 3.48), (.26, -1.39, 3.48), (.38, -1.32, 3.10), (.33, -1.24, 2.66)],
                            (.23, -1.28, 2.96), (.22, -1.07, 2.86))),
        # neck: strong and reaching forward
        part("neck.german_shepherd", (0, -.74, 1.76), m,
             lambda p: p.tube("neck", [(-1.20, 2.50, .30, .30), (-1.16, 2.28, .35, .37), (-1.03, 2.03, .42, .46), (-.82, 1.76, .49, .54), (-.40, 1.52, .43, .40)], cap_end=False)),
        # body: deep chest to the elbows, long tuck, and a topline that falls away over the rump
        part("body.german_shepherd", (0, 0, 1.45), m,
             lambda p: p.tube("body", [(-1.02, 1.36, .12, .13), (-.92, 1.37, .34, .38), (-.64, 1.45, .48, .59), (-.20, 1.47, .49, .55), (.24, 1.51, .45, .45),
                                       (.60, 1.50, .41, .37), (.94, 1.41, .43, .39), (1.22, 1.28, .36, .33), (1.38, 1.18, .17, .18)], cap_start=True)),
        part("front_legs.german_shepherd", (.30, -.64, 1.42), m,
             lambda p: leg(p, "wing", [(-.62, 1.80, .08, .20, .28), (-.64, 1.48, .18, .34, .36), (-.62, 1.10, .17, .26, .35), (-.56, .76, .125, .15, .33), (-.55, .44, .10, .11, .32), (-.60, .11, .105, .11, .32)], .03)),
        # back legs: big thigh, then the angled hock set well behind it
        part("back_legs.german_shepherd", (.28, .90, 1.32), m,
             lambda p: leg(p, "leg", [(.92, 1.66, .08, .24, .26), (.92, 1.36, .18, .38, .34), (.86, 1.02, .175, .30, .35), (.98, .76, .125, .19, .33), (1.26, .50, .09, .12, .32), (1.25, .30, .085, .095, .32), (1.18, .11, .10, .105, .32)], .03)),
        # tail: a bushy sabre, hanging to the hocks
        part("tail.german_shepherd", (0, 1.26, 1.34), m,
             lambda p: p.tube("tail", [(1.20, 1.38, .11, .11), (1.46, 1.22, .13, .13), (1.62, .96, .15, .16), (1.72, .70, .13, .14), (1.86, .48, .03, .03)], sides=6)),
    ]


def paint():
    sheet = Sheet(11)
    tan, light, deep = rgb(192, 134, 76), rgb(222, 176, 118), rgb(130, 80, 42)
    black, soot, cream = rgb(36, 30, 30), rgb(66, 54, 48), rgb(226, 200, 160)
    dark, pink = rgb(18, 13, 14), rgb(158, 112, 100)
    furry = lambda c, f: mix(c, light if f > 0 else deep, abs(f) * .28)
    sable = lambda f: mix(black, soot, max(0, f) * .8)

    def body(u, v, f):  # black saddle with a ragged edge, tan sides, pale belly
        edge = .56 - .30 * max(0, .22 - u) * 3 - .22 * max(0, u - .74) * 3
        if v < edge + .03 * math.sin(u * 31) + f * .06:
            return sable(f)
        return furry(mix(tan, cream, (v - .70) * 2.4), f)

    def neck(u, v, f):
        return sable(f) if v < .22 + u * .30 + f * .08 else furry(mix(tan, cream, (v - .6) * 1.4), f)

    def crown(u, v, f):
        return furry(mix(soot, tan, .25 + v * 1.7), f)

    def face(u, v, f):
        x, y = u - .5, v - .5
        side = abs(x)
        if (x / .115) ** 2 + ((y + .075) / .07) ** 2 < 1:  # nose
            return mix(dark, rgb(120, 110, 116), .8 if y < -.105 and side < .045 else 0)
        if (side < .016 and 0 < y < .10) or abs(y - .09 - .25 * side) < .015 and side < .24:
            return tan  # mouth, drawn light so it shows on the mask
        e = math.hypot(side - .30, y + .19)
        if .265 < side < .30 and -.235 < y < -.19:
            return rgb(255, 255, 255)
        if e < .048:
            return dark
        if e < .070:
            return rgb(104, 58, 26)
        if e < .092:
            return dark
        if math.hypot(side - .22, (y + .36) * 1.5) < .06:  # tan brows
            return light
        if math.hypot(x, y + .01) < .31 + f * .015 or side < .07 - y * .1 and y < 0:  # black mask, running up between the eyes
            return sable(f)
        return furry(mix(tan, cream, .35 if y > .1 else 0), f)

    def ear(u, v, f):
        if u < .5:
            return sable(f) if abs(u * 2 - .5) > .35 or v < .22 else mix(pink, tan, max(0, v - .5) * 1.4 + f * .15)
        return mix(sable(f), deep, max(0, v - .6) * 1.3)

    front = lambda u, v, f: furry(mix(tan, light, u * .7), f)
    back = lambda u, v, f: sable(f) if u < .20 + f * .06 and v < .6 else furry(mix(tan, light, u * .7), f)
    paw = lambda u, v, f: black if u < .36 and v < .8 and (abs(v - .28) < .04 or abs(v - .56) < .04) else furry(light, f)
    tail = lambda u, v, f: sable(f) if v < .5 + f * .08 or u > .86 else furry(tan, f)

    sheet.fill("face", face, 3); sheet.fill("head", crown); sheet.fill("comb", ear, 6, True); sheet.fill("body", body, 6); sheet.fill("neck", neck, 6)
    sheet.fill("wing", front); sheet.fill("leg", back, 4); sheet.fill("foot", paw, 3); sheet.fill("tail", tail)
    return sheet.img


if __name__ == "__main__":
    main("german_shepherd", german_shepherd, paint, "german_shepherd_template.png")
