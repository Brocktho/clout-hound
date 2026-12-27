"""Clothing test: one hoodie, painted onto the skin or worn as a shell, from the same fabric and masks.

    blender -b --factory-startup --python hoodie_test.py               rebuilds hoodie_test.blend
    blender -b --factory-startup --python hoodie_test.py -- --repaint  also resets the fabric and masks!

hoodie_fabric.png        the cloth, on the same 128px layout as the animals
hoodie_mask_up/down.png  white where the cloth shows, one per wear style
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "..", "flipbook_kit")
sys.path.insert(0, KIT)
sys.dont_write_bytecode = True
import mix
from make_chicken import SHEET, SIZE
from dog_parts import Sheet, mix as blend, rgb

HEM = .80  # where the hem is drawn on the fabric's "body" area
# waist: how far along each body the hem lands. comb: how far a raised hood lifts it. skip: areas that mean something else on this animal
FIT = {"corgi": {"waist": .56, "skip": ()}, "chicken": {"waist": .84, "skip": ("wing",), "comb": .11}}
AREAS = ("head", "neck", "body", "wing")
STYLES = ("down", "up")


# ------------------------------------------------------------------ paint
def fabric():
    s = Sheet(3)
    blue, dark, light, cord = rgb(52, 104, 150), rgb(28, 58, 92), rgb(96, 150, 190), rgb(236, 230, 214)
    cloth = lambda f, t=0: blend(blend(blue, dark, t), light if f > 0 else dark, abs(f) * .16)
    rib = lambda t: dark if t % 1 < .4 else blend(blue, dark, .25)

    def body(u, v, f):
        if u > HEM - .09:
            return rib(v * 15)
        pocket = .22 < u < .56 and v > .74
        if pocket and (u < .245 or u > .535 or v < .775):
            return dark
        return cloth(f, max(0, v - .6) * .6)

    def neck(u, v, f):
        if .86 < v < .905 and .12 < u < .75:
            return rgb(150, 140, 120) if u > .69 else cord
        return cloth(f, max(0, .2 - u) * 2)

    head = lambda u, v, f: dark if u < .05 or v < .035 else cloth(f, max(0, u - .7))
    sleeve = lambda u, v, f: rib(v * 9) if u > .52 else cloth(f)
    for a, fn in (("body", body), ("neck", neck), ("head", head), ("wing", sleeve)):
        s.fill(a, fn, 3)
    return s.img


def mask(style):
    s = Sheet()
    show = lambda c: rgb(255, 255, 255) if c else rgb(0, 0, 0)
    for a in SHEET:
        s.fill(a, lambda u, v, f, a=a: show({"body": u < HEM, "neck": style == "up" or u > .16, "head": style == "up", "wing": u < .62}.get(a, False)))
    return s.img


def png(name, img=None):
    path = os.path.join(HERE, name)
    if img is not None and ("--repaint" in sys.argv or not os.path.exists(path)):
        im = bpy.data.images.new(name, SIZE, SIZE, alpha=True)
        im.pixels = img[::-1].astype("f").ravel()
        im.filepath_raw, im.file_format = path, "PNG"
        im.save(); bpy.data.images.remove(im)
    return read(path)


def read(path):
    im = bpy.data.images.load(path)
    a = np.array(im.pixels[:]).reshape(SIZE, SIZE, 4)[::-1].copy()
    bpy.data.images.remove(im)
    return a


def to_fabric(animal, area, u):
    """Slides the hem to this animal's waist: where on the fabric does this point of the animal look?"""
    if area != "body":
        return u
    w = FIT[animal]["waist"]
    return u / w * HEM if u <= w else HEM + (u - w) / (1 - w) * (1 - HEM)


def painted(animal, cloth, m):
    """The animal's own sheet with the hoodie laid over it."""
    out = read(os.path.join(KIT, animal + "_sheet.png"))
    for area in AREAS:
        if area in FIT[animal]["skip"]:
            continue
        x, y, w, h = SHEET[area]
        for i in range(w):
            k = min(w - 1, int(to_fabric(animal, area, (i + .5) / w) * w))
            on = m[y:y + h, x + k, :1] > .5
            out[y:y + h, x + i] = np.where(on, cloth[y:y + h, x + k], out[y:y + h, x + i])
    return out


def material(name, img):
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=True)
    im.pixels = img[::-1].astype("f").ravel(); im.pack()
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; t.interpolation = "Closest"
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 1; b.inputs["Specular IOR Level"].default_value = 0
    c = nt.nodes.new("ShaderNodeMath"); c.operation = "GREATER_THAN"; c.inputs[1].default_value = .5
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], c.inputs[0]); nt.links.new(c.outputs[0], b.inputs["Alpha"])
    return m


# ------------------------------------------------------------------ shell
def sheet_uv(area, u, v):
    x, y, w, h = SHEET[area]
    return (x + .5 + u * (w - 1)) / SIZE, 1 - (y + .5 + v * (h - 1)) / SIZE


