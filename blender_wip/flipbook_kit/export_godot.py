"""Sends the parts to Godot. Run after changing any shape or pose:

    blender -b --factory-startup --python export_godot.py

Writes one .glb per animal (every part and pose as a plain mesh) and animals.json (where parts attach
and how they move) to entities/animals/parts. Paint needs no export: the game reads the _sheet.png files here.
"""
import bpy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import mix

OUT = os.path.normpath(os.path.join(mix.HERE, "..", "..", "entities", "animals", "parts"))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mix.load_parts()
    os.makedirs(OUT, exist_ok=True)
    for animal in mix.ANIMALS:
        shapes = {}
        for slot in mix.SLOTS:
            o = bpy.data.objects[f"{slot}.{animal}"]
            shapes[slot] = o.data
            if o.name in mix.LEG:
                for pose in mix.POSES:
                    shapes[f"{slot}_{pose}"] = mix.leg_pose(o, pose)
            if slot == "neck":
                for shape in mix.neck_shapes():
                    shapes[f"neck_{shape}"] = mix.neck_pose(o, animal, shape)
        made = []
        for name, mesh in shapes.items():
            c = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(c)
            c.select_set(True)
            made.append(c)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, animal + ".glb"), export_format="GLB", use_selection=True,
                                  export_materials="NONE", export_animations=False, export_yup=True)
        for c in made:
            bpy.data.objects.remove(c)
    data = {"animals": mix.ANIMALS, "body": mix.BODY, "origin": mix.ORIGIN, "head": mix.HEAD, "leg": mix.LEG, "head_style": mix.HEAD_STYLE,
            "step_a": [p or "" for p in mix.STEP_A], "step_b": [p or "" for p in mix.STEP_B],
            "nod": mix.NOD, "sway": mix.SWAY, "flap": mix.FLAP, "crouch": mix.CROUCH, "tail_clearance": mix.TAIL_CLEARANCE, "roll": mix.ROLL, "side": mix.SIDE}
    with open(os.path.join(OUT, "animals.json"), "w") as f:
        json.dump(data, f, indent="\t")


if __name__ == "__main__":
    main()
