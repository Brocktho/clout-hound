"""Minimal chicken: plain shapes in six slots, all sharing one texture sheet.

    blender -b --factory-startup --python make_chicken.py               rebuilds chicken.blend
    blender -b --factory-startup --python make_chicken.py -- --repaint  also resets the paint!

chicken_sheet.png is yours to paint and is left alone unless you pass --repaint.
Left and right share the same paint. Transparent pixels cut out the flat cards.
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = 128
# The layout every animal shares: x, y, width, height from the top left
SHEET = {"face": (0, 0, 40, 40), "head": (40, 0, 48, 40), "comb": (88, 0, 40, 40),
         "body": (0, 40, 72, 48), "neck": (72, 40, 56, 48),
         "wing": (0, 88, 40, 40), "leg": (40, 88, 24, 40), "foot": (64, 88, 32, 40), "tail": (96, 88, 32, 40)}


def uv(area, u, v):
    """u, v run 0-1 from the area's top left, kept half a pixel inside its edge."""
    x, y, w, h = SHEET[area]
    return (x + .5 + u * (w - 1)) / SIZE, 1 - (y + .5 + v * (h - 1)) / SIZE


class Part:
    def __init__(self):
        self.verts, self.faces, self.uvs = [], [], []

    def face(self, points, uvs):
        i = len(self.verts)
        self.verts += [Vector(p) for p in points]
        self.faces.append(range(i, i + len(points)))
        self.uvs += uvs

    def tube(self, area, rings, sides=8, cap_start=False, cap_end=True):
        """rings: (y, z, half width, half height[, x]), running front to back or top to bottom.
        On the sheet: left-right is along the tube, top-bottom is spine to belly."""
        c = [Vector((r[4] if len(r) > 4 else 0, r[0], r[1])) for r in rings]
        loops, along = [], [0]
        for i, r in enumerate(rings):
            t = c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]
            t = Vector((0, t.y, t.z)).normalized()
            up = Vector((1, 0, 0)).cross(t)
            loops.append([c[i] + Vector((1, 0, 0)) * r[2] * math.sin(a) + up * r[3] * math.cos(a) for a in (2 * math.pi * k / sides for k in range(sides))])
            if i:
                along.append(along[-1] + (c[i] - c[i - 1]).length)
        half = lambda k: 1 - abs(1 - 2 * k / sides)
        for i in range(len(rings) - 1):
            a, b = along[i] / along[-1], along[i + 1] / along[-1]
            for k in range(sides):
                n = (k + 1) % sides
                self.face([loops[i][k], loops[i][n], loops[i + 1][n], loops[i + 1][k]],
                          [uv(area, a, half(k)), uv(area, a, half(k + 1)), uv(area, b, half(k + 1)), uv(area, b, half(k))])
        for on, i, u in ((cap_start, 0, 0), (cap_end, -1, 1)):
            if on:
                pts = [(p, uv(area, u, half(k))) for k, p in enumerate(loops[i])]
                self.face(*zip(*(pts if i else pts[::-1])))
        return loops

    def card(self, area, corners, outline):
        """A flat picture, trimmed to an outline of (across, down) points on its sheet area.
        corners: top left, top right, bottom right, bottom left."""
        a, b, c, d = map(Vector, corners)
        self.face([a.lerp(b, u).lerp(d.lerp(c, u), v) for u, v in outline], [uv(area, u, v) for u, v in outline])

    def finish(self, name, joint, material):
        me = bpy.data.meshes.new(name)
        me.from_pydata([v - Vector(joint) for v in self.verts], [], [list(f) for f in self.faces])
        layer = me.uv_layers.new(name="UVMap")
        for l, t in zip(layer.data, [t for t in self.uvs]):
            l.uv = t
        me.materials.append(material)
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me)
        o.location = joint
        return o