def read_faces(me):
    """Every face as (area, [(position, u, v, vertex index)])."""
    out = []
    for f in me.polygons:
        px = [(me.uv_layers[0].data[i].uv.x * SIZE, (1 - me.uv_layers[0].data[i].uv.y) * SIZE) for i in f.loop_indices]
        cx, cy = sum(p[0] for p in px) / len(px), sum(p[1] for p in px) / len(px)
        area = next(a for a, (x, y, w, h) in SHEET.items() if x <= cx <= x + w and y <= cy <= y + h)
        x, y, w, h = SHEET[area]
        out.append((area, [(me.vertices[i].co.copy(), (p[0] - x - .5) / (w - 1), (p[1] - y - .5) / (h - 1), i) for i, p in zip(f.vertices, px)]))
    return out


def clip(pts, cut, keep_above):
    """Trims a face at one distance along its tube. Points are (position, u, v, normal)."""
    side = lambda p: (p[1] - cut) * (1 if keep_above else -1)
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        if side(a) >= -1e-6:
            out.append(a)
        if side(a) * side(b) < -1e-12:
            t = side(a) / (side(a) - side(b))
            out.append((a[0].lerp(b[0], t), cut, a[2] + (b[2] - a[2]) * t, a[3].lerp(b[3], t)))
    return out if len(out) > 2 else []


def span(m, animal, area):
    """The stretch of a tube the mask covers, in the animal's own terms."""
    x, y, w, h = SHEET[area]
    on = np.where((m[y:y + h, x:x + w, 0] > .5).any(axis=0))[0]
    if not len(on) or area in FIT[animal]["skip"]:
        return None
    a, b = on[0] / w, (on[-1] + 1) / w
    if area == "body":
        b = b / HEM * FIT[animal]["waist"]
    return a, min(1, b)


def bump(x, mid, wide):
    return max(0, 1 - ((x - mid) / wide) ** 2)


def puff(area, p, u, v, n, a, b):
    """Where a skin point moves to become cloth."""
    if area == "body":  # loose, then gathered into the hem
        return p + n * (.055 + .06 * bump(u, b * .72, b * .3) - (.02 if u > b - .02 else 0))
    if area == "wing":
        return p + n * (.05 + .035 * bump(u, b * .72, .25))
    if area == "head":  # stands off the skull, with a soft peak behind the crown
        q = p + n * (.075 + .02 * bump(u, 0, .2))
        if u < .02:
            q.y -= .07
        k = bump(u, .52, .42) * max(0, 1 - v / .55)
        return q + Vector((0, .13, .09)) * k
    return p + n * .06


LOOPS = {"body": (.55, .84), "wing": (.55, .84), "head": (.35, .52), "neck": ()}  # extra loops, as a share of the covered stretch


def dress(o, animal, m, cloth_mat, wear):
    """A new mesh: the skin that still shows, plus the shell over it."""
    faces = read_faces(o.data)
    verts, polys, uvs, mats = [], [], [], []

    def add(pts, slot):
        i = len(verts)
        verts.extend(p[0] for p in pts); uvs.extend(p[1] for p in pts)
        polys.append(range(i, i + len(pts))); mats.append(slot)

    normal = {}
    for area, pts in faces:
        c = [p[0] for p in pts]
        n = sum(((c[k] - c[0]).cross(c[k + 1] - c[0]) for k in range(1, len(c) - 1)), Vector())
        for p in pts:
            normal.setdefault((area, p[3]), Vector()).__iadd__(n)
    for area, pts in faces:
        s = span(m, animal, area) if area in AREAS else None
        pts = [(p, u, v, normal[area, i].normalized()) for p, u, v, i in pts]
        if not s:
            push = Vector((.07, 0, 0)) if area == "wing" and "wing" in FIT[animal]["skip"] else Vector()  # wings sit outside the cloth
            if area == "comb" and wear == "up":
                push = Vector((0, 0, FIT[animal].get("comb", 0)))
            add([(p + push, sheet_uv(area, u, v)) for p, u, v, _ in pts], 0)
            continue
        a, b = s
        for keep in ((clip(pts, a + .03, False) if a > 0 else []), (clip(pts, b - .03, True) if b < 1 else [])):
            if keep:
                add([(p, sheet_uv(area, u, v)) for p, u, v, _ in keep], 0)
        cuts = [a] + [a + (b - a) * k for k in LOOPS[area]] + [b]
        for lo, hi in zip(cuts, cuts[1:]):
            piece = clip(pts, lo, True) if lo > 0 else pts
            piece = clip(piece, hi, False) if piece and hi < 1 else piece
            if not piece or (max(p[1] for p in piece) - min(p[1] for p in piece) < 1e-5 and not (piece[0][1] < 1e-5 and lo == 0 or piece[0][1] > .999 and hi == 1)):
                continue
            look = lambda u, v: sheet_uv(area, to_fabric(animal, area, min(u, b - 1e-4)), v)
            out = [puff(area, p, u, v, n, a, b) for p, u, v, n in piece]
            add([(q, look(u, v)) for q, (p, u, v, n) in zip(out, piece)], 1)
            for i in range(len(piece)):  # turn the open edges inwards, so the cloth has thickness
                j = (i + 1) % len(piece)
                for edge, real in ((a, a > 0 or area == "head"), (b, b < 1)):
                    if real and abs(piece[i][1] - edge) < 1e-5 and abs(piece[j][1] - edge) < 1e-5:
                        flat = look(edge, 0)
                        add([(out[j], flat), (out[i], flat), (piece[i][0] - piece[i][3] * .02, flat), (piece[j][0] - piece[j][3] * .02, flat)], 1)
    if o.name.startswith("neck") and wear == "down":
        for f in hood_down(faces):
            add(f, 1)
    me = bpy.data.meshes.new(o.name + " " + wear)
    me.from_pydata(verts, [], [list(f) for f in polys])
    layer = me.uv_layers.new(name="UVMap")
    for l, t in zip(layer.data, uvs):
        l.uv = t
    me.materials.append(o.data.materials[0]); me.materials.append(cloth_mat)
    for f, s in zip(me.polygons, mats):
        f.material_index = s
    return me


