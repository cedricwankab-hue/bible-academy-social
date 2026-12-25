# Bible Academy – scène 3D "iPhone hero" (Blender 5.x)
# Lancement : exec(urllib.request.urlopen(URL).read().decode()); build()
import bpy, bmesh, math, os, random, urllib.request
from mathutils import Vector, noise

ASSETS = "https://raw.githubusercontent.com/cedricwankab-hue/bible-academy-social/cc58d906444314d1ed84373151e56f45f0793b70/blender/assets/"
OUT = os.path.expanduser("~/BibleAcademy3D")
R = math.radians
FPS, END = 30, 300
# épisode (modifiable avant build) : lettre + texte de la bonne réponse, ligne y (px sur 639) de la carte dans la capture
EP = {"letter": "B", "text": "Five", "row_y": 247, "props": "stones"}

# Téléphone (échelle x10 : 1 unité = 10 cm)
PW, PH, PD, PR = 0.715, 1.466, 0.0825, 0.112
SW, SH, SR = 0.655, 1.42, 0.088
SB = 0.065            # bande "barre d'état" en haut de l'écran
IMG_H = 1.39          # hauteur de l'image de l'app sur l'écran
FRONT = PD / 2

LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); LOG.append(s); print("[BA3D]", s)

# ---------------------------------------------------------------- utilitaires
def fetch():
    os.makedirs(OUT + "/assets", exist_ok=True); os.makedirs(OUT + "/render", exist_ok=True)
    for f in ["s1_question.png", "s3_correct.png", "s5_verse.png", "InterDisplay-Black.otf", "Inter-Bold.otf", "icon.png"]:
        p = OUT + "/assets/" + f
        if not os.path.exists(p):
            open(p, "wb").write(urllib.request.urlopen(ASSETS + f).read())
    log("assets ok")

def rr_pts(w, h, r, n=12):
    pts = []
    for cx, cy, a0 in [(w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)]:
        for i in range(n + 1):
            a = R(a0 + 90 * i / n); pts.append((cx + r*math.cos(a), cy + r*math.sin(a)))
    return pts

def link(ob, parent=None, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    if parent: ob.parent = parent
    return ob

def slab(name, w, h, r, d, mats, parent=None, loc=(0, 0, 0), n=12, bevel=0.0, seg=4):
    bm = bmesh.new(); pts = rr_pts(w, h, r, n)
    vb = [bm.verts.new((x, y, -d/2)) for x, y in pts]
    vt = [bm.verts.new((x, y, d/2)) for x, y in pts]
    ft = bm.faces.new(vt); fb = bm.faces.new(list(reversed(vb)))
    N = len(pts)
    sides = [bm.faces.new((vb[i], vb[(i+1) % N], vt[(i+1) % N], vt[i])) for i in range(N)]
    ft.material_index = 1 if len(mats) > 1 else 0
    fb.material_index = 2 if len(mats) > 2 else 0
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    ob = link(bpy.data.objects.new(name, me), parent); ob.location = loc
    if bevel > 0:
        b = ob.modifiers.new("Bevel", "BEVEL"); b.width = bevel; b.segments = seg
        b.limit_method = "ANGLE"; b.angle_limit = R(50)
        try: b.harden_normals = True
        except Exception: pass
    return ob

def cyl(name, r, d, mat, parent, loc):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=r, radius2=r, depth=d)
    for f in bm.faces: f.smooth = len(f.verts) == 4
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    ob = link(bpy.data.objects.new(name, me), parent); ob.location = loc
    b = ob.modifiers.new("Bevel", "BEVEL"); b.width = 0.003; b.segments = 3; b.limit_method = "ANGLE"
    try: b.harden_normals = True
    except Exception: pass
    return ob

def nt_of(m):
    try: m.use_nodes = True
    except Exception: pass
    return m.node_tree

def setin(node, name, val):
    if name in node.inputs:
        try: node.inputs[name].default_value = val
        except Exception as e: log("input", name, e)

def pbsdf(name, color, metal=0.0, rough=0.3, coat=0.0, emis=None, es=0.0, aniso=0.0):
    m = bpy.data.materials.new(name); nt = nt_of(m); nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); o.location = (400, 0)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    setin(p, "Base Color", (*color, 1)); setin(p, "Metallic", metal); setin(p, "Roughness", rough)
    setin(p, "Coat Weight", coat); setin(p, "Coat Roughness", 0.03); setin(p, "Anisotropic", aniso)
    if emis: setin(p, "Emission Color", (*emis, 1)); setin(p, "Emission Strength", es)
    nt.links.new(p.outputs[0], o.inputs[0])
    return m

def fcurves(idb):
    ad = idb.animation_data
    if not ad or not ad.action: return []
    try: return list(ad.action.fcurves)
    except Exception: pass
    out = []
    try:
        for L in ad.action.layers:
            for s in L.strips:
                cb = s.channelbag(ad.action_slot)
                if cb: out += list(cb.fcurves)
    except Exception as e: log("fcurves", e)
    return out

def key(ob, path, frame, val):
    setattr(ob, path, val); ob.keyframe_insert(path, frame=frame)

def keys(ob, path, seq):
    for f, v in seq: key(ob, path, f, v)

def ease_all(idb, mode="BEZIER"):
    for fc in fcurves(idb):
        for k in fc.keyframe_points:
            k.interpolation = mode; k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"

def mats():
    M = {}
    M["ti"] = pbsdf("BA_Titanium", (0.60, 0.58, 0.55), metal=1.0, rough=0.22, aniso=0.4)
    M["front"] = pbsdf("BA_FrontGlass", (0.004, 0.004, 0.006), rough=0.04, coat=1.0)
    M["back"] = pbsdf("BA_BackGlass", (0.46, 0.44, 0.41), rough=0.42, coat=0.3)
    M["black"] = pbsdf("BA_Black", (0.003, 0.003, 0.004), rough=0.15, coat=1.0)
    M["lens"] = pbsdf("BA_Lens", (0.01, 0.012, 0.03), rough=0.02, coat=1.0)
    M["green"] = pbsdf("BA_Green", (0.05, 0.50, 0.29), rough=0.2, emis=(0.05, 0.55, 0.32), es=0.5)
    M["mint"] = pbsdf("BA_Mint", (0.82, 0.96, 0.88), rough=0.3, emis=(0.82, 0.96, 0.88), es=0.35)
    M["white"] = pbsdf("BA_White", (1, 1, 1), rough=0.3, emis=(1, 1, 1), es=0.9)
    M["navy"] = pbsdf("BA_Navy", (0.02, 0.022, 0.06), rough=0.35)
    return M

def view3d_areas():
    out = []
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D": out.append(a)
    return out

def set_view(shading="MATERIAL", camera=False):
    for a in view3d_areas():
        sp = a.spaces.active
        try: sp.shading.type = shading
        except Exception: pass
        if camera: sp.region_3d.view_perspective = "CAMERA"
        try: sp.overlay.show_overlays = True
        except Exception: pass
        a.tag_redraw()

