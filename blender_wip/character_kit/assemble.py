"""Builds characters out of the part library in this .blend.

    build("my_guy", head="dog", neck="snake", body="dog",
          front_legs="chicken", back_legs="chicken", tail="croc")

Leave a slot out (or pass None) for nothing there. In Blender: Text Editor > Run Script,
then use the "Animal Kit" tab in the 3D view's sidebar (N key).
To add a part: model a mesh named "<slot>.<animal>" with its origin at the plug-in point,
and parent empties to it named "<slot>.<animal>:<socket>" (bodies and necks need them).

    add_skeleton("my_guy")   one skinned mesh + a skeleton, ready to pose and animate
    export("my_guy")         writes my_guy.glb, with every animation in this file, for Godot

Every character gets the same bone names, so one animation plays on all of them.
"""
import bpy, math, os, re
from mathutils import Matrix, Vector

SLOTS = ["head", "neck", "body", "front_legs", "back_legs", "tail"]
MAX_PITCH = math.radians(32)
GAME_SCALE = .5  # player.tscn shows the original pug at half size
EXPORT_DIR = "//../../entities/player/characters"


def options(slot):
    return sorted(o.name.split(".", 1)[1] for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(slot + ".") and "library_part" not in o)


def part(slot, animal):
    ob = bpy.data.objects.get(f"{slot}.{animal}")
    if not ob:
        raise ValueError(f"No {slot} called '{animal}'. Available: {', '.join(options(slot))}")
    return ob


def socket(ob, name):
    e = bpy.data.objects.get(f"{ob.name}:{name}")
    if not e:
        raise ValueError(f"{ob.name} needs an empty named '{ob.name}:{name}'")
    return e.location.copy(), e.empty_display_size


def fit(ob, radius):
    """Nudge a part's size towards its socket, without losing its own proportions."""
    return max(.75, min(1.4, (radius / ob.get("joint_radius", radius)) ** .6))


def low(ob):
    return min(v.co.z for v in ob.data.vertices)


def build(name, location=(0, 0, 0), **recipe):
    unknown = set(recipe) - set(SLOTS)
    if unknown:
        raise ValueError(f"Unknown slot(s): {unknown}")
    if not recipe.get("body"):
        raise ValueError("A character needs a body")
    src = {s: part(s, a) for s, a in recipe.items() if a}
    body = src["body"]

    # How high must each end of the body be for the feet to touch the ground?
    legs, ends = {}, {}
    for s in ("front_legs", "back_legs"):
        pos, r = socket(body, s)
        if s in src:
            k = fit(src[s], r)
            legs[s] = [pos, k]
            if src[s].get("supports", True):
                ends[s] = -low(src[s]) * k
    belly = -low(body)
    pitch = 0
    if len(ends) == 2:  # tilt the body when front and back legs differ in length
        f, b = legs["front_legs"][0], legs["back_legs"][0]
        lo, hi = -MAX_PITCH, MAX_PITCH
        err = lambda a: (b.y - f.y) * math.sin(a) + (b.z - f.z) * math.cos(a) - (ends["back_legs"] - ends["front_legs"])
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if err(mid) < 0 else (lo, mid)
        pitch = (lo + hi) / 2
    elif len(ends) == 1:  # one pair of legs: stand on them like a bird
        s = next(iter(ends))
        legs[s][0].y *= .35
    rot = Matrix.Rotation(pitch, 4, "X")
    if ends:
        height = max(ends[s] - (rot @ legs[s][0]).z for s in ends)
        # short legs on a deep body: lift the belly off the ground (the legs stretch to match)
        height = max(height, .03 - min((rot @ v.co).z for v in body.data.vertices))
    else:
        height = belly
    body_m = Matrix.Translation(Vector(location) + Vector((0, 0, height))) @ rot

    old = bpy.data.collections.get(name)
    had_skeleton, action = False, None
    if old:
        rig = skeleton_of(old)
        if rig:
            had_skeleton, action = True, rig.animation_data and rig.animation_data.action
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(old)
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)

    def place(slot, label, world, parent=None, parent_world=None):
        o = bpy.data.objects.new(f"{name} {label}", src[slot].data)
        o["library_part"] = src[slot].name
        col.objects.link(o)
        if parent:
            o.parent = parent
            o.matrix_basis = parent_world.inverted() @ world
        else:
            o.matrix_basis = world
        return o

    def at(parent_world, pos, k, turn=None, mirror=1, stretch=1):
        return Matrix.Translation(parent_world @ pos) @ (turn or Matrix()) @ Matrix.Diagonal((k * mirror, k, k * stretch, 1))

    b = place("body", "body", body_m)
    for s, (pos, k) in legs.items():
        # past the tilt limit, the shorter pair stretches down to the ground
        stretch = (height + (rot @ pos).z) / ends[s] if s in ends else 1
        for side, d in (("L", 1), ("R", -1)):
            turn = None if s in ends else rot
            place(s, f"{s}.{side}", at(body_m, Vector((pos.x * d, pos.y, pos.z)), k, turn, d, stretch), b, body_m)
    if "tail" in src:
        pos, r = socket(body, "tail")
        place("tail", "tail", at(body_m, pos, fit(src["tail"], r), rot), b, body_m)
    pos, r = socket(body, "neck")
    parent, pw = b, body_m
    if "neck" in src:
        k = fit(src["neck"], r)
        pw = at(body_m, pos, k, Matrix.Rotation(pitch * .5, 4, "X"))
        parent = place("neck", "neck", pw, b, body_m)
        pos, r = socket(src["neck"], "head")
        r *= k
    if "head" in src:
        place("head", "head", at(pw, pos, fit(src["head"], r)), parent, pw)
    b["recipe"] = ", ".join(f"{s}={recipe.get(s) or 'none'}" for s in SLOTS)
    if had_skeleton:  # swapping parts on an animated character keeps its skeleton and animation
        b = add_skeleton(name)
        if action:
            play(b, action)
    return b


