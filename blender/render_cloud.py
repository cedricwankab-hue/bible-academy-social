# Rendu 3D sans écran (GitHub Actions ou cloud) : Blender en module Python (pip install bpy==5.3.1), moteur Cycles CPU.
# Usage : python blender/render_cloud.py EPISODE.json CHUNK_INDEX OUT_DIR
#   Rend la tranche d'images CHUNK_INDEX (0..chunks-1) de l'épisode en JPEG dans OUT_DIR.
import bpy, json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ep_path, chunk, out_dir = sys.argv[1], int(sys.argv[2]), sys.argv[3]
EP = json.load(open(ep_path))
os.makedirs(out_dir, exist_ok=True)

work = os.path.join(os.getcwd(), "_ba3d_work")
os.makedirs(work + "/assets", exist_ok=True); os.makedirs(work + "/render", exist_ok=True)
# polices + icône communes, puis les 3 écrans de l'épisode sous les noms attendus par la scène
for f in ["InterDisplay-Black.otf", "Inter-Bold.otf", "icon.png"]:
    shutil.copy(os.path.join(HERE, "assets", f), work + "/assets/" + f)
for key, name in [("question", "s1_question.png"), ("correct", "s3_correct.png"), ("verse", "s5_verse.png")]:
    shutil.copy(os.path.join(HERE, EP["screens"][key]), work + "/assets/" + name)

g = {"__name__": "ba3d"}
exec(open(os.path.join(HERE, EP.get("scene", "ba3d_v2.py"))).read(), g)
g["OUT"] = work
g["EP"].update({k: EP["answer"][k] for k in ("letter", "text", "row_y")})
g["EP"]["props"] = EP.get("props", "stones")
for st in g["STAGES"]:
    st()

sc = bpy.context.scene; r = sc.render
r.engine = "CYCLES"
cy = sc.cycles
cy.device = "CPU"; cy.samples = int(EP.get("samples", 24))
cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
cy.use_denoising = True
try: cy.denoiser = "OPENIMAGEDENOISE"
except Exception: pass
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 6
cy.volume_bounces = 0; cy.transparent_max_bounces = 8
cy.volume_step_rate = 8.0; cy.volume_max_steps = 256
cy.caustics_reflective = False; cy.caustics_refractive = False
r.use_persistent_data = True
rx, ry = EP.get("res", [720, 1280])
r.resolution_x, r.resolution_y, r.resolution_percentage = rx, ry, 100
r.image_settings.media_type = "IMAGE"; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 95

f0, f1 = EP.get("frames", [1, 300])
n = int(EP.get("chunks", 12))
frames = EP["frames_list"] if EP.get("frames_list") else list(range(f0, f1 + 1))
size = -(-len(frames) // n)
mine = frames[chunk * size:(chunk + 1) * size]
print("tranche", chunk, "images", mine[:1], "…", mine[-1:], flush=True)
for fr in mine:
    t = time.time()
    sc.frame_set(fr)
    bpy.ops.render.render()
    bpy.data.images["Render Result"].save_render(os.path.join(out_dir, "%04d.jpg" % fr))
    print("image", fr, round(time.time() - t, 1), "s", flush=True)
