"""Snaps parts from different animals together.

    blender -b --factory-startup --python mix.py     rebuilds mixes.blend (standing)
                                                     and walks.blend (4-frame flipbook, press play)

    build("Snack", (0, 0, 0), head="chicken", neck="corgi", body="corgi", front_legs="corgi", back_legs="corgi", tail="chicken")

front_legs="chicken" is a wing. Use "chicken:back_legs" to put chicken legs at the front.
"""
import bpy, math, os, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ANIMALS = ["chicken", "corgi", "german_shepherd", "eagle"]  # the first generic "dog" still works if you add it back here
SLOTS = ["head", "neck", "body", "front_legs", "back_legs", "tail"]
MAX_TILT = math.radians(25)
# Where things plug into each body, and how big the plug is. "only" is for standing on two legs.
BODY = {"chicken": {"neck": (0, -.35, 1.50, .46), "front": (.25, -.14, 1.14, .25), "back": (.27, .46, 1.32, .25),
                    "only": (.27, .04, 1.12, .25), "wing": (.48, -.20, 1.44, .46), "tail": (0, .78, 1.52, .20)},
        "eagle": {"neck": (0, -.44, 1.82, .47), "front": (.26, -.26, 1.46, .25), "back": (.26, .40, 1.32, .25),
                  "only": (.27, .10, 1.32, .25), "wing": (.46, -.34, 1.66, .46), "tail": (0, .76, 1.14, .20)},
        "corgi": {"neck": (0, -.84, 1.12, .55), "front": (.34, -.76, .86, .30), "back": (.34, .92, .86, .30),
                  "only": (.32, .10, .86, .30), "wing": (.50, -.60, 1.02, .50), "tail": (0, 1.20, 1.18, .20)},
        "german_shepherd": {"neck": (0, -.74, 1.76, .51), "front": (.30, -.64, 1.42, .28), "back": (.28, .90, 1.32, .28),
                            "only": (.28, .10, 1.36, .28), "wing": (.47, -.54, 1.62, .52), "tail": (0, 1.26, 1.34, .20)},
        "dog": {"neck": (0, -.62, 1.68, .54), "front": (.34, -.60, 1.45, .30), "back": (.32, .84, 1.42, .30),
                "only": (.30, .10, 1.36, .30), "wing": (.52, -.52, 1.62, .54), "tail": (0, 1.12, 1.62, .20)}}
HEAD = {"chicken": (0, -.56, 2.18, .28), "eagle": (0, -.64, 2.40, .28), "corgi": (0, -1.10, 1.62, .38), "german_shepherd": (0, -1.20, 2.30, .35), "dog": (0, -1.0, 2.20, .37)}  # where the head sits on each neck
ORIGIN = {"chicken": (0, 0, 1.2), "eagle": (0, 0, 1.4), "corgi": (0, 0, .88), "german_shepherd": (0, 0, 1.45), "dog": (0, 0, 1.45)}
# size each leg was made for, and how far below the usual hip point it hangs
LEG = {"back_legs.chicken": (.25, .18), "back_legs.eagle": (.25, .10), "front_legs.corgi": (.30, 0), "back_legs.corgi": (.30, 0),
       "front_legs.german_shepherd": (.28, 0), "back_legs.german_shepherd": (.28, 0), "front_legs.dog": (.30, 0), "back_legs.dog": (.30, 0)}


def load_parts():
    for a in ANIMALS:
        with bpy.data.libraries.load(os.path.join(HERE, a + ".blend")) as (src, dst):
            dst.objects = [f"{s}.{a}" for s in SLOTS]


def fit(size, made_for):
    return max(.75, min(1.35, (size / made_for) ** .8))


# ------------------------------------------------------------------ walk poses
# (hip swing, knee bend, foot tip) in degrees. Plus swings backwards.
POSES = {"forward": (-24, 6, 0), "back": (22, 8, 18), "lift": (-16, 62, -4)}
# where each leg bends, as (y, z) from its hip: knee, ankle
BENDS = {"back_legs.chicken": ((.08, -.47), (.01, -.86)), "back_legs.eagle": ((.07, -.68), (.02, -1.12)),
         "front_legs.corgi": ((.02, -.38), (.01, -.75)), "back_legs.corgi": ((.04, -.38), (.14, -.75)),
         "front_legs.german_shepherd": ((.08, -.66), (.05, -1.30)), "back_legs.german_shepherd": ((.02, -.50), (.33, -1.12)),
         "front_legs.dog": ((.06, -.67), (.06, -1.33)), "back_legs.dog": ((.08, -.66), (.19, -1.30))}