# ------------------------------------------------------------------ skeleton
def skeleton_of(col):
    return next((o for o in col.objects if o.type == "ARMATURE"), None)


def slice_center(mesh, point, axis):
    """Middle of the mesh where a plane cuts it: how joints find the centre of a limb."""
    hits = []
    for e in mesh.edges:
        a, b = (mesh.vertices[i].co for i in e.vertices)
        da, db = (a - point).dot(axis), (b - point).dot(axis)
        if da * db < 0:
            hits.append(a.lerp(b, da / (da - db)))
    return sum(hits, Vector()) / len(hits) if hits else point


def chain(mesh, start, end, cuts, soft):
    """Joints from start to end, cut at these fractions, and each vertex's share of every bone."""
    axis = end - start
    n = axis.normalized()
    joints = [start] + [slice_center(mesh, start + axis * c, n) for c in cuts] + [end]
    weights = []
    for v in mesh.vertices:
        t, left, w = (v.co - start).dot(n) / axis.length, 1, []
        for c in cuts:
            x = max(0, min(1, (t - c) / (2 * soft) + .5))
            x = x * x * (3 - 2 * x)
            w.append(left * (1 - x))
            left *= x
        weights.append(w + [left])
    return joints, weights


def on_line(p, a, b):
    d = b - a
    return a + d * max(.1, min(.9, (p - a).dot(d) / d.length_squared))


