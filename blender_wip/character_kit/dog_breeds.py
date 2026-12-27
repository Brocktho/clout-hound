"""Dog breeds: one adjustable dog, one settings block per breed. Add a breed by adding a block.

Lengths are before `size` is applied. Widths/heights are radii.
"""
import math
from mathutils import Vector
from make_parts import Part, material

DEFAULTS = dict(
    size=1.0, length=1.15, chest=(.52, .6), waist=(.42, .44), hips=(.44, .48),
    leg=1.2, rear=0.0, leg_r=.15, paw=.3,             # rear: extra back leg length (negative = sloping back)
    neck=(.45, .6), neck_r=(.42, .34),                # neck: (forward, up)
    skull=(.44, .42, .42), snout=(.55, .22, .19), snout_z=-.08, eye=.14, eye_z=.34,
    ears="floppy", ear=(.17, .5), ear_x=.72, tail="long", ruff=0.0,
    coat=(.6, .4, .2), light=(.9, .78, .58), dark=(.1, .08, .07),
    skull_marks=None, snout_mat="light", body_marks=None, neck_marks=None, leg_marks=None, extras=())

# Markings are lists of (colour, test); test gets a face's centre and normal, scaled so the part spans about -1..1
BREEDS = {
    "bulldog": dict(
        size=.92, length=1.0, chest=(.76, .66), waist=(.55, .5), hips=(.5, .48), leg=.78, leg_r=.21, paw=.38,
        neck=(.4, .3), neck_r=(.56, .5), skull=(.6, .47, .42), snout=(.26, .44, .25), snout_z=-.1, eye=.13, eye_z=.22,
        ears="rose", ear=(.15, .2), ear_x=.8, tail="nub", coat=(.72, .47, .27), light=(.93, .88, .8),
        body_marks=[("light", lambda c, n: c.z < -.25 or c.y < -.75)], neck_marks=[("light", lambda c, n: n.y < -.2)],
        skull_marks=[("light", lambda c, n: abs(c.x) < .2 and c.z > 0)], leg_marks=[("light", lambda c, n: c.z < -.35)],
        extras=("jowls", "underbite", "collar")),
    "rottweiler": dict(
        size=1.12, length=1.18, chest=(.62, .68), waist=(.52, .54), hips=(.52, .54), leg=1.18, leg_r=.19, paw=.36,
        neck=(.45, .55), neck_r=(.5, .42), skull=(.52, .46, .44), snout=(.45, .27, .22), eye=.12,
        ears="floppy", ear=(.17, .32), ear_x=.78, tail="long", coat=(.09, .08, .09), light=(.62, .33, .12), dark=(.03, .03, .03),
        body_marks=[("light", lambda c, n: c.y < -.7 and c.z < .1)], leg_marks=[("light", lambda c, n: c.z < -.45)],
        skull_marks=[("light", lambda c, n: c.z < -.3 and c.y < .2)], extras=("brows",)),
    "german_shepherd": dict(
        size=1.1, length=1.3, chest=(.48, .6), waist=(.4, .44), hips=(.44, .48), leg=1.3, rear=-.22, leg_r=.15,
        neck=(.45, .72), neck_r=(.46, .36), skull=(.42, .4, .44), snout=(.66, .2, .17), snout_mat="dark", eye=.12,
        ears="erect", ear=(.17, .56), ear_x=.55, tail="brush", ruff=.08, coat=(.7, .45, .2), light=(.82, .62, .36),
        body_marks=[("dark", lambda c, n: c.z > .1 and c.y > -.72)], neck_marks=[("dark", lambda c, n: n.y > .3)],
        skull_marks=[("dark", lambda c, n: c.y < -.6 or (c.z > .6 and c.y > 0))]),
    "corgi": dict(
        size=.8, length=1.45, chest=(.56, .56), waist=(.5, .48), hips=(.54, .52), leg=.52, leg_r=.17, paw=.3,
        neck=(.4, .5), neck_r=(.48, .38), skull=(.46, .42, .42), snout=(.46, .2, .17), eye=.14,
        ears="erect", ear=(.22, .56), ear_x=.66, tail="nub", ruff=.08, coat=(.86, .5, .18), light=(.96, .93, .87),
        body_marks=[("light", lambda c, n: c.z < -.4 or c.y < -.7)], neck_marks=[("light", lambda c, n: n.y < .1)],
        skull_marks=[("light", lambda c, n: (abs(c.x) < .2 and c.z > 0 and c.y < .2) or c.z < -.4)],
        leg_marks=[("light", lambda c, n: c.z < -.3)]),
    "chihuahua": dict(
        size=.52, length=.98, chest=(.42, .46), waist=(.34, .34), hips=(.36, .38), leg=1.12, leg_r=.1, paw=.22,
        neck=(.3, .62), neck_r=(.32, .28), skull=(.56, .54, .46), snout=(.28, .19, .15), snout_z=-.2, eye=.24, eye_z=.12,
        ears="erect", ear=(.3, .8), ear_x=.85, tail="whip", coat=(.82, .62, .38), light=(.95, .87, .72),
        body_marks=[("light", lambda c, n: c.z < -.35)], skull_marks=[("light", lambda c, n: c.z < -.4)], extras=("splay",)),
    "shiba": dict(
        size=.86, length=1.1, chest=(.52, .56), waist=(.46, .46), hips=(.48, .5), leg=1.08, leg_r=.15,
        neck=(.36, .52), neck_r=(.5, .42), skull=(.52, .45, .4), snout=(.4, .21, .17), eye=.11,
        ears="erect", ear=(.18, .34), ear_x=.62, tail="curl", ruff=.08, coat=(.85, .46, .16), light=(.97, .9, .77),
        body_marks=[("light", lambda c, n: c.z < -.3)], neck_marks=[("light", lambda c, n: n.y < -.1)],
        skull_marks=[("light", lambda c, n: c.z < .1 and c.y < .4)], leg_marks=[("light", lambda c, n: c.z < -.55)], extras=("brows",)),
    "golden_retriever": dict(
        size=1.08, length=1.25, chest=(.56, .64), waist=(.5, .54), hips=(.5, .54), leg=1.18, leg_r=.17, paw=.33,
        neck=(.45, .62), neck_r=(.52, .4), skull=(.48, .45, .44), snout=(.55, .25, .21), snout_mat="coat", eye=.13,
        ears="floppy", ear=(.21, .52), ear_x=.78, tail="plume", ruff=.12, coat=(.86, .62, .28), light=(.95, .78, .46),
        body_marks=[("light", lambda c, n: c.z < -.3)], neck_marks=[("light", lambda c, n: n.y < -.3)],
        extras=("tongue", "feathering")),
}