# one full cycle: stride, pass, opposite stride, opposite pass. Diagonal legs move together, like a trot
STEP_A, STEP_B = ("forward", None, "back", "lift"), ("back", "lift", "forward", None)
NOD, SWAY, FLAP = (5, -3, 5, -3), (14, 0, -14, 0), (4, 16, 4, 16)
# How each animal carries its head while walking, on whatever neck and body it ends up on.
# A chicken shoots its head forward on each step, then holds it still while the body catches up.
# "thrust" is (forward, back) distance, and its head stays at one height. Without it, the neck just nods.
# An eagle's head swings like a pendulum: highest over whichever foot is planted, dipping as it crosses the middle.
# "sway" is how far to each side, "dip" how far down, "tilt" how much the head leans (degrees).
HEAD_STYLE = {"chicken": {"thrust": (.24, .15)}, "eagle": {"sway": .08, "dip": .015, "tilt": 4}, "corgi": {}, "german_shepherd": {}, "dog": {}}
TAIL_CLEARANCE = .12  # long tails lift until they hang at least this far off the ground
ROLL = {"eagle": 2.5}  # bodies that rock from side to side as they walk, in degrees
SIDE = (0, 1, 0, -1)  # which foot is planted in each frame: both, left, both, right
CROUCH = .95  # how tall a leg stands when it is stretched out in a stride


def leg_pose(o, pose):
    """A still copy of a leg mesh, bent into one pose. Made once and shared by every character."""
    if not pose:
        return o.data
    name = f"{o.name} {pose}"
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    from make_chicken import SHEET, SIZE
    x, y, w, h = SHEET["foot"]
    me = o.data.copy()
    me.name = name
    foot = set()
    for f in me.polygons:
        u, v = (sum(me.uv_layers[0].data[i].uv[k] for i in f.loop_indices) / f.loop_total for k in (0, 1))
        if x < u * SIZE < x + w and y < (1 - v) * SIZE < y + h:
            foot |= set(f.vertices)
    swing, bend, tip = (math.radians(a) for a in POSES[pose])
    knee, ankle = BENDS[o.name]
    ease = lambda t: max(0, min(1, t)) ** 2 * (3 - 2 * max(0, min(1, t)))

    def turn(c, pivot, a):
        y, z = c.y - pivot[0], c.z - pivot[1]
        c.y, c.z = pivot[0] + y * math.cos(a) - z * math.sin(a), pivot[1] + y * math.sin(a) + z * math.cos(a)

    rest = -min(v.co.z for v in me.vertices)
    for v in me.vertices:
        below_knee, below_hip = ease((knee[1] + .08 - v.co.z) / .16), ease((.12 - v.co.z) / .40)
        if v.index in foot:
            turn(v.co, ankle, tip - swing - bend)  # keeps the foot level while the leg swings
        turn(v.co, knee, bend * below_knee)
        turn(v.co, (0, 0), swing * below_hip)
    if pose != "lift":  # both striding feet land at exactly the same height
        k = rest * CROUCH / -min(v.co.z for v in me.vertices)
        for v in me.vertices:
            if v.co.z < 0:
                v.co.z *= k
    return me


def neck_shapes():
    """How far the top of a neck slides (left, forward) in each still shape."""
    forward, back = next(s["thrust"] for s in HEAD_STYLE.values() if "thrust" in s)
    sway = next(s["sway"] for s in HEAD_STYLE.values() if "sway" in s)
    return {"thrust": (0, forward), "tuck": (0, -back), "left": (sway, 0), "right": (-sway, 0)}


def neck_pose(o, animal, shape):
    """A still copy of a neck with its top slid over. The base stays put."""
    left, forward = neck_shapes()[shape]
    name = f"{o.name} {shape}"
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    me = o.data.copy()
    me.name = name
    top = HEAD[animal][2] - BODY[animal]["neck"][2]
    for v in me.vertices:
        t = max(0, min(1, v.co.z / top))
        v.co.x += left * t * t * (3 - 2 * t)
        v.co.y -= forward * t * t * (3 - 2 * t)
    return me