def add_skeleton(name):
    """Turn an assembled character into one skinned mesh on a skeleton."""
    col = bpy.data.collections.get(name)
    if not col:
        raise ValueError(f"No character called '{name}'. Build it first")
    if skeleton_of(col):
        return skeleton_of(col)
    bpy.context.view_layer.update()
    prefix = len(name) + 1
    parts = {o.name[prefix:].split(".0")[0]: o for o in col.objects if "library_part" in o}
    if "body" not in parts:
        raise ValueError(f"'{name}' is not a kit character")
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    # where it stands now, even if it was moved or turned after being built
    at = parts["body"].matrix_world
    floor = min((o.matrix_world @ v.co).z for s, o in parts.items() if s == "body" or "legs" in s for v in o.data.vertices)
    stand = Matrix.Translation((at.translation.x, at.translation.y, floor)) @ Matrix.Rotation(at.to_euler().z, 4, "Z")
    away = stand.inverted()
    recipe = parts["body"]["recipe"]
    meshes, pivots = {}, {}
    for label, o in parts.items():
        m = o.data.copy()
        world = away @ o.matrix_world
        m.transform(world)
        if world.determinant() < 0:
            m.flip_normals()
        m.uv_layers[0].name = "UVMap"
        meshes[label], pivots[label] = m, world.translation.copy()

    bones, skin = [], {}  # bones: (name, parent, head, tail)

    def limb(label, names, parent, start, end, cuts, soft=.07):
        joints, weights = chain(meshes[label], start, end, cuts, soft)
        for i, n in enumerate(names):
            bones.append((n, parent, joints[i], joints[i + 1]))
            parent = n
        skin[label] = (names, weights)
        return parent, joints

    # spine: from the rump to the base of the neck
    body = parts["body"]
    lib = bpy.data.objects[body["library_part"]]
    bw = away @ body.matrix_world
    front = bw @ socket(lib, "neck")[0]
    ys = [v.co.y for v in lib.data.vertices]
    rump = Vector((0, max(ys) * .9 + min(ys) * .1, 0))
    tail_at = bpy.data.objects.get(f"{lib.name}:tail")
    rump.z = tail_at.location.z * .8 if tail_at else 0
    chest, (back, middle, _) = limb("body", ["hips", "chest"], None, bw @ rump, front, [.5], .15)

    neck = chest
    if "neck" in parts:
        w = away @ parts["neck"].matrix_world
        top = w @ socket(bpy.data.objects[parts["neck"]["library_part"]], "head")[0]
        neck, _ = limb("neck", ["neck_1", "neck_2"], chest, pivots["neck"], top, [.5], .2)
    if "head" in parts:
        vs = [v.co for v in meshes["head"].vertices]
        at = pivots["head"]
        limb("head", ["head"], neck, at, Vector((at.x, min(v.y for v in vs), at.z)), [])
    if "tail" in parts:
        at = pivots["tail"]
        tip = max((v.co for v in meshes["tail"].vertices), key=lambda c: (c - at).length)
        limb("tail", ["tail_1", "tail_2", "tail_3"], "hips", at, Vector((at.x, tip.y, tip.z)), [.33, .66], .12)
    for s, short, spine, a, b in (("front_legs", "front", "chest", middle, front), ("back_legs", "back", "hips", back, middle)):
        for side in "LR":
            label = f"{s}.{side}"
            if label not in parts:
                continue
            at, m = pivots[label], meshes[label]
            girdle = f"{'shoulder' if short == 'front' else 'pelvis'}.{side}"
            bones.append((girdle, spine, on_line(at, a, b), at))
            names = [f"{short}_{n}.{side}" for n in ("upper", "lower", "foot")]
            if bpy.data.objects[parts[label]["library_part"]].get("supports", True):
                floor = min(v.co.z for v in m.vertices)
                limb(label, names, girdle, at, Vector((at.x, at.y, floor)), [.5, .84])
                foot = bones.pop()  # the last bone points at the toes, not at the floor
                toes = min((v.co for v in m.vertices if v.co.z < foot[2].z), key=lambda c: c.y, default=foot[3])
                bones.append(foot[:3] + (Vector((foot[2].x, toes.y, floor + (foot[2].z - floor) * .3)),))
            else:
                tip = max((v.co for v in m.vertices), key=lambda c: (c - at).length).copy()
                limb(label, names, girdle, at, tip, [.4, .75], .12)

    # one mesh, sharing the kit's materials
    for label, (names, weights) in skin.items():
        o = bpy.data.objects.new(label, meshes[label])
        col.objects.link(o)
        for i, n in enumerate(names):
            g = o.vertex_groups.new(name=n)
            for v, w in enumerate(weights):
                if w[i] > .001:
                    g.add([v], w[i], "REPLACE")
        skin[label] = o
    for o in parts.values():
        bpy.data.objects.remove(o)
    mesh = skin["body"]
    with bpy.context.temp_override(active_object=mesh, object=mesh, selected_objects=list(skin.values()), selected_editable_objects=list(skin.values())):
        bpy.ops.object.join()
    mesh.name = mesh.data.name = f"{name} mesh"

    arm = bpy.data.armatures.new(f"{name} skeleton")
    rig = bpy.data.objects.new(f"{name} skeleton", arm)
    col.objects.link(rig)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for n, parent, head, tail in bones:
        b = arm.edit_bones.new(n)
        b.head, b.tail = head, tail if (tail - head).length > .02 else head + Vector((0, 0, .02))
        # same roll everywhere: turning on local X always swings a bone forwards or back
        b.align_roll(Vector((1, 0, 0)).cross(b.tail - b.head))
        if parent:
            b.parent = arm.edit_bones[parent]
            b.use_connect = (b.parent.tail - b.head).length < 1e-4
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.matrix_basis, rig.show_in_front, rig["recipe"] = stand, True, recipe
    for b in rig.pose.bones:
        b.rotation_mode = "XYZ"
    mesh.parent = rig
    mesh.modifiers.new("Skeleton", "ARMATURE").object = rig
    return rig