# ---------------------------------------------------------------- étapes
def s1_clean():
    fetch()
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.curves,
                 bpy.data.worlds, bpy.data.particles, bpy.data.actions):
        for d in list(coll):
            try: coll.remove(d)
            except Exception: pass
    for c in list(bpy.data.collections):
        if c.name.startswith(("Riverbed", "ReedShapes")): bpy.data.collections.remove(c)
    for g in list(bpy.data.node_groups):
        if g.name.startswith("BA_"): bpy.data.node_groups.remove(g)
    sc = bpy.context.scene
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = END
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    log("scene propre")

def s2_body():
    global M
    M = mats()
    rig = link(bpy.data.objects.new("PhoneRig", None)); rig.empty_display_size = 0.5
    loc = link(bpy.data.objects.new("PhoneLocal", None), rig); loc.rotation_euler = (R(90), 0, 0)
    slab("Phone_Body", PW, PH, PR, PD, [M["ti"], M["front"], M["back"]], loc, n=16, bevel=0.016, seg=6)
    # boutons latéraux
    for nm, x, y, h in [("Btn_Action", -PW/2-0.003, 0.47, 0.07), ("Btn_VolUp", -PW/2-0.003, 0.33, 0.12),
                        ("Btn_VolDn", -PW/2-0.003, 0.18, 0.12), ("Btn_Power", PW/2+0.003, 0.28, 0.19)]:
        slab(nm, 0.012, h, 0.0059, 0.026, [M["ti"]], loc, loc=(x, y, 0), n=6)
    log("corps titane")

def s3_screen():
    loc = bpy.data.objects["PhoneLocal"]
    # écran avec UV
    bm = bmesh.new(); pts = rr_pts(SW, SH, SR, 16)
    f = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    uv = bm.loops.layers.uv.new()
    top = SH/2 - SB
    for l in f.loops:
        x, y = l.vert.co.x, l.vert.co.y
        l[uv].uv = ((x + SW/2) / SW, (y - (top - IMG_H)) / IMG_H)
    me = bpy.data.meshes.new("Screen"); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new("BA_Screen"); nt = nt_of(m); nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); o.location = (900, 0)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled"); p.location = (600, 0)
    setin(p, "Base Color", (0, 0, 0, 1)); setin(p, "Roughness", 0.06); setin(p, "Coat Weight", 1.0)
    setin(p, "Emission Strength", 1.0)
    ims = []
    for i, fn in enumerate(["s1_question.png", "s3_correct.png", "s5_verse.png"]):
        t = nt.nodes.new("ShaderNodeTexImage"); t.location = (-300, 300 - i*300)
        t.image = bpy.data.images.load(OUT + "/assets/" + fn, check_existing=True)
        t.extension = "EXTEND"; t.interpolation = "Cubic"; ims.append(t)
    mixes = []
    for i in range(2):
        v = nt.nodes.new("ShaderNodeValue"); v.name = v.label = "Mix%d" % (i+1); v.location = (0, 500 - i*200)
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.location = (200 + i*200, 200)
        nt.links.new(v.outputs[0], mx.inputs[0]); mixes.append(mx)
    nt.links.new(ims[0].outputs[0], mixes[0].inputs[6]); nt.links.new(ims[1].outputs[0], mixes[0].inputs[7])
    nt.links.new(mixes[0].outputs[2], mixes[1].inputs[6]); nt.links.new(ims[2].outputs[0], mixes[1].inputs[7])
    nt.links.new(mixes[1].outputs[2], p.inputs["Emission Color"])
    nt.links.new(p.outputs[0], o.inputs[0])
    me.materials.append(m)
    sc = link(bpy.data.objects.new("Screen", me), loc); sc.location = (0, 0, FRONT + 0.0006)
    # Dynamic Island
    slab("DynamicIsland", 0.175, 0.052, 0.026, 0.001, [M["black"]], loc, loc=(0, SH/2 - 0.048, FRONT + 0.0012))
    # bloc caméra au dos
    cx, cy, cz = PW/2 - 0.045 - 0.165, PH/2 - 0.045 - 0.165, -FRONT - 0.006
    slab("CamPlateau", 0.33, 0.33, 0.08, 0.012, [M["back"], M["back"], M["back"]], loc, loc=(cx, cy, cz), bevel=0.004)
    for i, (dx, dy) in enumerate([(0.075, 0.075), (0.075, -0.075), (-0.08, 0.0)]):
        cyl("LensRing%d" % i, 0.058, 0.02, M["ti"], loc, (cx + dx, cy + dy, cz - 0.012))
        cyl("Lens%d" % i, 0.043, 0.024, M["lens"], loc, (cx + dx, cy + dy, cz - 0.013))
    log("écran + caméras")

def s4_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("BA_World"); sc.world = w; nt = nt_of(w)
    bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    setin(bg, "Color", (0.006, 0.006, 0.016, 1)); setin(bg, "Strength", 1.0)
    # fond : halo violet
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=7)
    me = bpy.data.meshes.new("Backdrop"); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new("BA_Glow"); nt2 = nt_of(m); nt2.nodes.clear()
    o = nt2.nodes.new("ShaderNodeOutputMaterial"); o.location = (800, 0)
    tc = nt2.nodes.new("ShaderNodeTexCoord"); tc.location = (-800, 0)
    mp = nt2.nodes.new("ShaderNodeMapping"); mp.location = (-600, 0)
    mp.inputs["Scale"].default_value = (0.34, 0.27, 1)
    g = nt2.nodes.new("ShaderNodeTexGradient"); g.gradient_type = "SPHERICAL"; g.location = (-400, 0)
    cr = nt2.nodes.new("ShaderNodeValToRGB"); cr.location = (-200, 0)
    e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.006, 0.006, 0.018, 1)
    e[1].position = 1.0; e[1].color = (0.62, 0.50, 1.0, 1)
    mid = e.new(0.55); mid.color = (0.12, 0.08, 0.42, 1)
    em = nt2.nodes.new("ShaderNodeEmission"); em.location = (300, 0); em.name = "GlowEmit"
    em.inputs["Strength"].default_value = 1.0
    nt2.links.new(tc.outputs["Object"], mp.inputs[0]); nt2.links.new(mp.outputs[0], g.inputs[0])
    nt2.links.new(g.outputs[1], cr.inputs[0]); nt2.links.new(cr.outputs[0], em.inputs[0])
    nt2.links.new(em.outputs[0], o.inputs[0])
    me.materials.append(m)
    bd = link(bpy.data.objects.new("Backdrop", me)); bd.location = (0, 3.0, 0.15); bd.rotation_euler = (R(90), 0, 0)
    # lumières studio
    def area(nm, loc, size, energy, col, sy=None, tgt=(0, 0, 0)):
        L = bpy.data.lights.new(nm, "AREA"); L.energy = energy; L.color = col
        if sy: L.shape = "RECTANGLE"; L.size = size; L.size_y = sy
        else: L.size = size
        ob = link(bpy.data.objects.new(nm, L)); ob.location = loc
        c = ob.constraints.new("TRACK_TO"); c.target = tgt_empty; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
        return ob
    global tgt_empty
    tgt_empty = link(bpy.data.objects.new("LightTarget", None))
    area("Key", (-2.6, -3.0, 2.4), 2.5, 380, (1.0, 0.95, 0.9))
    area("RimViolet", (-2.3, 1.6, 0.3), 0.35, 260, (0.62, 0.5, 1.0), sy=4.0)
    area("RimGold", (2.3, 1.4, 0.6), 0.35, 300, (1.0, 0.78, 0.38), sy=4.0)
    area("Top", (0.3, -0.5, 3.2), 2.0, 120, (1, 1, 1))
    sw = area("Sweep", (-3.0, -2.2, 0.2), 0.25, 0, (1, 1, 1), sy=5.0)
    log("studio + halo")