def tail_lift(mesh, root, tilt):
    """How far to raise a tail whose root is this high, so its tip clears the ground."""
    low, high = 0, math.radians(120)
    lowest = lambda a: root + min(v.co.y * math.sin(a) + v.co.z * math.cos(a) for v in mesh.vertices)
    if lowest(tilt) >= TAIL_CLEARANCE:
        return 0
    for _ in range(20):
        a = (low + high) / 2
        if lowest(tilt + a) < TAIL_CLEARANCE:
            low = a
        else:
            high = a
    return high


def build(name, location=(0, 0, 0), frame=None, **pick):
    """frame: None to stand, or 0 to 3 for the walk."""
    part = {s: bpy.data.objects[a.split(":")[1] + "." + a.split(":")[0] if ":" in a else f"{s}.{a}"] for s, a in pick.items() if a}
    sockets, origin = BODY[pick["body"]], Vector(ORIGIN[pick["body"]])
    spot = lambda n: (Vector(sockets[n][:3]) - origin, sockets[n][3])
    legs = {s: o for s, o in part.items() if o.name in LEG}
    plug = {}
    for s, o in legs.items():
        pos, size = spot("only" if len(legs) == 1 else s.split("_")[0])
        made_for, drop = LEG[o.name]
        k = fit(size, made_for)
        length = -min(v.co.z for v in o.data.vertices) * k * (CROUCH if frame is not None and frame % 2 == 0 else 1)
        plug[s] = [pos - Vector((0, 0, drop * k)), k, length]
    steps = {("back_legs", 1): STEP_A, ("back_legs", -1): STEP_B, ("front_legs", 1): STEP_B, ("front_legs", -1): STEP_A}
    move = lambda table: 0 if frame is None else math.radians(table[frame])
    tilt = 0
    if len(plug) == 2:  # tip the body so all four feet reach the ground
        (f, _, fl), (b, _, bl) = plug["front_legs"], plug["back_legs"]
        lo, hi = -MAX_TILT, MAX_TILT
        for _ in range(40):
            tilt = (lo + hi) / 2
            if (b.y - f.y) * math.sin(tilt) + (b.z - f.z) * math.cos(tilt) < bl - fl:
                lo = tilt
            else:
                hi = tilt
    turn = Matrix.Rotation(tilt, 4, "X")
    height = max([l - (turn @ p).z for p, _, l in plug.values()] or [-min(v.co.z for v in part["body"].data.vertices)])
    standing = max([l / (CROUCH if frame is not None and frame % 2 == 0 else 1) - (turn @ p).z for p, _, l in plug.values()] or [height])
    base = Matrix.Translation(Vector(location) + Vector((0, 0, height))) @ turn
    planted = 0 if frame is None else SIDE[frame]
    roll = Matrix.Rotation(math.radians(ROLL.get(pick["body"], 0)) * planted, 4, "Y")
    upper = Matrix.Translation(base.translation) @ roll @ turn  # everything but the legs rocks with the body
    turn = roll @ turn
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)

    def put(o, label, m, mesh=None):
        c = bpy.data.objects.new(f"{name} {label}", mesh or o.data)
        c.matrix_world = m
        col.objects.link(c)

    at = lambda p, k, r=Matrix(), side=1, tall=1, base=upper: Matrix.Translation(base @ Vector((p.x * side, p.y, p.z))) @ r @ Matrix.Diagonal((k * side, k, k * tall, 1))
    put(part["body"], "body", upper)
    for s in ("front_legs", "back_legs"):
        if s in part:
            for side in (1, -1):
                label = f"{s} {'L' if side > 0 else 'R'}"
                if s in plug:
                    p, k, l = plug[s]
                    put(part[s], label, at(p, k, side=side, tall=((base @ p).z - location[2]) / l, base=base),
                        None if frame is None else leg_pose(part[s], steps[s, side][frame]))
                else:
                    p, size = spot("wing")
                    put(part[s], label, at(p, fit(size, .46), turn @ Matrix.Rotation(-move(FLAP) * side, 4, "Y"), side))
    if "tail" in part:
        p = spot("tail")[0]
        lift = tail_lift(part["tail"].data, standing + (Matrix.Rotation(tilt, 4, "X") @ p).z, tilt)
        put(part["tail"], "tail", at(p, 1, turn @ Matrix.Rotation(lift, 4, "X") @ Matrix.Rotation(move(SWAY), 4, "Z")))
    neck = pick["neck"]
    p, size = spot("neck")
    k = fit(size, BODY[neck]["neck"][3])
    top = Vector(HEAD[neck][:3]) - Vector(BODY[neck]["neck"][:3])
    style = HEAD_STYLE[pick["head"]] if frame is not None else {}
    thrust, lean = style.get("thrust"), Matrix()
    if thrust:
        reach = -thrust[1] if frame % 2 else thrust[0]
        m = at(p, k, Matrix.Rotation(tilt * .4, 4, "X"), tall=1 + (standing - height) / (top.z * k))  # cancels the body's bob
        put(part["neck"], "neck", m, neck_pose(part["neck"], neck, "tuck" if frame % 2 else "thrust"))
        top.y -= reach
    elif "sway" in style:
        dip = 0 if planted else style["dip"]
        m = at(p, k, Matrix.Rotation(tilt * .4, 4, "X"), tall=1 - dip / (top.z * k))
        put(part["neck"], "neck", m, neck_pose(part["neck"], neck, "left" if planted > 0 else "right") if planted else None)
        top.x += style["sway"] * planted
        lean = Matrix.Rotation(math.radians(style["tilt"]) * planted, 4, "Y")
    else:
        m = at(p, k, Matrix.Rotation(tilt * .4 + move(NOD), 4, "X"))
        put(part["neck"], "neck", m)
    q = m @ top
    k = fit(HEAD[neck][3] * k, HEAD[pick["head"]][3])
    put(part["head"], "head", Matrix.Translation(q) @ lean @ Matrix.Diagonal((k, k, k, 1)))
    return col