# ------------------------------------------------------------------ animation
def curves(action):
    return [c for layer in action.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves]


def animations():
    """Every action in this file that moves bones."""
    return [a for a in bpy.data.actions if a.slots and any(c.data_path.startswith("pose.bones") for c in curves(a))]


def play(rig, action):
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = action
    ad.action_slot = action.slots[0]


def make_walk_and_idle():
    """Two simple starter loops. "-loop" in the name tells Godot to repeat them."""
    def key(name, frames, pose):
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        slot = action.slots.new("OBJECT", "character")
        bag = action.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
        steps = 8
        for bone, path, axis, fn in pose:
            c = bag.fcurves.new(f'pose.bones["{bone}"].{path}', index=axis)
            for i in range(steps + 1):
                c.keyframe_points.insert(1 + frames * i / steps, fn(2 * math.pi * i / steps))
            c.update()
        action.use_frame_range, action.frame_start, action.frame_end, action.use_cyclic = True, 1, 1 + frames, True
        return action

    wave = lambda size, shift=0, base=0: lambda t: base + size * math.sin(t + shift)
    walk = [("hips", "location", 2, lambda t: -.03 * math.cos(2 * t)), ("neck_1", "rotation_euler", 0, wave(.05, 1)), ("head", "rotation_euler", 0, wave(.05, 2.5))]
    for leg, shift in (("front_{}.L", 0), ("front_{}.R", math.pi), ("back_{}.L", math.pi), ("back_{}.R", 0)):
        walk += [(leg.format("upper"), "rotation_euler", 0, wave(.42, shift)),
                 (leg.format("lower"), "rotation_euler", 0, lambda t, s=shift: .55 * max(0, -math.cos(t + s)))]
    idle = [("chest", "rotation_euler", 0, wave(.025)), ("neck_1", "rotation_euler", 0, wave(.04, 1)), ("head", "rotation_euler", 0, wave(.05, 2))]
    for i in (1, 2, 3):
        walk.append((f"tail_{i}", "rotation_euler", 2, wave(.18, -i * .7)))
        idle.append((f"tail_{i}", "rotation_euler", 2, wave(.12, -i * .7)))
    return key("walk-loop", 24, walk), key("idle-loop", 48, idle)


# ------------------------------------------------------------------ export
def export(name, folder=EXPORT_DIR):
    """Write <folder>/<name>/<name>.glb at game size, standing at the origin."""
    rig = add_skeleton(name)
    if folder.startswith("//") and not bpy.data.filepath:
        raise ValueError("Save this .blend first, or pick a full folder path")
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "character"
    out = os.path.join(os.path.abspath(bpy.path.abspath(folder)), slug)
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, slug + ".glb")
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    mesh = next(o for o in rig.children if o.type == "MESH")
    selected, active = list(bpy.context.selected_objects), bpy.context.view_layer.objects.active
    place, playing, frame = rig.matrix_basis.copy(), rig.animation_data and rig.animation_data.action, bpy.context.scene.frame_current
    pose = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = None
    muted = [(t, t.mute) for t in ad.nla_tracks]
    tracks = []
    try:
        for t, _ in muted:
            t.mute = True
        for b in rig.pose.bones:
            b.matrix_basis = Matrix()
        for a in animations():
            t = ad.nla_tracks.new()
            tracks.append(t)
            t.name = a.name
            t.strips.new(a.name, round(a.frame_range[0]), a).action_slot = a.slots[0]
        rig.matrix_basis = Matrix.Scale(GAME_SCALE, 4)
        for o in selected:
            o.select_set(False)
        for o in (rig, mesh):
            o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animation_mode="NLA_TRACKS",
                                  export_anim_slide_to_zero=True, export_yup=True)
    finally:
        for t in tracks:
            ad.nla_tracks.remove(t)
        for t, m in muted:
            t.mute = m
        for o in (rig, mesh):
            o.select_set(False)
        for o in selected:
            o.select_set(True)
        bpy.context.view_layer.objects.active = active
        rig.matrix_basis = place
        for b in rig.pose.bones:
            b.matrix_basis = pose[b.name]
        if playing:
            play(rig, playing)
        bpy.context.scene.frame_set(frame)
    return path


