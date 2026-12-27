"""Generates the starter part library (low-poly, flat-shaded, tiny textures).

Every part is a mesh called "<slot>.<animal>" whose origin is the point where it plugs in.
-Y is forward, Z is up. Empties parented to a part are sockets where other parts plug in.
"""
import bpy, math, random
from mathutils import Vector, Matrix

ANIMALS = ["dog", "chicken", "snake", "frog", "croc"]
SLOTS = ["head", "neck", "body", "front_legs", "back_legs", "tail"]
TEXELS_PER_UNIT = 14


def texture(name, base, alt, kind, size=32):
    rnd = random.Random(name)
    img = bpy.data.images.new("tex_" + name, size, size)
    spots = [(rnd.randrange(size), rnd.randrange(size), rnd.uniform(2, 4)) for _ in range(9)]
    px = []
    for y in range(size):
        for x in range(size):
            if kind == "spots":
                hit = any(min(abs(x - a), size - abs(x - a)) ** 2 + min(abs(y - b), size - abs(y - b)) ** 2 < r * r for a, b, r in spots)
            elif kind == "scales":
                hit = (x + (y // 4 % 2) * 4) % 8 == 0 or y % 4 == 0
            elif kind == "diamonds":
                hit = abs(x % 16 - 8) + abs(y % 16 - 8) < 5
            else:
                hit = rnd.random() < .22
            j = rnd.uniform(.93, 1.05)
            px += [min(1, c * j) for c in (alt if hit else base)] + [1]
    img.pixels = px
    img.pack()
    return img


def material(name, base, alt=None, kind="noise"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 1
    b.inputs["Specular IOR Level"].default_value = 0
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = texture(name, base, alt or [c * .85 for c in base], kind)
    t.interpolation = "Closest"
    t.location = (-320, 200)
    m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


class Part:
    """Collects simple shapes into one mesh."""

    def __init__(self):
        self.v, self.f, self.m, self.mats = [], [], [], []

    def _add(self, verts, faces, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        o = len(self.v)
        self.v += [Vector(p) for p in verts]
        self.f += [[i + o for i in f] for f in faces]
        self.m += [self.mats.index(mat)] * len(faces)

    def tube(self, pts, radii, mat, sides=7):
        """Loft rings along pts. A radius is a number or (sideways, vertical)."""
        pts = [Vector(p) for p in pts]
        verts, faces = [], []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            ref = Vector((1, 0, 0)) if abs(t.x) < .9 else Vector((0, 1, 0))
            side = (ref - t * ref.dot(t)).normalized()
            up = side.cross(t)
            r = radii[i]
            rx, rz = r if isinstance(r, tuple) else (r, r)
            for s in range(sides):
                a = 2 * math.pi * (s + .5) / sides
                verts.append(p + side * math.cos(a) * rx + up * math.sin(a) * rz)
        for i in range(len(pts) - 1):
            for s in range(sides):
                n = (s + 1) % sides
                faces.append([i * sides + s, i * sides + n, (i + 1) * sides + n, (i + 1) * sides + s])
        faces.append(list(range(sides))[::-1])
        faces.append([(len(pts) - 1) * sides + s for s in range(sides)])
        self._add(verts, faces, mat)

    def cone(self, base, tip, r, mat, sides=4):
        self.tube([base, tip], [r, .01], mat, sides)

    def box(self, c, s, mat):
        x, y, z = [d / 2 for d in s]
        verts = [Vector(c) + Vector((a * x, b * y, d * z)) for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)]
        self._add(verts, [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]], mat)

    def eyes(self, x, y, z, s, white, black):
        for d in (-1, 1):
            self.box((d * x, y, z), (s, s, s), white)
            self.box((d * (x + s * .12), y - s * .35, z), (s * .8, s * .5, s * .55), black)

    def finish(self, name, joint, sockets=(), **props):
        import bmesh
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        for p, i in zip(me.polygons, self.m):
            p.material_index = i
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new("UVMap")
        k = TEXELS_PER_UNIT / 32
        for f in bm.faces:  # box-projected so the pixel size matches on every part
            n = [abs(c) for c in f.normal]
            ax = n.index(max(n))
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            for l in f.loops:
                l[uv].uv = (l.vert.co[a] * k, l.vert.co[b] * k)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        ob["joint_radius"] = joint
        for a, b in props.items():
            ob[a] = b
        slot = name.split(".")[0]
        col = bpy.data.collections.get("PARTS " + slot)
        if not col:
            col = bpy.data.collections.new("PARTS " + slot)
            bpy.data.collections["PARTS"].children.link(col)
        col.objects.link(ob)
        for sname, pos, r in sockets:
            e = bpy.data.objects.new(f"{name}:{sname}", None)
            e.empty_display_type = "SPHERE"
            e.empty_display_size = r
            e.location = pos
            e.parent = ob
            e.hide_render = True
            col.objects.link(e)
        return ob


def make_library():
    lib = bpy.data.collections.new("PARTS")
    bpy.context.scene.collection.children.link(lib)
    M = material
    white, black = M("eye_white", (.95, .95, .9)), M("eye_black", (.03, .03, .04))
    fur, cream = M("dog_fur", (.62, .38, .17), (.5, .29, .12)), M("dog_cream", (.88, .74, .52))
    dark = M("dog_dark", (.16, .1, .08))
    feather, wing = M("chicken_feather", (.92, .9, .84), (.78, .75, .68)), M("chicken_wing", (.8, .74, .62), (.6, .52, .4))
    orange, red = M("chicken_orange", (.95, .55, .08)), M("chicken_red", (.8, .08, .07))
    snake, rattle = M("snake_skin", (.55, .6, .18), (.28, .2, .07), "diamonds"), M("snake_rattle", (.75, .62, .38))
    frog, frogb = M("frog_skin", (.25, .68, .2), (.1, .38, .12), "spots"), M("frog_belly", (.82, .86, .5))
    croc, crocb = M("croc_skin", (.2, .36, .2), (.12, .23, .13), "scales"), M("croc_belly", (.62, .62, .38))
    yellow = M("eye_yellow", (.95, .78, .1))

    # ---- bodies
    p = Part(); p.tube([(0, -1.15, .1), (0, -.8, .05), (0, -.2, 0), (0, .5, .06), (0, 1.0, .1), (0, 1.25, .14)], [.3, (.58, .66), (.6, .64), (.46, .48), (.5, .52), .26], fur, 8)
    p.finish("body.dog", .5, [("neck", (0, -.9, .3), .42), ("front_legs", (.38, -.65, -.2), .28), ("back_legs", (.34, .8, -.05), .3), ("tail", (0, 1.15, .3), .15)])
    p = Part(); p.tube([(0, -.85, .25), (0, -.6, .1), (0, -.05, -.05), (0, .5, .05), (0, .95, .3)], [.22, (.55, .56), (.72, .72), (.58, .56), .22], feather, 8)
    p.finish("body.chicken", .5, [("neck", (0, -.6, .3), .36), ("front_legs", (.45, -.4, -.2), .25), ("back_legs", (.36, .2, -.42), .28), ("tail", (0, .8, .3), .2)])
    p = Part(); ys = [-1.7 + 3.4 * i / 10 for i in range(11)]
    p.tube([(.28 * math.sin(math.pi * y / .85), y, 0) for y in ys], [.26] + [(.42, .38)] * 9 + [.24], snake, 7)
    p.finish("body.snake", .4, [("neck", (0, -1.6, .05), .32), ("front_legs", (.3, -.85, 0), .24), ("back_legs", (.3, .85, 0), .24), ("tail", (0, 1.6, 0), .27)])
    p = Part(); p.tube([(0, -.85, .15), (0, -.5, .12), (0, .1, 0), (0, .7, -.05), (0, 1.0, -.05)], [(.45, .25), (.75, .48), (.85, .55), (.62, .42), (.25, .2)], frog, 8)
    p.tube([(0, -.7, -.12), (0, 0, -.3), (0, .7, -.22)], [(.4, .2), (.62, .32), (.4, .22)], frogb, 6)
    p.finish("body.frog", .5, [("neck", (0, -.6, .18), .5), ("front_legs", (.6, -.4, -.1), .24), ("back_legs", (.55, .6, -.05), .3), ("tail", (0, .85, 0), .2)])
    p = Part(); p.tube([(0, -1.5, .05), (0, -1.0, 0), (0, 0, 0), (0, 1.0, 0), (0, 1.5, .02)], [(.4, .3), (.66, .44), (.76, .48), (.64, .42), (.36, .28)], croc, 8)
    p.tube([(0, -1.3, -.14), (0, 0, -.22), (0, 1.3, -.14)], [(.35, .2), (.55, .32), (.35, .2)], crocb, 6)
    for y in (-1.0, -.6, -.2, .2, .6, 1.0):
        for d in (-1, 1): p.cone((d * .25, y, .33), (d * .3, y + .12, .66), .15, croc)
    p.finish("body.croc", .5, [("neck", (0, -1.35, .08), .42), ("front_legs", (.58, -.9, -.05), .26), ("back_legs", (.56, .95, -.05), .28), ("tail", (0, 1.35, .02), .34)])

    # ---- necks (socket "head" sits at the far end)
    p = Part(); p.tube([(0, .25, -.2), (0, -.1, .1), (0, -.35, .42), (0, -.5, .7)], [.4, .46, .4, .36], fur)
    p.finish("neck.dog", .44, [("head", (0, -.5, .72), .38)])
    p = Part(); p.tube([(0, .15, -.2), (0, -.05, .15), (0, -.15, .6), (0, -.2, 1.05)], [.36, .38, .25, .2], feather)
    p.finish("neck.chicken", .36, [("head", (0, -.2, 1.05), .24)])
    p = Part(); p.tube([(0, .3, 0), (0, -.1, .02), (0, -.5, .15), (0, -.72, .55), (0, -.6, 1.0), (0, -.38, 1.4), (0, -.4, 1.85), (0, -.65, 2.1)], [.32, .34, .34, .33, .31, .29, .27, .25], snake)
    p.finish("neck.snake", .33, [("head", (0, -.65, 2.1), .28)])
    p = Part(); p.tube([(0, .25, 0), (0, -.05, .04), (0, -.3, .1)], [(.5, .36), (.56, .42), (.52, .36)], frog, 8)
    p.finish("neck.frog", .5, [("head", (0, -.25, .1), .5)])
    p = Part(); p.tube([(0, .25, 0), (0, -.1, .02), (0, -.45, .08), (0, -.7, .14)], [(.44, .34), (.5, .4), (.46, .36), (.4, .3)], croc, 8)
    for y in (-.15, -.45): p.cone((0, y, .35), (0, y + .12, .66), .15, croc)
    p.finish("neck.croc", .44, [("head", (0, -.65, .14), .42)])

    # ---- heads
    p = Part(); p.tube([(0, .35, .05), (0, .1, .1), (0, -.25, .1), (0, -.45, .02)], [.3, (.48, .45), (.45, .42), .28], fur, 8)
    p.tube([(0, -.3, -.06), (0, -.62, -.08), (0, -.85, -.06)], [(.27, .22), (.23, .19), (.18, .14)], cream, 6)
    p.box((0, -.87, .04), (.2, .12, .14), dark); p.eyes(.22, -.42, .24, .16, white, black)
    for d in (-1, 1): p.tube([(d * .36, 0, .46), (d * .56, -.02, .3), (d * .6, -.05, -.12)], [(.1, .16), (.08, .2), (.05, .1)], dark, 4)
    p.finish("head.dog", .38)
    p = Part(); p.tube([(0, .25, 0), (0, .05, .1), (0, -.2, .1), (0, -.34, .06)], [.18, .32, .28, .14], feather)
    p.cone((0, -.28, .06), (0, -.68, -.02), .15, orange)
    for y, h in ((-.18, .62), (.0, .72), (.18, .6)): p.cone((0, y, .32), (0, y + .06, h), .11, red)
    for d in (-1, 1): p.cone((d * .07, -.32, -.02), (d * .08, -.33, -.32), .08, red)
    p.eyes(.23, -.17, .17, .12, white, black); p.finish("head.chicken", .24)
    p = Part(); p.tube([(0, .3, -.02), (0, .05, .03), (0, -.3, .02), (0, -.65, -.03)], [(.24, .2), (.44, .26), (.38, .22), (.2, .12)], snake, 6)
    p.box((0, -.78, -.06), (.05, .3, .02), red)
    for d in (-1, 1): p.box((d * .05, -.98, -.06), (.04, .16, .02), red)
    p.eyes(.27, -.32, .18, .13, yellow, black); p.finish("head.snake", .28)
    p = Part(); p.tube([(0, .4, 0), (0, .05, .05), (0, -.35, .02), (0, -.6, -.03)], [(.5, .3), (.72, .38), (.64, .3), (.36, .18)], frog, 8)
    p.tube([(0, .1, -.15), (0, -.35, -.13), (0, -.62, -.1)], [(.62, .2), (.6, .17), (.35, .1)], frogb, 8)
    for d in (-1, 1): p.tube([(d * .38, .05, .25), (d * .4, -.02, .5)], [.2, .17], frog, 6)
    p.eyes(.4, -.13, .5, .22, yellow, black); p.finish("head.frog", .5)
    p = Part(); p.tube([(0, .35, 0), (0, .05, .05), (0, -.3, .05), (0, -.8, 0), (0, -1.4, 0)], [(.36, .28), (.5, .34), (.4, .25), (.27, .13), (.23, .11)], croc, 6)
    p.tube([(0, .1, -.18), (0, -.5, -.18), (0, -1.35, -.16)], [(.42, .16), (.3, .1), (.2, .07)], crocb, 6)
    for y in (-.6, -.85, -1.1, -1.32):
        for d in (-1, 1): p.cone((d * .23, y, -.02), (d * .25, y, -.24), .06, white, 3)
    for d in (-1, 1): p.box((d * .22, -.18, .34), (.2, .26, .16), croc)
    p.eyes(.24, -.3, .36, .13, yellow, black); p.finish("head.croc", .42)

    # ---- legs: modelled as the +X one, the assembler mirrors it. Lowest point = sole
    def paw(p, x, y, z): p.box((x, y - .1, z), (.32, .46, .17), cream)
    p = Part(); p.tube([(0, 0, .2), (0, 0, 0), (.03, .08, -.55), (.03, .02, -1.1)], [.2, .28, .18, .14], fur, 6); paw(p, .03, 0, -1.14); p.finish("front_legs.dog", .28)
    p = Part(); p.tube([(0, .05, .2), (0, 0, -.05), (.03, -.12, -.45), (.03, .2, -.8), (.03, .1, -1.15)], [.22, .34, .24, .14, .13], fur, 6); paw(p, .03, .06, -1.19); p.finish("back_legs.dog", .3)
    for slot in ("front_legs", "back_legs"):
        p = Part(); p.tube([(0, .02, .2), (0, 0, 0), (.02, -.08, -.45), (.02, .05, -.65)], [.2, .3, .2, .1], feather, 6)
        p.tube([(.02, .03, -.55), (.02, .12, -.75), (.02, 0, -1.3)], [.07, .07, .06], orange, 5)
        for a in (-.5, 0, .5, math.pi): p.tube([(.02, 0, -1.3), (.02 + math.sin(a) * .4, -math.cos(a) * .4, -1.33)], [.07, .035], orange, 4)
        p.finish(slot + ".chicken", .27)
    p = Part(); p.tube([(-.05, -.1, .05), (.1, .1, 0), (.2, .55, -.08), (.16, 1.0, .02)], [(.06, .18), (.09, .36), (.08, .32), (.03, .1)], wing, 6); p.finish("front_legs.wing", .25, supports=False)
    p = Part(); p.tube([(-.1, 0, .05), (.05, 0, 0), (.32, .1, -.25), (.28, -.05, -.62)], [.16, .2, .13, .1], frog, 6)
    for a in (-.6, 0, .6): p.tube([(.28, -.05, -.64), (.28 + math.sin(a) * .36, -.05 - math.cos(a) * .36, -.67)], [.08, .06], frogb, 4)
    p.finish("front_legs.frog", .22)
    p = Part(); p.tube([(-.1, .1, .05), (.05, 0, .02), (.42, -.5, .1), (.5, -.55, .02), (.4, .28, -.42), (.42, .2, -.6)], [.2, .28, .21, .16, .11, .09], frog, 6)
    for a in (-.5, 0, .5): p.tube([(.42, .2, -.62), (.42 + math.sin(a) * .6, .2 - math.cos(a) * .6, -.65)], [.09, .07], frogb, 4)
    p.finish("back_legs.frog", .28)
    for slot, k in (("front_legs", 1), ("back_legs", 1.12)):
        p = Part(); p.tube([(-.15, 0, .05), (.05, 0, 0), (.42 * k, .06, -.12), (.46 * k, -.02, -.6)], [.2, .27 * k, .2 * k, .16], croc, 6)
        p.box((.46 * k, -.1, -.64), (.36, .46, .14), croc)
        for d in (-.12, 0, .12): p.cone((.46 * k + d, -.3, -.66), (.46 * k + d, -.48, -.7), .06, white, 3)
        p.finish(slot + ".croc", .27)

    # ---- tails
    p = Part(); p.tube([(0, -.15, -.05), (0, .15, .15), (0, .35, .5), (0, .25, .85), (0, .02, .95)], [.14, .15, .14, .11, .05], fur, 5); p.finish("tail.dog", .15)
    p = Part()
    for i in range(5):
        a = (i - 2) * .32
        p.tube([(0, -.15, 0), (math.sin(a) * .35, .35, .35), (math.sin(a) * .8, .6, .55 + math.cos(a) * .45)], [.09, (.17, .05), (.06, .03)], wing if i % 2 else feather, 4)
    p.finish("tail.chicken", .2)
    p = Part(); p.tube([(0, -.2, 0), (.05, .3, -.02), (.2, .8, -.06), (.0, 1.3, -.08), (-.12, 1.7, .05)], [.26, .25, .19, .13, .08], snake, 6)
    for i in range(4): p.box((-.13, 1.76 + i * .1, .1 + i * .07), (.2 - i * .03, .08, .18 - i * .03), rattle)
    p.finish("tail.snake", .26)
    p = Part(); p.tube([(0, -.25, 0), (0, .3, 0), (0, 1.0, -.06), (0, 1.9, -.1)], [(.34, .28), (.33, .28), (.2, .2), (.05, .06)], croc, 7)
    for i in range(5): p.cone((0, .05 + i * .34, .2 - i * .035), (0, .2 + i * .34, .52 - i * .06), .13 - i * .012, croc)
    p.finish("tail.croc", .34)