def chicken(material):
    out = []
    # head: a blunt capsule whose flat front carries the painted face; the beak is just a pulled point
    p = Part()
    mid, w, h = Vector((0, -.98, 2.36)), .26, .29
    ring = p.tube("head", [(mid.y, mid.z, w, h), (-.80, 2.41, .30, .33), (-.60, 2.37, .30, .33), (-.44, 2.22, .26, .29), (-.40, 2.02, .20, .22)])[0]
    inner = [mid + (q - mid) * .42 + Vector((0, -.07, -.03)) for q in ring]
    tip = Vector((0, mid.y - .30, mid.z - .11))
    flat = lambda q: uv("face", .5 + (q.x / w) * .5, .5 - ((q.z - mid.z) / h) * .5)
    for k in range(8):
        n = (k + 1) % 8
        p.face([ring[n], ring[k], inner[k], inner[n]], [flat(ring[n]), flat(ring[k]), flat(inner[k]), flat(inner[n])])
        p.face([inner[n], inner[k], tip], [flat(inner[n]), flat(inner[k]), uv("face", .5, .56)])
    p.card("comb", [(0, -1.04, 3.02), (0, -.42, 2.98), (0, -.42, 2.44), (0, -1.04, 2.48)],
           [(.03, 1), (.03, .5), (.07, .28), (.18, .28), (.25, .62), (.32, .14), (.43, .14), (.5, .62), (.57, .19), (.68, .19), (.75, .62), (.82, .33), (.93, .33), (.97, .5), (.97, 1)])
    out.append(p.finish("head.chicken", (0, -.56, 2.18), material))

    p = Part()  # neck: spreads out into the breast, so there is no step where they meet
    p.tube("neck", [(-.60, 2.34, .24, .25), (-.60, 2.08, .26, .28), (-.53, 1.80, .34, .37), (-.40, 1.52, .45, .47), (-.16, 1.30, .46, .44)], cap_end=False)
    out.append(p.finish("neck.chicken", (0, -.35, 1.50), material))

    p = Part()
    p.tube("body", [(-.72, 1.10, .09, .09), (-.64, 1.11, .30, .27), (-.42, 1.16, .49, .47), (.02, 1.16, .56, .53), (.46, 1.28, .45, .43), (.80, 1.48, .25, .24), (.98, 1.62, .08, .08)], cap_start=True)
    out.append(p.finish("body.chicken", (0, 0, 1.2), material))

    p = Part()  # wing: a card folded around the side of the body
    rows = [(0, [(0, .46, -.42, 1.48), (.5, .52, .10, 1.52), (1, .36, .62, 1.60)]),
            (.45, [(.06, .56, -.40, 1.20), (.5, .635, .12, 1.18), (1, .46, .78, 1.34)]),
            (1, [(.13, .52, -.28, .92), (.5, .60, .18, .86), (1, .38, .88, 1.08)])]
    for (v1, a), (v2, b) in zip(rows, rows[1:]):
        for k in (0, 1):
            quad = [(v1, a[k]), (v1, a[k + 1]), (v2, b[k + 1]), (v2, b[k])]
            p.face([q[1:] for _, q in quad], [uv("wing", q[0], v) for v, q in quad])
    out.append(p.finish("front_legs.chicken", (.48, -.2, 1.44), material))

    p = Part()  # leg: a full thigh tapering to the shin, on a flat painted foot
    rim = p.tube("leg", [(.04, 1.02, .22, .32, .28), (.09, .66, .15, .17, .28), (.12, .47, .058, .065, .26), (.05, .02, .055, .06, .26)], sides=6, cap_end=False)[0]
    for k in range(6):  # rounded top, tucked inwards, so bigger bodies don't show an open thigh
        n = (k + 1) % 6
        p.face([rim[n], rim[k], (.16, .04, 1.30)], [uv("leg", 0, 1 - abs(1 - 2 * q / 6)) for q in (k + 1, k, k + .5)])
    ridge = lambda v: .02 + .15 * v / .68 if v < .68 else .17 - .12 * (v - .68) / .32
    for side in (1, -1):  # trimmed round the toes, with a ridge so the foot shows from the side
        for shape in ([(0, 0), (.07, 0), (.11, .30), (.34, .10), (.42, .18), (.12, .68), (0, .68)], [(0, .68), (.12, .68), (.07, .98), (0, .98)]):
            p.face([(.26 + d * side * .48, -.42 + v * .68, ridge(v) * (1 - 2 * d)) for d, v in shape], [uv("foot", .5 + d * side, v) for d, v in shape])
    out.append(p.finish("back_legs.chicken", (.27, .04, .94), material))

    p = Part()  # tail: two cards in a V, so it also reads from behind
    fan = [(0, 1)]
    for k in range(11):  # five feather tips with notches between
        a, q = 1.60 - k * .105, 1.05 if k % 2 else .90
        fan.append((max(0, min(1, q * math.cos(a) - .06)), max(0, min(1, 1.02 - q * math.sin(a)))))
    fan.append((.08, 1))
    for d in (1, -1):
        p.card("tail", [(.28 * d, .84, 2.44), (.40 * d, 1.62, 2.20), (.05 * d, 1.24, 1.22), (.03 * d, .58, 1.46)], fan)
    out.append(p.finish("tail.chicken", (0, .78, 1.52), material))
    return out