# ------------------------------------------------------------------ sidebar
_keep = {}


def _items(slot):
    def get(self, context):
        none = [] if slot == "body" else [("none", "None", "")]
        _keep[slot] = [(o, o.replace("_", " ").title(), "") for o in options(slot)] + none
        return _keep[slot]
    return get


class AnimalKitSettings(bpy.types.PropertyGroup):
    __annotations__ = {"character": bpy.props.StringProperty(name="Name", default="Mashup"),
                       "folder": bpy.props.StringProperty(name="Export to", default=EXPORT_DIR, subtype="DIR_PATH"),
                       **{s: bpy.props.EnumProperty(name=s.replace("_", " ").title(), items=_items(s)) for s in SLOTS}}


class ANIMALKIT_OT_build(bpy.types.Operator):
    """Build (or rebuild) this character at the 3D cursor"""
    bl_idname, bl_label, bl_options = "animalkit.build", "Build", {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.animal_kit
        try:
            build(s.character, context.scene.cursor.location, **{k: (None if getattr(s, k) == "none" else getattr(s, k)) for k in SLOTS})
        except ValueError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


class ANIMALKIT_OT_random(bpy.types.Operator):
    """Pick a random part for every slot, then build"""
    bl_idname, bl_label, bl_options = "animalkit.random", "Random", {"REGISTER", "UNDO"}

    def execute(self, context):
        import random
        for k in SLOTS:
            setattr(context.scene.animal_kit, k, random.choice(options(k)))
        return bpy.ops.animalkit.build()


def chosen(context):
    """The character that is selected, or else the one named in the panel."""
    o = context.active_object
    if o and o.select_get():
        for col in o.users_collection:
            if any("recipe" in x for x in col.objects):
                return col.name
    return context.scene.animal_kit.character


class ANIMALKIT_OT_skeleton(bpy.types.Operator):
    """Give this character a skeleton, ready to animate"""
    bl_idname, bl_label, bl_options = "animalkit.skeleton", "Add Skeleton", {"REGISTER", "UNDO"}

    def execute(self, context):
        try:
            add_skeleton(chosen(context))
        except ValueError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


class ANIMALKIT_OT_export(bpy.types.Operator):
    """Save this character and all animations as a .glb for the game, replacing its last export"""
    bl_idname, bl_label = "animalkit.export", "Export to Game"

    def execute(self, context):
        try:
            path = export(chosen(context), context.scene.animal_kit.folder)
        except (ValueError, OSError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Exported {path}")
        return {"FINISHED"}


class ANIMALKIT_PT_panel(bpy.types.Panel):
    bl_label, bl_space_type, bl_region_type, bl_category = "Animal Kit", "VIEW_3D", "UI", "Animal Kit"

    def draw(self, context):
        for k in ["character"] + SLOTS:
            self.layout.prop(context.scene.animal_kit, k)
        row = self.layout.row()
        row.operator("animalkit.build")
        row.operator("animalkit.random")
        box = self.layout.box()
        box.label(text=f"Finish: {chosen(context)}")
        box.operator("animalkit.skeleton")
        box.prop(context.scene.animal_kit, "folder")
        box.operator("animalkit.export")


def register():
    for c in (AnimalKitSettings, ANIMALKIT_OT_build, ANIMALKIT_OT_random, ANIMALKIT_OT_skeleton, ANIMALKIT_OT_export, ANIMALKIT_PT_panel):
        old = getattr(bpy.types, c.__name__, None)
        if old:
            bpy.utils.unregister_class(old)
        bpy.utils.register_class(c)
    bpy.types.Scene.animal_kit = bpy.props.PointerProperty(type=AnimalKitSettings)


if __name__ == "__main__":
    register()