def hood_down(faces, at=.34, steps=10):
    """The empty hood: a fat roll of cloth round the back of the neck, thinning out towards the throat."""
    cut = []
    for area, pts in faces:
        if area == "neck":
            cut += [q for q in clip([(p, u, v, Vector()) for p, u, v, _ in pts], at, True) if abs(q[1] - at) < 1e-5]
    top, low = min(cut, key=lambda q: q[2])[0], max(cut, key=lambda q: q[2])[0]
    mid = (top + low) / 2
    up, tall, wide = (top - low).normalized(), (top - low).length / 2, max(abs(q[0].x) for q in cut)
    down = Vector((1, 0, 0)).cross(up)
    if down.z > 0:
        down = -down
    rows = []
    for i in range(steps + 1):
        a = math.radians(-150 + 300 * i / steps)
        k = .5 + .5 * math.cos(a * 1.2)  # 1 at the back of the neck, 0 at the ends
        out = (Vector((1, 0, 0)) * math.sin(a) * tall + up * math.cos(a) * wide).normalized()
        c = mid + Vector((1, 0, 0)) * math.sin(a) * wide + up * math.cos(a) * tall + down * .16 * (1 - k)  # sags towards the throat
        r, long = .01 + .17 * k, .03 + .28 * k
        # lip near the neck, rolled rim, fat outside, tucked end
        prof = [(.0, -.05 - .07 * k), (.6 * r + .06, -.05 - .15 * k), (r + .07, -.02 * k), (r * 1.15 + .06, long * .55), (.03, long)]
        rows.append([c + out * x + down * y for x, y in prof])
    out = []
    for i in range(steps):
        for j in range(4):
            q = [rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]]
            t = lambda i, j: sheet_uv("head", .02 if j == 0 else (.03, .10, .30, .55, .8)[j], abs(1 - 2 * i / steps) * .9 + .05)
            out.append(list(zip(q, [t(i, j), t(i + 1, j), t(i + 1, j + 1), t(i, j + 1)])))
    return out


# ------------------------------------------------------------------ outfits
SKIN, CLOTH, MASKS = {}, {}, {}


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mix.ANIMALS = list(FIT)
    mix.load_parts()
    CLOTH["img"] = png("hoodie_fabric.png", fabric())
    CLOTH["mat"] = material("hoodie", CLOTH["img"])
    for s in STYLES:
        MASKS[s] = png(f"hoodie_mask_{s}.png", mask(s))
    for a in FIT:
        for s in mix.SLOTS:
            SKIN[f"{s}.{a}"] = bpy.data.objects[f"{s}.{a}"].data


def wear(look, style):
    """look: "bare", "painted" or "shell". Everything build() makes after this wears it."""
    for me in list(bpy.data.meshes):  # poses cached for the last outfit
        if any(me.name == f"{n} {p}" for n in SKIN for p in ("forward", "back", "lift", "thrust", "tuck", "left", "right")):
            me.name = "old " + me.name
    for a in FIT:
        sheet = material(f"{a} {style}", painted(a, CLOTH["img"], MASKS[style])) if look == "painted" else None
        for s in mix.SLOTS:
            o = bpy.data.objects[f"{s}.{a}"]
            o.data = SKIN[o.name]
            if look == "painted":
                o.data = o.data.copy(); o.data.materials[0] = sheet
            elif look == "shell":
                o.data = dress(o, a, MASKS[style], CLOTH["mat"], style)


LOOKS = [("bare", "down"), ("painted", "down"), ("shell", "down"), ("painted", "up"), ("shell", "up")]


def light():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.55, .65, .8, 1); bg.inputs[1].default_value = .8
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 2.2; sun.rotation_euler = (.6, -.6, 0)
    sc.collection.objects.link(sun); sc.view_settings.view_transform = "Standard"


if __name__ == "__main__":
    setup()
    for i, (look, style) in enumerate(LOOKS):
        wear(look, style)
        for j, a in enumerate(FIT):
            mix.build(f"{a} {look} {style}", (i * 3, j * 5, 0), **{s: a for s in mix.SLOTS})
    light()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "hoodie_test.blend"))