def s5_card():
    loc = bpy.data.objects["PhoneLocal"]
    y = SH/2 - SB - (EP["row_y"]/639) * IMG_H
    card = link(bpy.data.objects.new("PopCard", None), loc); card.location = (0, y, FRONT + 0.002)
    card.empty_display_size = 0.1
    slab("Card_Border", 0.602, 0.112, 0.03, 0.010, [M["green"]], card, loc=(0, 0, 0.005), bevel=0.003)
    slab("Card_Face", 0.588, 0.098, 0.024, 0.012, [M["mint"]], card, loc=(0, 0, 0.007), bevel=0.003)
    slab("Card_Badge", 0.062, 0.062, 0.016, 0.008, [M["green"]], card, loc=(-0.243, 0, 0.0145), bevel=0.002)
    def txt(nm, body, font, size, mat, x):
        cu = bpy.data.curves.new(nm, "FONT"); cu.body = body
        cu.font = bpy.data.fonts.load(OUT + "/assets/" + font, check_existing=True)
        cu.size = size; cu.extrude = 0.002; cu.bevel_depth = 0.0; cu.align_x = "LEFT"; cu.align_y = "CENTER"
        cu.materials.append(mat)
        ob = link(bpy.data.objects.new(nm, cu), card); ob.location = (x, 0, 0.017)
        return ob
    b = txt("Card_B", EP["letter"], "Inter-Bold.otf", 0.04, M["white"], -0.2555)
    txt("Card_Five", EP["text"], "InterDisplay-Black.otf", 0.05, M["navy"], -0.195)
    for ob in [card] + list(card.children_recursive):
        ob.hide_render = ob.hide_viewport = True
    log("carte 3D 'Five'")

def s6_camera_anim():
    sc = bpy.context.scene
    tgt = link(bpy.data.objects.new("CamTarget", None))
    cd = bpy.data.cameras.new("Cam"); cd.lens = 50; cd.sensor_fit = "AUTO"
    cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 2.2
    cam = link(bpy.data.objects.new("Cam", cd)); sc.camera = cam
    c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    keys(cam, "location", [(1, (0.95, -4.6, 0.95)), (60, (0.35, -3.55, 0.35)), (135, (-0.25, -3.05, 0.22)),
                           (178, (0.0, -3.35, 0.08)), (240, (0.0, -2.2, -0.05))])
    keys(tgt, "location", [(1, (0, 0, 0.1)), (60, (0, 0, 0.05)), (178, (0, 0, 0)), (240, (0, 0, -0.26))])
    rig = bpy.data.objects["PhoneRig"]
    keys(rig, "location", [(1, (0, 0, -2.9)), (42, (0, 0, 0.03)), (88, (0, 0, 0.06)), (135, (0, 0, 0.0)),
                           (200, (0, 0, 0.04)), (240, (0, 0, 0.02))])
    keys(rig, "rotation_euler", [(1, (R(28), 0, R(-48))), (42, (R(6), R(-2), R(-15))), (88, (R(3), 0, R(-7))),
                                 (135, (R(2), 0, R(14))), (172, (R(4), 0, R(360))),
                                 (205, (R(1), 0, R(364))), (240, (0, 0, R(358)))])
    # écran : question -> correct -> verset
    nt = bpy.data.materials["BA_Screen"].node_tree
    for nm, a, b in [("Mix1", 78, 84), ("Mix2", 151, 154)]:
        v = nt.nodes[nm].outputs[0]
        v.default_value = 0; v.keyframe_insert("default_value", frame=a)
        v.default_value = 1; v.keyframe_insert("default_value", frame=b)
    # carte qui sort de l'écran
    card = bpy.data.objects["PopCard"]; base = card.location.copy()
    for ob in [card] + list(card.children_recursive):
        for f, h in [(1, True), (90, True), (91, False), (146, False), (147, True)]:
            ob.hide_render = ob.hide_viewport = h
            ob.keyframe_insert("hide_render", frame=f); ob.keyframe_insert("hide_viewport", frame=f)
    keys(card, "location", [(91, tuple(base)), (103, (base.x - 0.02, base.y + 0.06, base.z + 0.52)),
                            (110, (base.x - 0.015, base.y + 0.05, base.z + 0.46)),
                            (134, (base.x - 0.01, base.y + 0.07, base.z + 0.48)), (146, tuple(base))])
    keys(card, "rotation_euler", [(91, (0, 0, 0)), (103, (R(-16), R(10), R(-3))), (110, (R(-12), R(7), R(-2))),
                                  (134, (R(-10), R(5), R(-1))), (146, (0, 0, 0))])
    keys(card, "scale", [(91, (1, 1, 1)), (103, (1.2, 1.2, 1.2)), (110, (1.13, 1.13, 1.13)),
                         (134, (1.13, 1.13, 1.13)), (146, (1, 1, 1))])
    # reflet lumineux qui balaie le verre
    sw = bpy.data.objects["Sweep"]
    keys(sw, "location", [(96, (-3.0, -2.6, 0.2)), (128, (3.0, -2.6, 0.2)), (210, (-3.0, -2.6, 0.2)), (236, (3.0, -2.6, 0.2))])
    L = sw.data
    for f, e in [(95, 0), (100, 900), (124, 900), (129, 0), (209, 0), (214, 900), (232, 900), (237, 0)]:
        L.energy = e; L.keyframe_insert("energy", frame=f)
    # halo qui respire
    em = bpy.data.materials["BA_Glow"].node_tree.nodes["GlowEmit"].inputs["Strength"]
    for f, s in [(1, 0.0), (35, 1.0), (92, 1.25), (150, 0.95), (240, 1.15)]:
        em.default_value = s; em.keyframe_insert("default_value", frame=f)
    for ob in [cam, tgt, rig, card, sw]: ease_all(ob)
    sc.frame_set(1)
    log("caméra + animation")

def s7_render_settings():
    sc = bpy.context.scene; r = sc.render
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: r.engine = eng; break
        except Exception: pass
    ee = sc.eevee
    for k, v in [("taa_render_samples", 48), ("taa_samples", 16), ("use_raytracing", True), ("use_shadows", True),
                 ("use_gtao", True), ("use_bloom", True)]:
        try: setattr(ee, k, v)
        except Exception: pass
    r.use_motion_blur = True
    try: r.motion_blur_shutter = 0.6
    except Exception: pass
    for vt in ("Khronos PBR Neutral", "AgX", "Standard"):
        try: sc.view_settings.view_transform = vt; break
        except Exception: pass
    try: sc.view_settings.look = "None"
    except Exception: pass
    r.filepath = OUT + "/render/ba3d_"
    try: r.image_settings.media_type = "VIDEO"
    except Exception: pass
    try:
        r.image_settings.file_format = "FFMPEG"
        r.ffmpeg.format = "MPEG4"; r.ffmpeg.codec = "H264"; r.ffmpeg.constant_rate_factor = "HIGH"
        r.ffmpeg.ffmpeg_preset = "GOOD"
    except Exception as e: log("ffmpeg", e)
    sc.frame_set(100)
    set_view("RENDERED", camera=True)
    try: bpy.ops.wm.save_as_mainfile(filepath=OUT + "/ba3d_scene.blend")
    except Exception as e: log("save", e)
    log("rendu prêt :", r.engine, sc.view_settings.view_transform)


