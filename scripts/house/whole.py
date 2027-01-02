"""
All of it in one picture: whatever lies in build/, put together as the browser
puts it together, seen from where the browser's camera stands, in the evening
light. This is how you see your room or your corner of the garden with the
others round it, before anything is baked. (A room that has more sun than the
garden, a lamp of its own in the group `key`, is seen without that here.)

    python scripts/house/modules/<room>.py --keep          # your latest, into build/
    python scripts/house/whole.py /tmp/look.png            # the front page, wide window
    python scripts/house/whole.py /tmp/look.png --stop surf --tall
    python scripts/house/whole.py /tmp/look.png --view 7,2,9:7,1,0:20 --only land,yard,meadow

    --stop name     a stop of lib/house/places.ts (house, surf, workshop, ...)
    --tall          a phone's window instead of a wide one
    --view x,y,z:x,y,z:fov   from where, at what, how wide: instead of a stop
    --only a,b      only these modules;  --skip a,b  all but these
    --shut          with the front walls closed
    --size WxH      (1080x600, tall 420x910)   --spp n (24)   --f n  sharper (0.045)
    --light lamp,sky,sun     the balance (0.42,0.62,7.6)      --exp n (1.0)
HOUSE_THREADS=2 leaves the machine some room for other work.
"""

import json
import math
import os
import re
import sys
import time

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import BUILD, ROOT, SUN, WINDOW, swing_open, to_blender  # noqa: E402

# (who flies and crawls is not in the picture: critters.py makes them all in one spot)
ALL = ("shell", "leaves", "land", "yard", "meadow", "letters", "workshop", "surf", "attic", "cellar")
A = sys.argv[1:]
opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
nums = lambda s: [float(c) for c in s.split(",")]


def stops():
    """STOPS, read out of lib/house/places.ts."""
    src = open(os.path.join(ROOT, "lib", "house", "places.ts")).read()
    src = src[src.index("export const STOPS") :]
    src = src[src.index("= {") + 2 : src.index("\n};") + 2]
    src = re.sub(r"/\*.*?\*/|//[^\n]*", "", src, flags=re.S)
    src = re.sub(r"(\w+):", r'"\1":', src)
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", src))


def frame(stop, aspect, pads):
    """lib/house/engine/camera.ts: what it looks at, how far away, and the lens."""
    s = {**stop, **(stop.get("tall", {}) if aspect < 1 else {})}
    x0, x1, y0, y1 = s["box"]
    tan = math.tan(math.radians(s["fov"]) / 2)
    free = lambda a, b: min(1, max(0.2, 1 - a - b))
    far = max((y1 - y0) / (2 * tan * free(pads["t"], pads["b"])), (x1 - x0) / (2 * tan * aspect * free(pads["l"], pads["r"])))
    return dict(at=((x0 + x1) / 2, (y0 + y1) / 2, s["z"]), far=far, az=math.radians(s["az"]), el=math.radians(s["el"]), fov=s["fov"], sx=pads["l"] - pads["r"], sy=pads["b"] - pads["t"], sharp=s["sharp"])


def name_at(p, aspect, high, size, block):
    """findSpot() in lib/house/engine/house.ts: where the name hangs, and how large."""
    w, h = size[:2]
    tall = aspect < 1
    z = 1.2 if tall else 2.7
    H = 2 * (p["far"] - (z - p["at"][2])) * math.tan(math.radians(p["fov"]) / 2)
    W = H * aspect
    left = p["at"][0] - p["sx"] * W / 2 - W / 2
    top = p["at"][1] + math.tan(p["el"]) * (z - p["at"][2]) - p["sy"] * H / 2 + H / 2
    head = top - H * (max(0.075, 62 / high) if tall else 0.08)
    s = min(W * 0.8 / w, max(head - 11.45, 2) / h) if tall else min(W * 0.322 / w, H * 0.335 / h)
    x = left + W / 2 if tall else left + W * 0.06 + w * s / 2
    return s, (x - block[0] * s, head - h * s / 2 - block[1] * s, z)