def paint(p, start, mats, marks, centre, half):
    """Recolour faces added since `start` using the breed's marking rules."""
    for i in range(start, len(p.f)):
        vs = [p.v[j] for j in p.f[i]]
        c = sum(vs, Vector()) / len(vs) - Vector(centre)
        n = (vs[1] - vs[0]).cross(vs[2] - vs[0])
        n = n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
        if n.dot(c) < 0:
            n = -n
        c = Vector([a / b for a, b in zip(c, half)])
        for colour, test in marks or ():
            if test(c, n):
                m = mats[colour]
                if m not in p.mats:
                    p.mats.append(m)
                p.m[i] = p.mats.index(m)


def add_breed(name, eyes):
    g = {**DEFAULTS, **BREEDS[name]}
    s = g["size"]
    M = {k: material(f"{name}_{k}", g[k]) for k in ("coat", "light", "dark")}
    M["ear"] = material(name + "_ear", (.85, .58, .5))
    M["shade"] = material(name + "_shade", [c * .78 for c in g["coat"]])
    coat, light, dark = M["coat"], M["light"], M["dark"]
    extras = g["extras"]

    def done(p, slot, joint, sockets=()):
        p.v = [v * s for v in p.v]
        return p.finish(f"{slot}.{name}", joint * s, [(a, Vector(b) * s, r * s) for a, b, r in sockets])

    # ---- body
    L, (cw, ch), (ww, wh), (hw, hh) = g["length"], g["chest"], g["waist"], g["hips"]
    r0, r1 = g["neck_r"]
    p = Part()
    p.tube([(0, -L, .06), (0, -.78 * L, .02), (0, -.42 * L, 0), (0, 0, .03), (0, .38 * L, .08), (0, .75 * L, .06), (0, L, .08)],
           [(cw * .55, ch * .5), (cw * .95, ch * .93), (cw, ch), ((cw + ww) / 2, (ch + wh) / 2), (ww, wh), (hw, hh), (hw * .55, hh * .5)], coat, 8)
    paint(p, 0, M, g["body_marks"], (0, 0, 0), (cw, L, ch))
    if "feathering" in extras:
        for y in (-.5, -.15, .2, .5):
            p.cone((0, y * L, -ch * .75), (0, y * L + .16, -ch * 1.12 + abs(y) * .1), .2, light)
    f_at, b_at = Vector((cw * .64, -.58 * L, -ch * .28)), Vector((hw * .64, .7 * L, -hh * .05))
    leg_r = g["leg_r"]
    done(p, "body", .5, [("neck", (0, -.76 * L, ch * .42), r0), ("front_legs", f_at, leg_r * 1.7), ("back_legs", b_at, leg_r * 2), ("tail", (0, .93 * L, hh * .5), .15)])

    # ---- legs. Back legs are as long as they need to be for a level back, plus `rear`
    def legs(slot, ln, pts, joint):
        p = Part()
        p.tube([(x, y * min(1, ln), z * ln if z < 0 else z) for x, y, z, _ in pts], [leg_r * r for *_, r in pts], coat, 6)
        paint(p, 0, M, g["leg_marks"], (0, 0, 0), (1, 1, ln))
        w = g["paw"]
        foot = pts[-1]
        p.box((foot[0], foot[1] * min(1, ln) - w * .28, -ln + w * .25), (w, w * 1.4, w * .5), light if g["leg_marks"] else coat)
        if "feathering" in extras:
            p.cone((0, .1, -.25 * ln), (0, .34, -.55 * ln), .13, light)
        done(p, slot, joint)
    ln = g["leg"]
    legs("front_legs", ln, [(0, 0, .2, 1.2), (0, 0, 0, 1.75), (.02, .06, -.45, 1.15), (.02, .01, -.92, .95)], leg_r * 1.7)
    legs("back_legs", ln + (b_at.z - f_at.z) + g["rear"], [(0, .05, .2, 1.4), (0, 0, -.04, 2.05), (.02, -.12, -.36, 1.5), (.02, .2, -.64, .95), (.02, .1, -.92, .9)], leg_r * 2)

    # ---- neck
    fw, up = g["neck"]
    ruff = g["ruff"]
    p = Part()
    p.tube([(0, fw * .5, -up * .35), (0, 0, 0), (0, -fw * .6, up * .5), (0, -fw, up)], [r0 * .85, r0 + ruff, (r0 + r1) / 2 + ruff, r1], coat, 8)
    paint(p, 0, M, g["neck_marks"], (0, -fw * .5, up * .5), (r0, r0, up))
    if "collar" in extras:
        band = material(name + "_collar", (.75, .06, .06))
        a, b = Vector((0, -fw * .5, up * .42)), Vector((0, -fw * .68, up * .62))
        p.tube([a, b], [(r0 + r1) / 2 + .05] * 2, band, 8)
        for k in range(8):
            t = 2 * math.pi * (k + .5) / 8
            d = Vector((math.cos(t), math.sin(t) * .55, math.sin(t) * .8))
            p.cone((a + b) / 2 + d * .48, (a + b) / 2 + d * .72, .06, eyes[0], 4)
    done(p, "neck", r0, [("head", (0, -fw, up), r1)])

    # ---- head
    w, h, l = g["skull"]
    sl, sw, sh = g["snout"]
    z0 = .1
    p = Part()
    p.tube([(0, .8 * l, z0 - .04), (0, .35 * l, z0), (0, -.15 * l, z0 + .02), (0, -.6 * l, z0), (0, -.95 * l, z0 - .06)],
           [(w * .6, h * .6), (w * .97, h * .97), (w, h), (w * .88, h * .84), (w * .55, h * .5)], coat, 8)
    paint(p, 0, M, g["skull_marks"], (0, 0, z0), (w, l, h))
    y0, zs = -.75 * l, z0 + g["snout_z"]
    tip = y0 - .15 - sl
    p.tube([(0, y0 + .1, zs), (0, y0 - sl * .45, zs - .01), (0, tip, zs)], [(sw * 1.12, sh * 1.12), (sw, sh), (sw * .78, sh * .76)], M[g["snout_mat"]], 8)
    p.box((0, tip - .01, zs + sh * .5), (sw * .75, .12, sh * .65), dark)
    ex, ey, ez, e = w * .5, -.8 * l, z0 + h * g["eye_z"], g["eye"]
    for d in (-1, 1):  # mostly pupil, with a sliver of white towards the nose
        p.box((d * ex, ey, ez), (e, e, e), eyes[0])
        p.box((d * (ex + e * .16), ey - e * .1, ez - e * .04), (e * .84, e * .95, e * .84), eyes[1])
    if "brows" in extras:
        for d in (-1, 1): p.box((d * ex * .9, ey + .06, ez + g["eye"] * 1.15), (.13, .1, .09), light)
    if "jowls" in extras:
        for d in (-1, 1): p.tube([(d * .2, tip + .1, zs + .08), (d * .34, tip + .12, zs - .16), (d * .36, tip + .2, zs - .38)], [.16, .19, .1], light, 6)
        p.box((0, tip + .14, zs - .3), (.5, .3, .12), light)
    if "underbite" in extras:
        for d in (-1, 1): p.cone((d * .13, tip + .0, zs - .27), (d * .14, tip - .02, zs - .07), .05, eyes[0], 4)
    if "tongue" in extras:
        p.box((0, tip + .1, zs - sh * .8), (sw * .8, .3, .06), M["ear"])
        p.box((0, tip - .04, zs - sh * .8 - .09), (sw * .8, .06, .24), M["ear"])
    aw, al = g["ear"]
    ax = w * g["ear_x"]
    top = z0 + h * math.sqrt(max(0, 1 - g["ear_x"] ** 2))
    ear_mat = dark if name == "german_shepherd" else coat
    for d in (-1, 1):
        if g["ears"] == "erect":
            out = .55 if "splay" in extras else .16
            a, b = Vector((d * ax, .05, top - .12)), Vector((d * (ax + al * out), .02, top + al))
            m = a.lerp(b, .45)
            p.tube([a, m, b], [(aw, .13), (aw * .85, .1), (.02, .02)], ear_mat, 6)
            fwd = Vector((0, -.095, 0))
            p.tube([a.lerp(b, .15) + fwd, m + fwd, a.lerp(b, .85) + fwd], [(aw * .6, .04), (aw * .5, .035), (.015, .015)], M["ear"], 4)
        elif g["ears"] == "rose":
            p.tube([(d * ax * .8, .08, top - .02), (d * (ax + .1), .1, top + aw), (d * (ax + .28), .02, top + .02)], [(.1, .07), (aw, .06), (.05, .04)], M["shade"], 5)
        else:
            p.tube([(d * ax * .85, .06, top - .04), (d * (w + .06), .02, top - .08), (d * (w + .1), -.04, top - al * .6), (d * (w + .06), -.08, top - al)],
                   [(.08, aw * .7), (.07, aw), (.06, aw), (.04, aw * .45)], M["shade"], 6)
    done(p, "head", r1)

    # ---- tail
    p = Part()
    kind = g["tail"]
    if kind == "nub":
        p.tube([(0, -.12, 0), (0, .1, .06), (0, .24, .12)], [.15, .14, .06], coat, 6)
    elif kind == "curl":
        pts = [(0, -.12, -.05), (0, .1, .1), (.02, .2, .38), (.05, .06, .62), (.1, -.2, .64), (.15, -.34, .45), (.19, -.22, .28), (.22, -.06, .34)]
        p.tube(pts, [.14, .17, .19, .2, .19, .17, .13, .05], coat, 6)
        paint(p, 0, M, [("light", lambda c, n: n.dot(c) < 0 or c.y < -.15 and c.z < .5)], (0, 0, 0), (1, 1, 1))
    elif kind == "whip":
        p.tube([(0, -.1, -.04), (0, .18, .12), (0, .36, .45), (0, .26, .82), (0, .06, .98)], [.11, .09, .08, .07, .03], coat, 5)
    elif kind == "brush":
        p.tube([(0, -.12, .02), (0, .18, -.05), (0, .42, -.42), (0, .6, -.82), (0, .84, -1.0)], [.13, .15, .19, .17, .04], coat, 6)
        paint(p, 0, M, [("dark", lambda c, n: c.z < -.6 or n.y > .3)], (0, 0, 0), (1, 1, 1))
    elif kind == "plume":
        p.tube([(0, -.12, 0), (0, .25, .08), (0, .65, .16), (0, 1.05, .36), (0, 1.3, .6)], [.13, .13, .12, .1, .03], coat, 6)
        p.tube([(0, .05, 0), (0, .3, -.08), (0, .7, -.04), (0, 1.08, .2), (0, 1.32, .5)], [(.03, .06), (.05, .22), (.05, .25), (.04, .18), (.02, .03)], light, 6)
    else:
        p.tube([(0, -.12, 0), (0, .2, .08), (0, .55, .04), (0, .9, .16), (0, 1.1, .32)], [.14, .13, .11, .08, .03], coat, 6)
    done(p, "tail", .15)


def add_breeds():
    import bpy
    eyes = (bpy.data.materials["eye_white"], bpy.data.materials["eye_black"])
    for name in BREEDS:
        add_breed(name, eyes)