# ======================================================================
#  UNIVERS : le torrent de la vallée d'Éla, heure dorée
# ======================================================================
PHONE_Z = 1.6
SUN_DIR = Vector((0.25, -0.9, -0.36)).normalized()   # direction de la lumière (du soleil vers la scène)

def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def H(x, y):
    d = abs(x)
    z = -0.35 + smooth(4.5, 8.0, d) * 0.75 + max(0.0, d - 8.0) * 0.02
    z += noise.noise(Vector((x * 0.12, y * 0.12, 0.3))) * 0.18 * smooth(4.0, 9.0, d)
    z += noise.noise(Vector((x * 0.6, y * 0.6, 1.7))) * 0.04
    z += 50.0 * smooth(140.0, 520.0, d + max(0.0, y - 260.0) * 0.55) * (0.75 + 0.45 * noise.noise(Vector((x * 0.003, y * 0.003, 2.0))))
    return z

def grid(name, x0, x1, y0, y1, nx, ny, fz, mat):
    bm = bmesh.new()
    V = [[bm.verts.new((x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, 0)) for i in range(nx + 1)] for j in range(ny + 1)]
    for v in bm.verts: v.co.z = fz(v.co.x, v.co.y)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])); f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))

def node(nt, t, loc=(0, 0), **kw):
    n = nt.nodes.new(t); n.location = loc
    for k, v in kw.items():
        try: setattr(n, k, v)
        except Exception: pass
    return n

def ramp(cr, stops):
    e = cr.color_ramp.elements
    while len(e) > 2: e.remove(e[-1])
    e[0].position, e[0].color = stops[0][0], (*stops[0][1], 1)
    e[1].position, e[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        x = e.new(p); x.color = (*c, 1)

def mat_ground(name, c_dry, c_wet, c_dark, rough=0.85, scale=2.0, bump=0.35, wet_line=0.12):
    m = bpy.data.materials.new(name); nt = nt_of(m); nt.nodes.clear()
    o = node(nt, "ShaderNodeOutputMaterial", (900, 0))
    p = node(nt, "ShaderNodeBsdfPrincipled", (600, 0))
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    n1 = node(nt, "ShaderNodeTexNoise", (-600, 200)); n1.inputs["Scale"].default_value = scale
    setin(n1, "Detail", 12.0); setin(n1, "Roughness", 0.62)
    v1 = node(nt, "ShaderNodeTexVoronoi", (-600, -150)); v1.inputs["Scale"].default_value = scale * 6
    cr = node(nt, "ShaderNodeValToRGB", (-300, 200)); ramp(cr, [(0.3, c_dark), (0.55, c_dry), (0.8, tuple(min(1, c * 1.25) for c in c_dry))])
    sep = node(nt, "ShaderNodeSeparateXYZ", (-600, -400))
    wet = node(nt, "ShaderNodeMapRange", (-300, -400))
    wet.inputs[1].default_value = wet_line; wet.inputs[2].default_value = wet_line - 0.35
    mx = node(nt, "ShaderNodeMix", (100, 200)); mx.data_type = "RGBA"
    mx.inputs[7].default_value = (*c_wet, 1)
    rr = node(nt, "ShaderNodeMapRange", (100, -300)); rr.inputs[3].default_value = rough; rr.inputs[4].default_value = 0.25
    bp = node(nt, "ShaderNodeBump", (300, -200)); bp.inputs["Strength"].default_value = bump
    add = node(nt, "ShaderNodeMath", (-300, -150), operation="MULTIPLY_ADD")
    add.inputs[1].default_value = 0.5
    L = nt.links.new
    L(tc.outputs["Object"], n1.inputs["Vector"]); L(tc.outputs["Object"], v1.inputs["Vector"]); L(tc.outputs["Object"], sep.inputs[0])
    L(n1.outputs["Fac"], cr.inputs[0]); L(cr.outputs[0], mx.inputs[6])
    L(sep.outputs[2], wet.inputs[0]); L(wet.outputs[0], mx.inputs[0]); L(wet.outputs[0], rr.inputs[0])
    L(v1.outputs["Distance"], add.inputs[0]); L(n1.outputs["Fac"], add.inputs[2]); L(add.outputs[0], bp.inputs["Height"])
    L(mx.outputs[2], p.inputs["Base Color"]); L(rr.outputs[0], p.inputs["Roughness"]); L(bp.outputs[0], p.inputs["Normal"])
    L(p.outputs[0], o.inputs[0])
    return m

def mat_stone(name, base, vein, rough=0.32, coat=0.5, glow=False):
    m = bpy.data.materials.new(name); nt = nt_of(m); nt.nodes.clear()
    o = node(nt, "ShaderNodeOutputMaterial", (900, 0))
    p = node(nt, "ShaderNodeBsdfPrincipled", (600, 0)); p.name = "P"
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    n1 = node(nt, "ShaderNodeTexNoise", (-600, 200)); n1.inputs["Scale"].default_value = 1.6
    setin(n1, "Detail", 4.0); setin(n1, "Roughness", 0.45)
    n2 = node(nt, "ShaderNodeTexNoise", (-600, -150)); n2.inputs["Scale"].default_value = 9.0; setin(n2, "Detail", 3.0)
    cr = node(nt, "ShaderNodeValToRGB", (-300, 200))
    ramp(cr, [(0.35, vein), (0.5, base), (0.7, tuple(min(1, c * 1.18) for c in base))])
    bp = node(nt, "ShaderNodeBump", (300, -200)); bp.inputs["Strength"].default_value = 0.06
    L = nt.links.new
    L(tc.outputs["Object"], n1.inputs["Vector"]); L(tc.outputs["Object"], n2.inputs["Vector"])
    L(n1.outputs["Fac"], cr.inputs[0]); L(cr.outputs[0], p.inputs["Base Color"]); L(n2.outputs["Fac"], bp.inputs["Height"])
    L(bp.outputs[0], p.inputs["Normal"]); L(p.outputs[0], o.inputs[0])
    setin(p, "Roughness", rough); setin(p, "Coat Weight", coat); setin(p, "Coat Roughness", 0.08)
    if glow: setin(p, "Emission Color", (1.0, 0.72, 0.3, 1)); setin(p, "Emission Strength", 0.0)
    return m

def pebble_mesh(name, seed, sx, sy, sz, sub=3):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    off = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
    for v in bm.verts:
        n = noise.noise(v.co * 1.2 + off) * 0.14 + noise.noise(v.co * 3.0 + off) * 0.035
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz)) * (1 + n)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return me

