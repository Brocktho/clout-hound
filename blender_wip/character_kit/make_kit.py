"""Regenerates animal_kit.blend from scratch (overwrites it!):
    blender -b --factory-startup --python make_kit.py
"""
import bpy, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import make_parts, pug_parts, dog_breeds, assemble

make_parts.make_library()
pug_parts.add_pug()
dog_breeds.add_breeds()
sc = bpy.context.scene
ink = make_parts.material("label_ink", (.05, .05, .07), (.05, .05, .07))


def label(text, loc, size, col, align="CENTER"):
    c = bpy.data.curves.new(text, "FONT"); c.body = text; c.size = size; c.align_x = align
    c.materials.append(ink)
    o = bpy.data.objects.new("label " + text, c); o.location = loc; o.rotation_euler = (1.5708, 0, 1.5708)
    col.objects.link(o)


# parts laid out as a wall: one row per slot, one column per animal (seen side-on from +X)
WALL = Vector((-26, -11, 17))
cols = make_parts.ANIMALS + ["pug", "wing"] + list(dog_breeds.BREEDS)
for r, slot in enumerate(make_parts.SLOTS):
    label(slot.replace("_", " "), WALL + Vector((0, -4.3, -r * 3.1)), .6, bpy.data.collections["PARTS"], "LEFT")
    for a in assemble.options(slot):
        bpy.data.objects[f"{slot}.{a}"].location = WALL + Vector((0, 1.8 + cols.index(a) * 4.2, -r * 3.1 - (.9 if slot == "neck" else 0)))
for a in cols:
    label(a.replace("_", " "), WALL + Vector((0, 1.8 + cols.index(a) * 4.2, 1.9)), .6, bpy.data.collections["PARTS"])

R = lambda h, n, b, f, k, t: dict(head=h, neck=n, body=b, front_legs=f, back_legs=k, tail=t)
CHARACTERS = {
    "Dog": R("dog", "dog", "dog", "dog", "dog", "dog"),
    "Chicken": R("chicken", "chicken", "chicken", "wing", "chicken", "chicken"),
    "Snake": R("snake", "snake", "snake", None, None, "snake"),
    "Frog": R("frog", "frog", "frog", "frog", "frog", None),
    "Croc": R("croc", "croc", "croc", "croc", "croc", "croc"),
    "Snog": R("dog", "snake", "dog", "chicken", "chicken", "croc"),
    "Crocken": R("croc", "chicken", "chicken", "wing", "chicken", "snake"),
    "Froodle": R("frog", "dog", "dog", "dog", "frog", "chicken"),
    "Cluckodile": R("chicken", "snake", "croc", "dog", "croc", "croc"),
    "Hissbark": R("snake", "croc", "frog", "chicken", "dog", "dog"),
    "Pug": R("pug", "pug", "pug", "pug", "pug", None),
    "Pugodile": R("pug", "pug", "croc", "croc", "croc", "croc"),
    "Pugken": R("pug", "chicken", "chicken", "wing", "chicken", "chicken"),
    "Snug": R("pug", "snake", "pug", "chicken", "chicken", "snake"),
    "Hopdog": R("chicken", "pug", "pug", "pug", "frog", "dog"),
}
show = bpy.data.collections.new("Labels"); sc.collection.children.link(show)
rows = [list(CHARACTERS.items())[i:i + 5] for i in range(0, 15, 5)]
rows.append([(b.replace("_", " ").title(), R(*[b] * 6)) for b in dog_breeds.BREEDS])
rows.append([
    ("Corgweiler", R("rottweiler", "corgi", "corgi", "corgi", "corgi", "corgi")),
    ("Chi-Rott", R("chihuahua", "chihuahua", "rottweiler", "rottweiler", "rottweiler", "chihuahua")),
    ("Shibull", R("shiba", "bulldog", "bulldog", "bulldog", "bulldog", "shiba")),
    ("Golden Croctriever", R("golden_retriever", "golden_retriever", "croc", "croc", "croc", "golden_retriever")),
    ("German Snekherd", R("german_shepherd", "snake", "german_shepherd", "german_shepherd", "german_shepherd", "german_shepherd")),
])
for r, row in enumerate(rows):
    for i, (n, rec) in enumerate(row):
        x, y = (r - 1) * 12, (i - (len(row) - 1) / 2) * 6.2
        assemble.build(n, (x, y, 0), **rec)
        label(n, (x + 1.6, y, -.65), .55, show)
assemble.make_walk_and_idle()
bpy.data.texts.load(os.path.join(HERE, "assemble.py"))
t = bpy.data.texts["assemble.py"]; body = t.as_string(); bpy.data.texts.remove(t)
t = bpy.data.texts.new("assemble.py"); t.write(body)

w = bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.55, .65, .8, 1); bg.inputs[1].default_value = .75
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 2.6; sun.rotation_euler = (.35, .75, 0); sc.collection.objects.link(sun)
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = "BLENDER_EEVEE"; sc.view_settings.view_transform = "Standard"
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
cam.location = (74, -20, 16); cam.data.lens = 34
cam.rotation_euler = (Vector((10, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "animal_kit.blend"))
