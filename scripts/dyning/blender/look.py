"""
A quick honest picture of a district while it is being built: Blender's path
tracer, the surfaces laid on as the game lays them, the ground under it.
kit.District.look calls this; it is no part of what the game is made of.
"""
import math
import os

import bpy
import numpy as np


def _material(name, kit, folder, both=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tint = nt.nodes.new("ShaderNodeVertexColor"); tint.layer_name = "tint"
    f = folder and os.path.join(folder, f"{name}.jpg")
    if f and os.path.exists(f):
        uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "metres"; mp = nt.nodes.new("ShaderNodeMapping"); s = 1 / kit.LAYERS[name][0]; mp.inputs["Scale"].default_value = (s, s, 1)
        im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(f, check_existing=True)
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
        nt.links.new(uv.outputs[0], mp.inputs[0]); nt.links.new(mp.outputs[0], im.inputs[0])
        nt.links.new(im.outputs[0], mul.inputs["A"]); nt.links.new(tint.outputs[0], mul.inputs["B"]); nt.links.new(mul.outputs["Result"], b.inputs["Base Color"])
        g = os.path.join(folder, f"{name}_n.png")
        if os.path.exists(g):
            ni = nt.nodes.new("ShaderNodeTexImage"); ni.image = bpy.data.images.load(g, check_existing=True); ni.image.colorspace_settings.name = "Non-Color"; nm = nt.nodes.new("ShaderNodeNormalMap"); nm.uv_map = "metres"
            nt.links.new(mp.outputs[0], ni.inputs[0]); nt.links.new(ni.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    else:
        nt.links.new(tint.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = {"azulejo": 0.25, "metal": 0.45, "tin": 0.5, "floor": 0.35}.get(name, 0.85)
    if both:
        b.inputs["Transmission Weight"].default_value = 0.0
    return m


def look(d, eye, at, path, size, samples, fov, sun, night, land, folder):
    import kit
    from mathutils import Matrix, Vector
    for o in list(bpy.data.objects):
        if o.name.startswith("look"):
            bpy.data.objects.remove(o)
    sc = bpy.context.scene; g = d.gather()
    me = bpy.data.meshes.new("look"); me.from_pydata(g["p"].tolist(), [], g["t"].tolist())
    uv = me.uv_layers.new(name="metres"); corners = g["t"].ravel(); uv.data.foreach_set("uv", g["uv"][corners].ravel())
    ca = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT"); light = np.array([next((by for k, (_, by) in kit.LIGHTER.items() if kit.LAYER[k] == q["layer"]), 1.0) for q in d.parts])[g["of"]][:, None]; ca.data.foreach_set("color", np.concatenate([g["c"] * light, np.ones((len(g["c"]), 1))], 1).ravel())
    names = list(kit.LAYERS); used = sorted({(q["layer"], q["mat"], q["glow"] > 0) for q in d.parts}); slot = {}
    for u in used:
        m = _material(names[u[0] % 128], kit, folder)
        if u[1] == 1 and folder and os.path.exists(os.path.join(folder, "cut.png")):   # out of the cut-out picture: its uv is a place in it
            nt = m.node_tree; b = nt.nodes["Principled BSDF"]; nt.nodes.clear(); b = nt.nodes.new("ShaderNodeBsdfPrincipled"); o = nt.nodes.new("ShaderNodeOutputMaterial"); im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(os.path.join(folder, "cut.png"), check_existing=True); uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "metres"; tall = im.image.size[1] / max(1, im.image.size[0]); put = nt.nodes.new("ShaderNodeMapping"); put.inputs["Location"].default_value[1] = (tall - 1) / tall; put.inputs["Scale"].default_value[1] = 1 / tall; nt.links.new(uv.outputs[0], put.inputs[0])
            t = nt.nodes.new("ShaderNodeVertexColor"); t.layer_name = "tint"; mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1; hard = nt.nodes.new("ShaderNodeMath"); hard.operation = "GREATER_THAN"; hard.inputs[1].default_value = 0.5
            for x, y in ((put.outputs[0], im.inputs[0]), (im.outputs[0], mul.inputs["A"]), (t.outputs[0], mul.inputs["B"]), (mul.outputs["Result"], b.inputs["Base Color"]), (im.outputs[1], hard.inputs[0]), (hard.outputs[0], b.inputs["Alpha"]), (b.outputs[0], o.inputs[0])):
                nt.links.new(x, y)
            b.inputs["Roughness"].default_value = 0.8
        elif u[1] == 2:
            b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.05; b.inputs["Alpha"].default_value = 0.45
        if u[2] and night:
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, 0.62, 0.28, 1); m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3
        slot[u] = len(me.materials); me.materials.append(m)
    me.polygons.foreach_set("material_index", np.array([slot[(q["layer"], q["mat"], q["glow"] > 0)] for q in d.parts])[g["tof"]])
    me.polygons.foreach_set("use_smooth", np.ones(len(g["t"]), bool)); me.normals_split_custom_set_from_vertices(g["n"].tolist())
    ob = bpy.data.objects.new("look", me); sc.collection.objects.link(ob)
    if land:
        lo, hi = np.minimum(g["p"].min(0), eye), np.maximum(g["p"].max(0), eye); P, T, _ = d.around(lo, hi, 60.0, 3.0); lm = bpy.data.meshes.new("look_land"); lm.from_pydata(P.tolist(), [], T.tolist()); y = P[:, 1]
        steep = np.hypot(*kit.slope(P[:, 0], P[:, 2])); sand, green, rock = kit.lin("#e3cfa4"), kit.lin("#6d8a3f"), kit.lin("#6b6258"); k = kit.smooth(3.0, 4.6, y)[:, None]; r = kit.smooth(0.8, 1.2, steep)[:, None]; c = sand * (1 - k) + green * k; c = c * (1 - r) + rock * r; c = np.where(y[:, None] < 0, kit.lin("#2f8f8c"), c)
        la = lm.color_attributes.new("tint", "FLOAT_COLOR", "POINT"); la.data.foreach_set("color", np.concatenate([c, np.ones((len(c), 1))], 1).ravel()); m = bpy.data.materials.new("look_land"); m.use_nodes = True; vc = m.node_tree.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "tint"
        m.node_tree.links.new(vc.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95; lm.materials.append(m); lm.polygons.foreach_set("use_smooth", np.ones(len(T), bool)); lo_ = bpy.data.objects.new("look_land", lm); sc.collection.objects.link(lo_)
        sea = bpy.data.meshes.new("look_sea"); s = 3000.0; sea.from_pydata([(-s, 0, -s), (-s, 0, s), (s, 0, s), (s, 0, -s)], [], [(0, 1, 2, 3)]); w = bpy.data.materials.new("look_sea"); w.use_nodes = True; wb = w.node_tree.nodes["Principled BSDF"]; wb.inputs["Base Color"].default_value = (0.01, 0.12, 0.15, 1); wb.inputs["Roughness"].default_value = 0.12; sea.materials.append(w); so = bpy.data.objects.new("look_sea", sea); sc.collection.objects.link(so)
    if night:
        for L, p in zip(d.lamps, d.power):
            q = bpy.data.lights.new("look_lamp", "POINT"); q.energy = 90 * p; q.color = [v ** 0.8 for v in L["colour"]]; q.shadow_soft_size = 0.12; o = bpy.data.objects.new("look_lamp", q); o.location = L["p"]; sc.collection.objects.link(o)
    world = bpy.data.worlds.get("look") or bpy.data.worlds.new("look"); sc.world = world; world.use_nodes = True; bg = world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.012, 0.02, 0.05, 1) if night else (0.42, 0.62, 0.95, 1); bg.inputs[1].default_value = 1.0
    v = Vector(sun).normalized(); s = bpy.data.lights.new("look_sun", "SUN"); s.energy = 0.05 if night else 4.2; s.color = (1.0, 0.86, 0.66); s.angle = 0.01; so = bpy.data.objects.new("look_sun", s); so.rotation_euler = v.to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(so)
    cam = bpy.data.cameras.new("look_cam"); cam.angle = math.radians(fov); cam.clip_end = 4000; cam.clip_start = 0.05; co = bpy.data.objects.new("look_cam", cam); sc.collection.objects.link(co); e, a = Vector(eye), Vector(at); z = (e - a).normalized(); x = Vector((0, 1, 0)).cross(z).normalized(); y = z.cross(x); M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = e; co.matrix_world = M; sc.camera = co
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4; sc.cycles.device = "CPU"; sc.render.threads_mode = "FIXED"; sc.render.threads = 3
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100; sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = 1.2 if night else 0.0; sc.render.image_settings.file_format = "PNG" if path.endswith("png") else "JPEG"; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    return path