t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
names = opt("--only").split(",") if "--only" in A else [n for n in ALL if n not in (opt("--skip") or "").split(",")]
lamp, sky, sun = nums(opt("--light", "0.42,0.62,7.6"))
tall = "--tall" in A
W, H = (int(c) for c in opt("--size", "420x910" if tall else "1080x600").split("x"))

kept, anchors = [], {}
for n in names:
    f = os.path.join(BUILD, f"{n}.blend")
    if not os.path.exists(f):
        print(f"(no {n} in build/: modules/{n}.py --keep)")
        continue
    with bpy.data.libraries.load(f) as (src, dst):
        dst.objects = list(src.objects)
        dst.scenes = list(src.scenes)[:1]
    anchors[n] = json.loads(dst.scenes[0].get("anchors", "{}"))
    for o in dst.objects:
        if o is None or o.type not in ("MESH", "LIGHT") or o.get("group") == "key":
            continue
        if o.name.split(".")[0] == "porch" and "--shut" not in A:  # the front steps fold away
            continue
        sc.collection.objects.link(o)
        o["module"] = n
        kept.append(o)
        if o.type == "LIGHT":
            o.hide_render = False
            o.data.energy *= lamp * (1 if o.get("group") == "lamp" else 0.6) * (5 if n == "letters" else 1)
        elif n == "leaves" and "--shut" not in A:
            swing_open(o)

# the camera
c = bpy.data.cameras.new("cam")
c.sensor_fit, c.clip_end = "VERTICAL", 400
cam = bpy.data.objects.new("cam", c)
sc.collection.objects.link(cam)
sc.camera = cam
still = json.load(open(os.path.join(ROOT, "lib", "house", "stills.json")))
stop = opt("--stop", "house")
pads = (still.get(f"{stop}-{'tall' if tall else 'wider'}") or still["house-tall" if tall else "house-wider"])["pads"]
S = stops()
home = frame(S["house"], W / H, still["house-tall" if tall else "house-wider"]["pads"])
if "--view" in A:
    p, l, f = opt("--view").split(":")
    p, l = Vector(nums(p)), Vector(nums(l))
    far, c.angle = (p - l).length, math.radians(float(f))
else:
    v = frame(S[stop], W / H, pads)
    far, c.angle = v["far"], math.radians(v["fov"])
    l = Vector(v["at"])
    p = l + Vector((math.sin(v["az"]) * math.cos(v["el"]), math.sin(v["el"]), math.cos(v["az"]) * math.cos(v["el"]))) * far
    c.shift_x, c.shift_y = -v["sx"] * (W / H) / 2, -v["sy"] / 2
cam.location = to_blender(p)
cam.rotation_euler = (to_blender(l) - to_blender(p)).to_track_quat("-Z", "Y").to_euler()
c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, far, float(opt("--f", "0.045"))

# the name, hung where the browser hangs it
if "letters" in anchors and "block" in anchors["letters"]:
    a = anchors["letters"]["block"]
    s, at = name_at(home, W / H, 745 if tall else 840, a["size"], a["at"])
    for o in kept:
        if o["module"] == "letters":
            o.location = to_blender(at) + Vector(o.location) * s
            o.scale = [k * s for k in o.scale]

