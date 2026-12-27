"""Sends the hoodie to Godot. Run after changing a mask, the fit or the shell shape:

    blender -b --factory-startup --python export_hoodie.py

Writes one .glb per wear style (the shell version of every part and pose) and clothes.json (how the painted
version fits each animal) to entities/animals/parts. New paint on hoodie_fabric.png needs no export.
"""
import bpy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import hoodie_test as H

mix = H.mix
OUT = os.path.normpath(os.path.join(H.HERE, "..", "..", "entities", "animals", "parts"))


def main():
    H.setup()
    plain = [bpy.data.materials.new(n) for n in ("skin", "cloth")]  # only the names matter: Godot puts the paint on
    for style in H.STYLES:
        H.wear("shell", style)
        shapes = {}
        for animal in H.FIT:
            for slot in ("head", "neck", "body", "front_legs"):
                o = bpy.data.objects[f"{slot}.{animal}"]
                shapes[f"{animal}__{slot}"] = o.data
                if o.name in mix.LEG:
                    for pose in mix.POSES:
                        shapes[f"{animal}__{slot}_{pose}"] = mix.leg_pose(o, pose)
                if slot == "neck":
                    for shape in mix.neck_shapes():
                        shapes[f"{animal}__neck_{shape}"] = mix.neck_pose(o, animal, shape)
        bpy.ops.object.select_all(action="DESELECT")
        made = []
        for name, mesh in shapes.items():
            for i in range(2):
                mesh.materials[i] = plain[i]
            c = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(c)
            c.select_set(True)
            made.append(c)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f"hoodie_{style}.glb"), export_format="GLB", use_selection=True,
                                  export_materials="EXPORT", export_animations=False, export_yup=True)
        for c in made:
            bpy.data.objects.remove(c)
    data = {"hoodie": {"styles": H.STYLES, "areas": {a: H.SHEET[a] for a in H.AREAS}, "hem": H.HEM,
                       "fit": {a: {"waist": f["waist"], "skip": f["skip"]} for a, f in H.FIT.items()}}}
    with open(os.path.join(OUT, "clothes.json"), "w") as f:
        json.dump(data, f, indent="\t")


if __name__ == "__main__":
    main()