def u1_valley():
    sc = bpy.context.scene
    try: sc.unit_settings.scale_length = 0.1
    except Exception: pass
    random.seed(7)
    g_near = mat_ground("BA_Riverbed", (0.42, 0.33, 0.22), (0.16, 0.12, 0.08), (0.24, 0.18, 0.12), scale=1.6)
    g_far = mat_ground("BA_Hills", (0.55, 0.42, 0.27), (0.55, 0.42, 0.27), (0.33, 0.27, 0.16), scale=0.05, bump=0.2, wet_line=-50)
    grid("Ground_Near", -26, 26, -14, 62, 208, 304, H, g_near)
    grid("Ground_Far", -1600, 1600, -80, 2400, 200, 180,
         lambda x, y: H(x, y) - (3.0 if (abs(x) < 25 and y < 60) else 0.0), g_far)
    # eau
    m = bpy.data.materials.new("BA_Water"); nt = nt_of(m); nt.nodes.clear()
    o = node(nt, "ShaderNodeOutputMaterial", (900, 0)); p = node(nt, "ShaderNodeBsdfPrincipled", (600, 0))
    setin(p, "Base Color", (0.30, 0.52, 0.50, 1)); setin(p, "Roughness", 0.02); setin(p, "IOR", 1.333)
    setin(p, "Transmission Weight", 1.0)
    tc = node(nt, "ShaderNodeTexCoord", (-700, 0))
    mp = node(nt, "ShaderNodeMapping", (-500, 0)); mp.inputs["Scale"].default_value = (1.0, 0.55, 1.0)
    nz = node(nt, "ShaderNodeTexNoise", (-300, 0), noise_dimensions="4D"); nz.name = "WaterNoise"
    nz.inputs["Scale"].default_value = 1.4; setin(nz, "Detail", 6.0); setin(nz, "Roughness", 0.55)
    bp = node(nt, "ShaderNodeBump", (300, -200)); bp.inputs["Strength"].default_value = 0.22
    L = nt.links.new
    L(tc.outputs["Object"], mp.inputs[0]); L(mp.outputs[0], nz.inputs["Vector"]); L(nz.outputs["Fac"], bp.inputs["Height"])
    L(bp.outputs[0], p.inputs["Normal"]); L(p.outputs[0], o.inputs[0])
    try:
        d = nz.inputs["W"].driver_add("default_value"); d.driver.expression = "frame/70"
    except Exception as e: log("driver", e)
    for attr in ("use_raytrace_refraction", "use_screen_refraction"):
        try: setattr(m, attr, True)
        except Exception: pass
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1)
    me = bpy.data.meshes.new("Water"); bm.to_mesh(me); bm.free(); me.materials.append(m)
    w = link(bpy.data.objects.new("Water", me)); w.scale = (7.2, 230, 1); w.location = (0, 215, 0)
    # cailloux du lit + rochers des berges
    coll = bpy.data.collections.new("Riverbed"); sc.collection.children.link(coll)
    sm = [mat_stone("BA_Pebble%d" % i, c, v) for i, (c, v) in enumerate([
        ((0.52, 0.47, 0.40), (0.30, 0.26, 0.21)), ((0.62, 0.55, 0.45), (0.38, 0.33, 0.27)),
        ((0.36, 0.33, 0.30), (0.20, 0.18, 0.16)), ((0.58, 0.44, 0.33), (0.34, 0.25, 0.18))])]
    bases = []
    for i in range(8):
        me = pebble_mesh("PebbleBase%d" % i, i + 1, random.uniform(0.9, 1.3), random.uniform(0.7, 1.0), random.uniform(0.45, 0.65), sub=3)
        me.materials.append(sm[i % 4]); bases.append(me)
    n = 0
    for k in range(650):
        y = -10 + (random.random() ** 1.6) * 70
        x = random.gauss(0, 3.2)
        if abs(x) > 12: continue
        r = random.uniform(0.05, 0.26) * (1.0 + 0.04 * max(0, y))
        ob = link(bpy.data.objects.new("Pebble", random.choice(bases)), coll=coll)
        ob.scale = (r, r, r); ob.location = (x, y, H(x, y) + r * 0.25)
        ob.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0, 6.28)); n += 1
    for k in range(26):
        side = random.choice((-1, 1)); x = side * random.uniform(6.5, 16); y = random.uniform(-4, 60)
        r = random.uniform(0.6, 2.6)
        ob = link(bpy.data.objects.new("Boulder", random.choice(bases)), coll=coll)
        ob.scale = (r, r * 0.9, r * 0.8); ob.location = (x, y, H(x, y) + r * 0.1)
        ob.rotation_euler = (random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, 6.28))
    log("vallée + torrent :", n, "galets")

def u1b_reeds():
    g = bpy.data.objects["Ground_Near"]; me = g.data
    vg = g.vertex_groups.new(name="berges")
    for v in me.vertices:
        x, y = v.co.x, v.co.y; d = abs(x)
        w = smooth(2.7, 3.7, d) * (1.0 - smooth(13.0, 19.0, d))
        w *= max(0.0, min(1.0, 0.55 + 1.6 * noise.noise(Vector((x * 0.35, y * 0.35, 4.2)))))
        if y < -6: w = 0.0
        if w > 0.01: vg.add([v.index], w, "REPLACE")
    def blade(name, h, wd, bend, seg=6):
        bm = bmesh.new(); prev = None
        for k in range(seg + 1):
            t = k / seg; z = h * t; off = bend * t * t; ww = wd * (1 - t * 0.92)
            a = bm.verts.new((z, -ww / 2, off)); b = bm.verts.new((z, ww / 2, off))
            if prev: bm.faces.new((prev[0], prev[1], b, a))
            prev = (a, b)
        for f in bm.faces: f.smooth = True
        m = bpy.data.meshes.new(name); bm.to_mesh(m); bm.free(); return m
    rm = bpy.data.materials.new("BA_Reed"); nt = nt_of(rm); nt.nodes.clear()
    o = node(nt, "ShaderNodeOutputMaterial", (600, 0)); p = node(nt, "ShaderNodeBsdfPrincipled", (300, 0))
    oi = node(nt, "ShaderNodeObjectInfo", (-300, 0))
    cr = node(nt, "ShaderNodeValToRGB", (0, 0)); ramp(cr, [(0.0, (0.30, 0.27, 0.10)), (0.5, (0.52, 0.44, 0.22)), (1.0, (0.24, 0.30, 0.10))])
    nt.links.new(oi.outputs["Random"], cr.inputs[0]); nt.links.new(cr.outputs[0], p.inputs["Base Color"])
    setin(p, "Roughness", 0.55); setin(p, "Subsurface Weight", 0.25); setin(p, "Transmission Weight", 0.15)
    nt.links.new(p.outputs[0], o.inputs[0])
    coll = bpy.data.collections.new("RiverbedReeds"); bpy.context.scene.collection.children.link(coll)
    rcoll = bpy.data.collections.new("ReedShapes"); bpy.context.scene.collection.children.link(rcoll)
    for i, (h, wd, bd) in enumerate([(1.0, 0.035, 0.18), (0.8, 0.05, 0.3), (1.25, 0.03, 0.1), (0.6, 0.06, 0.25)]):
        m = blade("ReedShape%d" % i, h, wd, bd); m.materials.append(rm)
        ob = bpy.data.objects.new("ReedShape%d" % i, m); rcoll.objects.link(ob)
    try: bpy.context.view_layer.layer_collection.children[rcoll.name].exclude = True
    except Exception as e: log("exclude", e)
    ps = g.modifiers.new("Reeds", "PARTICLE_SYSTEM").particle_system
    st = ps.settings; st.name = "Reeds"; st.type = "HAIR"; st.count = 14000; st.hair_length = 1.0
    st.use_advanced_hair = True; st.render_type = "COLLECTION"; st.instance_collection = rcoll
    st.use_collection_pick_random = True; st.particle_size = 3.6; st.size_random = 0.65
    st.use_rotations = True; st.rotation_mode = "NOR"; st.phase_factor_random = 2.0; st.rotation_factor_random = 0.08
    ps.vertex_group_density = "berges"; ps.seed = 3
    log("roseaux sur les berges")

