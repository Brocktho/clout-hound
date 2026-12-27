"""Cuts the game's pug (assets/DogAndBoard1.glb) into kit parts. The GLB itself is not modified.

Cuts are in the pug's own coordinates. Neighbouring parts overlap a little so joints
stay closed when the piece next door comes from another animal.
"""
import bpy, bmesh, os
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ART = os.path.join(ROOT, "entities/player/characters/pug/art")
TEX = {"HeadSlot": "pug_face", "BodySlot": "pug_hoodie", "LegSlot": "pug_legs", "ShortsSlot": "pug_shorts"}
MID = .02                                   # the model sits slightly off centre
AXIS = Vector((0, -.82, .57)).normalized()  # direction the neck points
BODY, NECK, HEAD = Vector((MID, 0, 1.8)), Vector((MID, -.85, 2.1)), Vector((MID, -1.2, 2.47))
FRONT, BACK = Vector((.38, -.68, 1.35)), Vector((.38, 1.08, 1.5))


def load_pug():
    before = set(bpy.data.objects)
    scenes, cols = set(bpy.data.scenes), set(bpy.data.collections)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets/DogAndBoard1.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    src = next(o for o in new if o.name.startswith("Cube.003"))
    me = src.data.copy()
    me.transform(src.matrix_basis)
    for o in new:
        bpy.data.objects.remove(o)
    for s in [s for s in bpy.data.scenes if s not in scenes]:
        bpy.data.scenes.remove(s)
    for c in [c for c in bpy.data.collections if c not in cols]:
        bpy.data.collections.remove(c)
    for i, m in enumerate(me.materials):
        key = m.name.split(".")[0]
        mat = bpy.data.materials.new("pug_" + key)
        mat.use_nodes = True
        b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Roughness"].default_value = 1
        b.inputs["Specular IOR Level"].default_value = 0
        t = mat.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(ART, TEX[key] + ".png"), check_existing=True)
        mat.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
        me.materials[i] = mat
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    for f in bm.faces:
        f.smooth = False
    return bm, list(me.materials)


def cap(bm):
    """Close open cuts, colouring them like the surface next to them."""
    uv = bm.loops.layers.uv.active
    edges = [e for e in bm.edges if e.is_boundary]
    if not edges:
        return
    for f in bmesh.ops.holes_fill(bm, edges=edges, sides=0)["faces"]:
        near = next((n for e in f.edges for n in e.link_faces if n is not f), None)
        if near:  # one flat colour, sampled from the middle of a neighbouring face
            mid = sum((l[uv].uv for l in near.loops), Vector((0, 0))) / len(near.loops)
            for l in f.loops:
                l[uv].uv = mid
            f.material_index = near.material_index
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def keep(src, planes):
    """The part of the pug in front of every (point, normal) plane."""
    bm = src.copy()
    for co, no in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_inner=True)
        cap(bm)
    return bm


def carve(bm, planes):
    """Remove the region in front of every plane."""
    for co, no in planes:
        co, no = Vector(co), Vector(no)
        others = [(Vector(c), Vector(n)) for c, n in planes if Vector(n) != no]
        faces = [f for f in bm.faces if all(any((v.co - c).dot(n) > 0 for v in f.verts) for c, n in others)]
        geom = {g for f in faces for g in [f, *f.edges, *f.verts]}
        bmesh.ops.bisect_plane(bm, geom=list(geom), plane_co=co, plane_no=no)
    gone = [f for f in bm.faces if all((f.calc_center_median() - Vector(c)).dot(Vector(n)) > 0 for c, n in planes)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    cap(bm)


def add_pug():
    pug, mats = load_pug()
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    head = keep(pug, [(HEAD - AXIS * .1, AXIS)])
    neck = keep(pug, [(NECK - AXIS * .2, AXIS), (HEAD + AXIS * .08, -AXIS)])
    front = keep(pug, [((0, 0, 1.42), -Z), ((MID + .03, 0, 0), X), ((0, -.3, 0), -Y)])
    back = keep(pug, [((0, 0, 1.6), -Z), ((MID + .03, 0, 0), X), ((0, .75, 0), Y)])
    body = keep(pug, [(NECK, -AXIS)])
    carve(body, [((0, 0, 1.2), -Z), ((0, -.35, 0), -Y)])
    carve(body, [((0, 0, 1.3), -Z), ((0, .78, 0), Y)])

    def finish(slot, bm, origin, joint, sockets=()):
        me = bpy.data.meshes.new(f"{slot}.pug")
        for m in mats:
            me.materials.append(m)
        bmesh.ops.translate(bm, verts=bm.verts, vec=-origin)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(me.name, me)
        ob["joint_radius"] = joint
        col = bpy.data.collections["PARTS " + slot]
        col.objects.link(ob)
        for name, pos, r in sockets:
            e = bpy.data.objects.new(f"{ob.name}:{name}", None)
            e.empty_display_type, e.empty_display_size = "SPHERE", r
            e.location, e.parent, e.hide_render = pos - origin, ob, True
            col.objects.link(e)

    finish("head", head, HEAD, .42)
    finish("neck", neck, NECK, .46, [("head", HEAD, .42)])
    finish("front_legs", front, FRONT, .28)
    finish("back_legs", back, BACK, .32)
    finish("body", body, BODY, .5, [("neck", NECK, .46), ("front_legs", FRONT, .28), ("back_legs", BACK, .32),
                                    ("tail", Vector((MID, 1.4, 2.0)), .16)])
    pug.free()