def flipbook(name, location=(0, 0, 0), **pick):
    """All four walk frames, shown one at a time. Press play to see it at the game's 6 frames a second."""
    hold = 4  # 24 fps / 4 = 6 a second
    for f in range(4):
        for o in build(f"{name} walk {f + 1}", location, f, **pick).objects:
            for g in range(4):
                o.hide_viewport = o.hide_render = g != f
                for path in ("hide_viewport", "hide_render"):
                    o.keyframe_insert(path, frame=1 + g * hold)


C, D, G, E = "chicken", "corgi", "german_shepherd", "eagle"
row = lambda *a: dict(zip(SLOTS, a))
EXAMPLES = {"Chicken": row(C, C, C, C, C, C), "Corgi": row(D, D, D, D, D, D),
            "Chorgi": row(C, C, D, D, D, D), "Corgen": row(D, D, C, C, C, C),
            "Drumstick Corgi": row(D, D, D, "chicken:back_legs", C, D), "Pegasus Pup": row(D, D, D, C, D, D),
            "Four Wheel Hen": row(C, C, C, D, D, C), "Tippy": row(D, C, D, "chicken:back_legs", D, C),
            "German Shepherd": row(G, G, G, G, G, G), "Low Shepherd": row(G, G, D, D, D, G),
            "Tall Corgi": row(D, D, G, G, G, D), "Guard Hen": row(C, C, G, G, G, C),
            "Eagle": row(E, E, E, E, E, E), "Griffin": row(E, E, G, "eagle:back_legs", G, G),
            "Corgle": row(E, E, D, E, D, D), "Eagle Hen": row(C, C, E, E, E, E)}

def scene(filename, make):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    load_parts()
    for i, (n, pick) in enumerate(EXAMPLES.items()):
        make(n, ((i // 4) * -5, (i % 4) * 4, 0), **pick)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.55, .65, .8, 1); bg.inputs[1].default_value = .8
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 2.2; sun.rotation_euler = (.5, .6, 0)
    sc.collection.objects.link(sun); sc.view_settings.view_transform = "Standard"
    sc.render.fps, sc.frame_start, sc.frame_end = 24, 1, 16
    sc.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, filename))


if __name__ == "__main__":
    scene("mixes.blend", build)
    scene("walks.blend", flipbook)