def u2_sky():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("BA_Sky"); sc.world = w; nt = nt_of(w); nt.nodes.clear()
    o = node(nt, "ShaderNodeOutputWorld", (1100, 0))
    bg = node(nt, "ShaderNodeBackground", (850, 100)); bg.inputs["Strength"].default_value = 0.75
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    sep = node(nt, "ShaderNodeSeparateXYZ", (-650, 150))
    mr = node(nt, "ShaderNodeMapRange", (-450, 150)); mr.inputs[1].default_value = -0.05; mr.inputs[2].default_value = 0.55
    cr = node(nt, "ShaderNodeValToRGB", (-250, 150))
    ramp(cr, [(0.0, (1.0, 0.42, 0.12)), (0.08, (1.0, 0.56, 0.26)), (0.28, (0.55, 0.50, 0.58)), (0.6, (0.16, 0.30, 0.62)), (1.0, (0.05, 0.12, 0.38))])
    dot = node(nt, "ShaderNodeVectorMath", (-650, -200), operation="DOT_PRODUCT")
    dot.inputs[1].default_value = tuple(-SUN_DIR)
    pw = node(nt, "ShaderNodeMath", (-450, -200), operation="POWER"); pw.inputs[1].default_value = 90.0
    pw2 = node(nt, "ShaderNodeMath", (-450, -380), operation="POWER"); pw2.inputs[1].default_value = 6.0
    disc = node(nt, "ShaderNodeMath", (-250, -200), operation="MULTIPLY_ADD")
    disc.inputs[1].default_value = 14.0
    halo = node(nt, "ShaderNodeMath", (-250, -380), operation="MULTIPLY"); halo.inputs[1].default_value = 0.9
    tot = node(nt, "ShaderNodeMath", (-50, -260), operation="ADD")
    sunc = node(nt, "ShaderNodeMix", (300, -100)); sunc.data_type = "RGBA"; sunc.blend_type = "ADD"
    sunc.inputs[7].default_value = (1.0, 0.68, 0.36, 1)
    L = nt.links.new
    L(tc.outputs["Generated"], sep.inputs[0]); L(sep.outputs[2], mr.inputs[0]); L(mr.outputs[0], cr.inputs[0])
    L(tc.outputs["Generated"], dot.inputs[0]); L(dot.outputs["Value"], pw.inputs[0]); L(dot.outputs["Value"], pw2.inputs[0])
    L(pw.outputs[0], disc.inputs[0]); L(pw2.outputs[0], halo.inputs[0]); L(halo.outputs[0], disc.inputs[2])
    L(disc.outputs[0], tot.inputs[0]); tot.inputs[1].default_value = 0.0
    L(tot.outputs[0], sunc.inputs[0]); L(cr.outputs[0], sunc.inputs[6]); L(sunc.outputs[2], bg.inputs["Color"])
    L(bg.outputs[0], o.inputs["Surface"])
    vol = node(nt, "ShaderNodeVolumePrincipled", (850, -250))
    setin(vol, "Density", 0.0011); setin(vol, "Color", (1.0, 0.82, 0.62, 1)); setin(vol, "Anisotropy", 0.55)
    nt.nodes.remove(vol)
    # brume locale (un volume de monde bloquerait le ciel dans EEVEE)
    hm = bpy.data.materials.new("BA_Haze"); hn = nt_of(hm); hn.nodes.clear()
    ho = node(hn, "ShaderNodeOutputMaterial", (300, 0)); hv = node(hn, "ShaderNodeVolumePrincipled", (0, 0))
    setin(hv, "Density", 0.0014); setin(hv, "Color", (1.0, 0.86, 0.7, 1)); setin(hv, "Anisotropy", 0.75)
    hn.links.new(hv.outputs[0], ho.inputs["Volume"])
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new("Haze"); bm.to_mesh(me); bm.free(); me.materials.append(hm)
    hz = link(bpy.data.objects.new("Haze", me)); hz.scale = (90, 260, 40); hz.location = (0, 120, 18)
    hz.display_type = "BOUNDS"
    # soleil rasant (contre-jour)
    sd = bpy.data.lights.new("Sun", "SUN"); sd.energy = 5.0; sd.color = (1.0, 0.74, 0.46); sd.angle = R(1.2)
    sun = link(bpy.data.objects.new("Sun", sd))
    sun.rotation_euler = SUN_DIR.to_track_quat("-Z", "Y").to_euler()
    # lumières d'appoint pour le téléphone
    def area(nm, loc, size, energy, col, sy=None):
        Ld = bpy.data.lights.new(nm, "AREA"); Ld.energy = energy; Ld.color = col
        if sy: Ld.shape = "RECTANGLE"; Ld.size = size; Ld.size_y = sy
        else: Ld.size = size
        ob = link(bpy.data.objects.new(nm, Ld)); ob.location = loc
        c = ob.constraints.new("TRACK_TO"); c.target = bpy.data.objects["PhoneRig"]
        c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
        if nm != "Sweep":
            for a in ("visible_glossy", "visible_transmission", "visible_camera"):
                try: setattr(ob, a, False)
                except Exception: pass
        return ob
    area("Key", (-2.4, -3.2, 3.2), 2.2, 100, (1.0, 0.9, 0.8))
    area("Fill", (2.8, -2.6, 1.2), 3.0, 40, (0.75, 0.8, 1.0))
    area("RimGold", (2.0, 1.8, 2.6), 0.3, 220, (1.0, 0.75, 0.4), sy=3.5)
    sw = area("Sweep", (-3.0, -2.6, PHONE_Z), 0.25, 0, (1, 1, 1), sy=5.0)
    sw.constraints.clear(); sw.rotation_euler = (R(90), 0, 0)
    log("ciel heure dorée + soleil + brume")