# the evening: the same sun and the same sky as in the bake, in their colours
d = bpy.data.lights.new("sun", "SUN")
d.energy, d.angle, d.color = 3.1416 * sun, math.radians(2.6), (1.0, 0.62, 0.28)
o = bpy.data.objects.new("sun", d)
o.rotation_euler = to_blender(SUN).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(o)
w = bpy.data.worlds.new("evening")
sc.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
N, L = nt.nodes.new, nt.links.new
geo, dot, ramp, tone, light = N("ShaderNodeNewGeometry"), N("ShaderNodeVectorMath"), N("ShaderNodeMapRange"), N("ShaderNodeValToRGB"), N("ShaderNodeBackground")
dot.operation = "DOT_PRODUCT"
dot.inputs[1].default_value = -to_blender(WINDOW).normalized()
ramp.inputs[1].default_value, ramp.inputs[2].default_value = -0.55, 0.85
tone.color_ramp.elements[0].color, tone.color_ramp.elements[1].color = (0.07, 0.11, 0.05, 1), (0.62, 0.74, 0.95, 1)
light.inputs[1].default_value = sky
L(geo.outputs["Incoming"], dot.inputs[0])
L(dot.outputs["Value"], ramp.inputs[0])
L(ramp.outputs[0], tone.inputs[0])
L(tone.outputs[0], light.inputs[0])
# what is seen behind: the garden's own picture, or until there is one a green dusk, brighter to the right
seen, coord = N("ShaderNodeBackground"), N("ShaderNodeTexCoord")
view = os.path.join(BUILD, "garden.exr")
if os.path.exists(view):
    im = N("ShaderNodeTexEnvironment")
    im.image = bpy.data.images.load(view)
    L(coord.outputs["Generated"], im.inputs[0])
    L(im.outputs[0], seen.inputs[0])
else:
    blot, dusk, split, side, glow, mul = N("ShaderNodeTexNoise"), N("ShaderNodeValToRGB"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeMapRange"), N("ShaderNodeValToRGB"), N("ShaderNodeVectorMath")
    blot.inputs["Scale"].default_value = 5
    dusk.color_ramp.elements[0].position, dusk.color_ramp.elements[0].color = 0.36, (0.004, 0.016, 0.012, 1)
    dusk.color_ramp.elements[1].position, dusk.color_ramp.elements[1].color = 0.72, (0.06, 0.13, 0.035, 1)
    side.inputs[1].default_value, side.inputs[2].default_value = -0.30, 0.34
    glow.color_ramp.elements[0].color, glow.color_ramp.elements[1].color = (0.55, 0.80, 0.85, 1), (4.2, 2.9, 1.1, 1)
    mul.operation = "MULTIPLY"
    L(coord.outputs["Generated"], blot.inputs["Vector"])
    L(blot.outputs[0], dusk.inputs[0])
    L(coord.outputs["Generated"], split.inputs[0])
    L(split.outputs[0], side.inputs[0])
    L(side.outputs[0], glow.inputs[0])
    L(dusk.outputs[0], mul.inputs[0])
    L(glow.outputs[0], mul.inputs[1])
    L(mul.outputs[0], seen.inputs[0])
seen.inputs[1].default_value = 0.8
path, mix, out = N("ShaderNodeLightPath"), N("ShaderNodeMixShader"), N("ShaderNodeOutputWorld")
L(path.outputs["Is Camera Ray"], mix.inputs[0])
L(light.outputs[0], mix.inputs[1])
L(seen.outputs[0], mix.inputs[2])
L(mix.outputs[0], out.inputs[0])

r = sc.render
r.engine = "CYCLES"
y = sc.cycles
y.device, y.samples, y.use_adaptive_sampling, y.adaptive_threshold, y.use_denoising = "CPU", int(opt("--spp", "24")), True, 0.05, True
y.max_bounces, y.diffuse_bounces, y.glossy_bounces, y.transmission_bounces, y.transparent_max_bounces = 5, 3, 2, 4, 8
y.sample_clamp_indirect = 5
y.caustics_reflective = y.caustics_refractive = False
r.threads_mode, r.threads = "FIXED", int(os.environ.get("HOUSE_THREADS", os.cpu_count() or 4))
r.resolution_x, r.resolution_y = W, H
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "AgX - Punchy", float(opt("--exp", "1.0"))
r.filepath, r.image_settings.file_format = os.path.abspath(A[0]), "PNG"
t1 = time.time()
bpy.ops.render.render(write_still=True)
print(f"{A[0]}: put together in {t1 - t0:.0f}s, taken in {time.time() - t1:.0f}s, {len(kept)} pieces")