# ------------------------------------------------------------------ placeholder paint
def paint():
    rng = np.random.default_rng(4)
    img = np.zeros((SIZE, SIZE, 4))
    V = lambda *c: np.array(c) / 255
    white, cream, tan, grey = V(244, 238, 224), V(222, 208, 184), V(176, 146, 112), V(150, 142, 146)
    red, dred, orange, dark = V(200, 38, 34), V(128, 16, 26), V(232, 150, 40), V(24, 16, 18)

    def fill(area, fn):
        x, y, w, h = SHEET[area]
        for j in range(h):
            for i in range(w):
                c = fn(i, j, (i + .5) / w, (j + .5) / h)
                if c is not None:
                    img[y + j, x + i] = [*np.clip(c * (1 + rng.normal(0, .025)), 0, 1), 1]

    mix = lambda a, b, t: a + (b - a) * max(0, min(1, t))

    def scallop(i, j, base, edge, w=8, h=6):
        """Overlapping feathers: each has a shadowed rim."""
        row = j // h
        x = (i + (row % 2) * w // 2) % w - w / 2 + .5
        d = (x / (w / 2)) ** 2 * .7 + (j % h) / (h - 1) * .75
        return edge if d > .85 else mix(base, white, .35 * (1 - d))

    def body(i, j, u, v):
        c = mix(white, cream, v * 1.1)
        return mix(scallop(i, j, c, mix(cream, tan, .3 + v * .5)), grey, max(0, v - .72) * 1.7)

    def neck(i, j, u, v):  # long hackle feathers running down the neck
        streak = ((i + (j * 7 % 5)) // 4 + j // 3) % 3 == 0
        return mix(mix(white, cream, u), tan, (.45 if streak else .05) + max(0, v - .7) * .5)

    def head(i, j, u, v):
        c = mix(white, cream, u * .7)
        return mix(c, tan, .35 if (i * 3 + j * 5) % 7 == 0 else 0)

    def face(i, j, u, v):
        x, y = u - .5, v - .5
        side = abs(x)
        if (side * 1.0) ** 2 + (y * 1.1 - .03) ** 2 < .016 + (.004 if y > 0 else 0):  # beak
            if abs(y - .075) < .015:
                return V(120, 60, 16)
            return mix(V(250, 190, 70), orange, (y + .1) * 5)
        e = math.hypot((side - .27) * 1.0, (y + .13) * 1.0)
        if e < .035 and side < .27 and y < -.13:
            return white
        if e < .065:
            return dark
        if e < .10:
            return V(226, 150, 40)
        if math.hypot(side - .25, (y + .08) * .8) < .19:
            return mix(red, dred, .75 * ((i * 5 + j * 3) % 4 == 0) + max(0, y) * 2)
        if y > .12 and side < .17 + (y < .36) * .03:  # wattles
            return dred if side < .02 else mix(red, dred, (y - .12) * 2.2)
        return mix(white, tan, .5 if (i + j * 2) % 5 == 0 else .12)

    def comb(i, j, u, v):
        top = .62 - .5 * abs(math.sin(u * math.pi * 4)) * (1 - abs(u - .45) * 1.1)
        return mix(red, dred, (v - top) * 1.3 + (.25 if (i + j) % 5 == 0 else 0)) if .04 < u < .96 and v > top else None

    def wing(i, j, u, v):  # shoulder feathers, then three long flight feathers
        tips = .80 + .17 * abs(math.sin(u * math.pi * 3)) - (.35 * max(0, .25 - u) * 4 * .5)
        if v > tips or (u < .12 and v > .55) or (u < .06):
            return None
        if v < .45:
            return scallop(i, j, cream, tan, 8, 6)
        return mix(tan, dark, .45) if i % 7 == 0 or v > tips - .05 else mix(cream, tan, (v - .45) * 1.3)

    def leg(i, j, u, v):
        if u < .5 - .05 * (j % 4 > 1):
            return mix(white, tan, .5 if (i + j * 2) % 5 == 0 else u)
        return mix(orange, V(140, 72, 24), (.6 if i % 3 == 0 else 0) + v * .35)

    def foot(i, j, u, v):
        for a, l in ((-.55, .62), (0, .68), (.55, .62), (math.pi, .28)):  # toes
            dx, dy = u - .5, .68 - v
            along, across = dx * math.sin(a) + dy * math.cos(a), abs(dx * math.cos(a) - dy * math.sin(a))
            if -.02 < along < l and across < .075 - along * .04:
                return V(70, 50, 40) if along > l - .09 else mix(orange, V(140, 72, 24), .6 if int(along * 30) % 3 == 0 else .1)
        return None

    def tail(i, j, u, v):  # feathers fanning from the bottom left
        a, r = math.atan2(1.02 - v, u + .06), math.hypot(1.02 - v, u + .06)
        n = (a - .55) / 1.05 * 5
        if not 0 <= n < 5 or r > .80 + .24 * math.sin((n % 1) * math.pi):
            return None
        return mix(tan, dark, .35) if n % 1 < .16 else mix(white, tan, max(0, r - .55) * 1.5)

    for n, f in dict(face=face, head=head, comb=comb, body=body, neck=neck, wing=wing, leg=leg, foot=foot, tail=tail).items():
        fill(n, f)
    return img


def save_png(name, img):
    im = bpy.data.images.new(name, img.shape[1], img.shape[0], alpha=True)
    im.pixels = img[::-1].astype("f").ravel()
    im.filepath_raw, im.file_format = os.path.join(HERE, name), "PNG"
    im.save()
    bpy.data.images.remove(im)


GLYPHS = {"A": "757 55", "B": "656 56", "C": "744 47", "D": "655 56", "E": "746 47", "F": "746 44", "G": "745 57", "H": "557 55", "I": "722 27",
          "K": "556 55", "L": "444 47", "M": "577 55", "N": "755 55", "O": "755 57", "T": "722 22", "W": "557 75", "Y": "557 22"}


def template(parts, scale=8):
    """The layout to paint over: areas, names and mesh edges on a see-through sheet."""
    n = SIZE * scale
    img = np.zeros((n, n, 4))
    for k, (name, (x, y, w, h)) in enumerate(SHEET.items()):
        x, y, w, h = (q * scale for q in (x, y, w, h))
        tone = .22 + .06 * (k % 3)
        img[y:y + h, x:x + w] = (tone, tone, tone + .04, 1)
        img[[y, y + h - 1], x:x + w] = img[y:y + h, [x, x + w - 1]] = (1, 1, 1, 1)
    for o in parts:
        layer = o.data.uv_layers[0].data
        for p in o.data.polygons:
            c = [layer[i].uv for i in p.loop_indices]
            for a, b in zip(c, c[1:] + c[:1]):
                for t in np.linspace(0, 1, 500):
                    q = a.lerp(b, t)
                    img[min(n - 1, int((1 - q.y) * n)), min(n - 1, int(q.x * n))] = (.3, .8, 1, 1)
    for name, (x, y, w, h) in SHEET.items():
        for i, ch in enumerate(name.upper()):
            for r, bits in enumerate(GLYPHS[ch].replace(" ", "")):
                for c in range(3):
                    if int(bits) >> (2 - c) & 1:
                        px, py = x * scale + 12 + (i * 4 + c) * 5, y * scale + 12 + r * 5
                        img[py:py + 5, px:px + 5] = (1, .85, .2, 1)
    return img


def main(name="chicken", model=chicken, paint=paint, guide="sheet_template.png"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sheet = os.path.join(HERE, name + "_sheet.png")
    if "--repaint" in sys.argv or not os.path.exists(sheet):
        save_png(name + "_sheet.png", paint())
    m = bpy.data.materials.new(name + "_sheet"); m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(sheet); tex.interpolation = "Closest"
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 1; bsdf.inputs["Specular IOR Level"].default_value = 0
    cut = nt.nodes.new("ShaderNodeMath"); cut.operation = "GREATER_THAN"; cut.inputs[1].default_value = .5
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], cut.inputs[0]); nt.links.new(cut.outputs[0], bsdf.inputs["Alpha"])
    col = bpy.data.collections.new(name.title()); bpy.context.scene.collection.children.link(col)
    parts = model(m)
    tris = 0
    for o in parts:
        col.objects.link(o)
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if "legs" in o.name:
            r = bpy.data.objects.new(o.name + " (right)", o.data); col.objects.link(r)
            r.location = (-o.location.x, o.location.y, o.location.z); r.scale.x = -1
            n *= 2
        tris += n
    save_png(guide, template(parts))
    print(name.upper(), "triangles", tris)
    w = bpy.data.worlds.new("World"); bpy.context.scene.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.55, .65, .8, 1); bg.inputs[1].default_value = .8
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 2.2; sun.rotation_euler = (.5, .6, 0)
    bpy.context.scene.collection.objects.link(sun)
    bpy.context.scene.view_settings.view_transform = "Standard"
    path = os.path.join(HERE, name + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.file.make_paths_relative(); bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_mainfile()


if __name__ == "__main__":
    main()