def u3_stones():
    global HERO
    sc = bpy.context.scene
    HERO = []
    random.seed(11)
    starts = [(-0.95, -1.55), (-0.4, -2.05), (0.18, -1.45), (0.72, -1.95), (1.25, -1.35)]
    for i, (x, y) in enumerate(starts):
        if EP.get("props") == "orbs":
            me = pebble_mesh("HeroStone%d" % i, 40 + i, 0.8, 0.8, 0.8, sub=4)
            om = pbsdf("BA_Hero%d" % i, (1.0, 0.82, 0.5), rough=0.05, coat=1.0, emis=(1.0, 0.75, 0.4), es=0.0)
            [n for n in om.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0].name = "P"
            setin(om.node_tree.nodes["P"], "Transmission Weight", 0.6)
            me.materials.append(om)
        else:
            me = pebble_mesh("HeroStone%d" % i, 40 + i, 1.15, 0.92, 0.62, sub=4)
            me.materials.append(mat_stone("BA_Hero%d" % i, (0.13, 0.118, 0.10), (0.045, 0.04, 0.035), rough=0.38, coat=0.4, glow=True))
        ob = link(bpy.data.objects.new("HeroStone%d" % i, me))
        r = 0.2 + 0.015 * (i % 3)
        ob.scale = (r, r, r); ob.location = (x, y, H(x, y) + r * 0.5)
        ob.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0, 6.28))
        sub = ob.modifiers.new("Sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 2
        HERO.append(ob)
    # gouttes (particules au ralenti)
    dm = pbsdf("BA_Drop", (0.9, 0.97, 1.0), rough=0.0, emis=(1, 0.85, 0.6), es=0.15)
    p = [n for n in dm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    setin(p, "Transmission Weight", 1.0); setin(p, "IOR", 1.333)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new("Drop"); bm.to_mesh(me); bm.free(); me.materials.append(dm)
    drop = link(bpy.data.objects.new("Drop", me)); drop.location = (0, -50, -20); drop.hide_render = True
    for i, ob in enumerate(HERO):
        ps = ob.modifiers.new("Drops", "PARTICLE_SYSTEM").particle_system
        st = ps.settings; st.name = "Drops%d" % i
        st.count = 70; st.frame_start = 18 + 6 * i; st.frame_end = 58 + 6 * i; st.lifetime = 140
        st.emit_from = "FACE"; st.normal_factor = 0.25; st.factor_random = 0.15
        try: st.timestep = 0.012
        except Exception: pass
        st.render_type = "OBJECT"; st.instance_object = drop
        st.particle_size = 0.014; st.size_random = 0.7
        st.use_rotations = False
        try: ps.seed = i * 9
        except Exception: pass
    # poussières dorées dans la lumière
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new("DustBox"); bm.to_mesh(me); bm.free()
    box = link(bpy.data.objects.new("DustBox", me)); box.scale = (6, 6, 3); box.location = (0, 0.5, 1.6)
    box.hide_render = True; box.display_type = "WIRE"
    mote_m = pbsdf("BA_Mote", (1, 0.85, 0.6), rough=0.5, emis=(1.0, 0.8, 0.5), es=6.0)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    me = bpy.data.meshes.new("Mote"); bm.to_mesh(me); bm.free(); me.materials.append(mote_m)
    mote = link(bpy.data.objects.new("Mote", me)); mote.location = (0, -50, -20); mote.hide_render = True
    ps = box.modifiers.new("Dust", "PARTICLE_SYSTEM").particle_system; st = ps.settings; st.name = "Dust"
    st.count = 900; st.frame_start = 1; st.frame_end = 1; st.lifetime = 2000; st.emit_from = "VOLUME"
    st.normal_factor = 0.0; st.render_type = "OBJECT"; st.instance_object = mote
    st.particle_size = 0.0045; st.size_random = 0.8; st.brownian_factor = 0.06
    st.effector_weights.gravity = 0.0; st.use_rotations = False
    try: st.timestep = 0.02
    except Exception: pass
    log("5 pierres + gouttes + poussières")

def u4_anim():
    sc = bpy.context.scene
    tgt = link(bpy.data.objects.new("CamTarget", None))
    cd = bpy.data.cameras.new("Cam"); cd.lens = 32; cd.sensor_fit = "AUTO"; cd.clip_end = 3000; cd.clip_start = 0.05
    cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 2.8
    cam = link(bpy.data.objects.new("Cam", cd)); sc.camera = cam
    c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    keys(cam, "location", [(1, (0.45, -4.6, 0.42)), (60, (0.3, -4.8, 0.55)), (108, (0.65, -4.5, 1.6)),
                           (170, (-0.45, -3.9, 1.55)), (200, (0.0, -3.95, 1.35)), (240, (0.1, -3.9, 1.6)),
                           (300, (0.0, -2.35, 1.42))])
    keys(tgt, "location", [(1, (0.15, -1.75, -0.08)), (60, (0.1, -1.4, 0.75)), (108, (0, 0, PHONE_Z)),
                           (170, (0, 0, PHONE_Z)), (200, (0, -0.35, 1.25)), (240, (0, 0, PHONE_Z)), (300, (0, 0, PHONE_Z - 0.24))])
    for f, l in [(1, 30), (60, 32), (108, 45), (240, 48), (300, 50)]:
        cd.lens = l; cd.keyframe_insert("lens", frame=f)
    rig = bpy.data.objects["PhoneRig"]
    keys(rig, "location", [(1, (0, 0.4, 6.5)), (58, (0, 0.4, 6.5)), (104, (0, 0, PHONE_Z)), (150, (0, 0, PHONE_Z + 0.04)),
                           (205, (0, 0, PHONE_Z)), (245, (0, 0, PHONE_Z + 0.03)), (300, (0, 0, PHONE_Z + 0.01))])
    keys(rig, "rotation_euler", [(1, (R(40), R(10), R(-60))), (58, (R(40), R(10), R(-60))), (104, (R(5), R(-2), R(-14))),
                                 (150, (R(3), 0, R(-6))), (205, (R(2), 0, R(10))), (238, (R(4), 0, R(360))),
                                 (265, (R(1), 0, R(363))), (300, (0, 0, R(359)))])
    # écran qui s'allume puis : question -> correct -> verset
    smat = bpy.data.materials["BA_Screen"]; nt = smat.node_tree
    pr = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0].inputs["Emission Strength"]
    for f, v in [(1, 0.0), (84, 0.0), (100, 1.0)]:
        pr.default_value = v; pr.keyframe_insert("default_value", frame=f)
    for nm, a, b in [("Mix1", 140, 145), ("Mix2", 220, 223)]:
        v = nt.nodes[nm].outputs[0]
        v.default_value = 0; v.keyframe_insert("default_value", frame=a)
        v.default_value = 1; v.keyframe_insert("default_value", frame=b)
    # carte "Five" qui jaillit de l'écran (ralenti)
    card = bpy.data.objects["PopCard"]; base = card.location.copy()
    for ob in [card] + list(card.children_recursive):
        for f, h in [(1, True), (151, True), (152, False), (206, False), (207, True)]:
            ob.hide_render = ob.hide_viewport = h
            ob.keyframe_insert("hide_render", frame=f); ob.keyframe_insert("hide_viewport", frame=f)
    keys(card, "location", [(152, tuple(base)), (160, (base.x - 0.02, base.y + 0.05, base.z + 0.42)),
                            (200, (base.x - 0.03, base.y + 0.08, base.z + 0.5)), (206, tuple(base))])
    keys(card, "rotation_euler", [(152, (0, 0, 0)), (160, (R(-14), R(9), R(-3))), (200, (R(-8), R(4), R(-1))), (206, (0, 0, 0))])
    keys(card, "scale", [(152, (1, 1, 1)), (160, (1.16, 1.16, 1.16)), (200, (1.12, 1.12, 1.12)), (206, (1, 1, 1))])
    # les 5 pierres : sortent de l'eau au ralenti, tournent autour du téléphone, s'alignent, entrent dans l'écran
    for i, ob in enumerate(HERO):
        p0 = ob.location.copy(); r = ob.scale.x
        t_up0, t_up1 = 14 + 6 * i, 62 + 6 * i
        lift = (p0.x * 0.8, p0.y + 0.35, 0.55 + 0.12 * i)
        keys(ob, "location", [(1, tuple(p0)), (t_up0, tuple(p0)), (t_up0 + 10, (p0.x, p0.y, p0.z + 0.35)), (t_up1, lift)])
        th0 = R(-150 + 30 * i); w = R(190) / 75.0
        for f in range(100, 176, 5):
            th = th0 + w * (f - 100)
            z = 1.2 + 0.16 * math.sin(th * 2 + i) + 0.06 * i
            key(ob, "location", f, (1.08 * math.cos(th), 1.08 * math.sin(th), z))
        key(ob, "location", 192, (-0.44 + 0.22 * i, -0.15, 0.72))
        key(ob, "location", 204, (-0.44 + 0.22 * i, -0.17, 0.74))
        key(ob, "location", 216, (0.0, -0.06, PHONE_Z - 0.1))
        q = r * 0.62
        keys(ob, "scale", [(1, (r, r, r)), (176, (r, r, r)), (192, (q, q, q)), (204, (q, q, q)), (216, (0.0, 0.0, 0.0))])
        ob.rotation_euler = ob.rotation_euler; ob.keyframe_insert("rotation_euler", frame=1)
        e = ob.rotation_euler
        ob.rotation_euler = (e.x + random.uniform(2, 5), e.y + random.uniform(-3, 3), e.z + random.uniform(3, 7))
        ob.keyframe_insert("rotation_euler", frame=216)
        ease_all(ob)
        for fc in fcurves(ob):
            if fc.data_path == "rotation_euler":
                for k in fc.keyframe_points: k.interpolation = "LINEAR"
        em = ob.data.materials[0].node_tree.nodes["P"].inputs["Emission Strength"]
        g = 184 + 4 * i
        for f, v in [(1, 0.0), (g - 1, 0.0), (g + 2, 0.9), (g + 9, 0.18), (210, 0.18), (216, 1.2)]:
            em.default_value = v; em.keyframe_insert("default_value", frame=f)
    # reflets qui balaient le verre
    sw = bpy.data.objects["Sweep"]
    keys(sw, "location", [(112, (-3.0, -2.6, PHONE_Z)), (140, (3.0, -2.6, PHONE_Z)),
                          (262, (-3.0, -2.6, PHONE_Z)), (292, (3.0, -2.6, PHONE_Z))])
    Ld = sw.data
    for f, e in [(111, 0), (116, 700), (136, 700), (141, 0), (261, 0), (266, 700), (288, 700), (293, 0)]:
        Ld.energy = e; Ld.keyframe_insert("energy", frame=f)
    for ob in [cam, tgt, rig, card, sw]: ease_all(ob)
    sc.frame_set(150)
    log("caméra + animation 10 s")

def u5_render():
    sc = bpy.context.scene; r = sc.render
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: r.engine = eng; break
        except Exception: pass
    ee = sc.eevee
    for k, v in [("taa_render_samples", 24), ("taa_samples", 12), ("use_raytracing", True), ("use_shadows", True),
                 ("volumetric_end", 500.0), ("volumetric_tile_size", "8"), ("use_volumetric_shadows", True),
                 ("volumetric_samples", 48), ("fast_gi_method", "GLOBAL_ILLUMINATION")]:
        try: setattr(ee, k, v)
        except Exception as e: log("eevee", k, e)
    try: ee.ray_tracing_options.resolution_scale = "2"
    except Exception: pass
    r.use_motion_blur = True
    try: r.motion_blur_shutter = 0.5
    except Exception: pass
    for vt in ("AgX", "Khronos PBR Neutral"):
        try: sc.view_settings.view_transform = vt; break
        except Exception: pass
    for lk in ("AgX - Medium High Contrast", "AgX - Punchy", "Punchy", "None"):
        try: sc.view_settings.look = lk; break
        except Exception: pass
    sc.view_settings.exposure = -0.25
    # glow (compositeur)
    try:
        ng = bpy.data.node_groups.new("BA_Comp", "CompositorNodeTree")
        sc.compositing_node_group = ng
        rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare")
        try: ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        except Exception: pass
        out = ng.nodes.new("NodeGroupOutput")
        for k, v in [("glare_type", "BLOOM"), ("quality", "HIGH"), ("threshold", 0.9), ("size", 7), ("mix", -0.75)]:
            try: setattr(gl, k, v)
            except Exception: pass
        for k, v in [("Type", "Bloom"), ("Threshold", 0.9), ("Strength", 0.35), ("Size", 0.6), ("Quality", "High")]:
            if k in gl.inputs:
                try: gl.inputs[k].default_value = v
                except Exception: pass
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"]); ng.links.new(gl.outputs["Image"], out.inputs[0])
        log("glow ok (5.x)")
    except Exception as e:
        log("compositeur", e)
    r.filepath = OUT + "/render/ba3d_v2_"
    try: r.image_settings.media_type = "VIDEO"
    except Exception: pass
    try:
        r.image_settings.file_format = "FFMPEG"
        r.ffmpeg.format = "MPEG4"; r.ffmpeg.codec = "H264"; r.ffmpeg.constant_rate_factor = "HIGH"
    except Exception as e: log("ffmpeg", e)
    set_view("RENDERED", camera=True)
    for a in view3d_areas():
        try: a.spaces.active.overlay.show_overlays = False
        except Exception: pass
        try: a.spaces.active.shading.use_compositor = "ALWAYS"
        except Exception: pass
    try: bpy.ops.wm.save_as_mainfile(filepath=OUT + "/ba3d_v2.blend")
    except Exception as e: log("save", e)
    log("prêt :", r.engine, sc.view_settings.view_transform)

STAGES = [s1_clean, s2_body, s3_screen, s5_card, u1_valley, u2_sky, u3_stones, u4_anim, u5_render]
_i = [0]

def _tick():
    f = STAGES[_i[0]]
    try: f()
    except Exception as e:
        import traceback; log("ERREUR", f.__name__, e); traceback.print_exc(); return None
    if _i[0] == 1: set_view("MATERIAL")
    _i[0] += 1
    return 1.5 if _i[0] < len(STAGES) else None

def build(delay=0.3):
    _i[0] = 0; LOG.clear()
    bpy.app.timers.register(_tick, first_interval=delay)

def T(f, n='q'):
    bpy.context.scene.frame_set(f); bpy.ops.render.render()
    bpy.data.images['Render Result'].save_render(OUT + '/render/%s_%03d.jpg' % (n, f))

def go(frame):
    bpy.context.scene.frame_set(frame)

def render_anim():
    w = bpy.context.window_manager.windows[0]
    with bpy.context.temp_override(window=w):
        bpy.ops.render.render("INVOKE_DEFAULT", animation=True)
