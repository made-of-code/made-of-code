import bpy, bmesh, math, sys, time
t0 = time.time()
DROPLETS = 0   # water droplets: off for now (they looked like damage)
from mathutils import Vector
# usage: blender -b -P turntable_apple.py -- WIDTH HEIGHT SAMPLES FRAMES OUTPUT_FOLDER
# Renders one slow all-angle turn (like turning a ball in your hand): the object spins
# AND tilts, so the top, the bottom and every side are shown. First and last frame match.
# If it is stopped, run the same command again: finished frames are skipped.
import os, json
W,H,S,NF = int(sys.argv[-5]), int(sys.argv[-4]), int(sys.argv[-3]), int(sys.argv[-2])
OUTDIR = sys.argv[-1]
os.makedirs(OUTDIR, exist_ok=True)
TILT_DEG = 80    # how far the top and bottom tip toward the camera
LIFT = 0.28      # the object floats up a little while it tips (kept small so it stays inside the picture)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def surf(th,ph):
    rho = math.sin(th)*(1+0.11*math.cos(th))
    rho *= 1+0.018*math.cos(5*ph+0.6)*math.sin(th) + 0.012*math.cos(3*ph)
    zz = math.cos(th)*0.95
    zz -= 0.34*math.exp(-(th/0.38)**2)
    zz += 0.13*math.exp(-((math.pi-th)/0.40)**2)
    zz += 0.015*math.cos(2*ph)*math.cos(th)
    return Vector((rho*math.cos(ph), rho*math.sin(ph), zz))
# ---- apple body: sphere reshaped into a real apple profile
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=96, radius=1.0)
for v in bm.verts:
    x,y,z = v.co
    th = math.acos(max(-1,min(1,z)))          # 0 top .. pi bottom
    ph = math.atan2(y,x)
    rho = math.sin(th)*(1+0.11*math.cos(th))   # wider shoulders
    rho *= 1+0.018*math.cos(5*ph+0.6)*math.sin(th) + 0.012*math.cos(3*ph)
    zz = math.cos(th)*0.95
    zz -= 0.34*math.exp(-(th/0.38)**2)         # stem cavity
    zz += 0.13*math.exp(-((math.pi-th)/0.40)**2)  # calyx dip
    zz += 0.015*math.cos(2*ph)*math.cos(th)
    v.co = Vector((rho*math.cos(ph)*1.0, rho*math.sin(ph)*1.0, zz))
me = bpy.data.meshes.new('apple'); bm.to_mesh(me); bm.free()
ap = bpy.data.objects.new('apple', me); sc.collection.objects.link(ap)
for p in me.polygons: p.use_smooth = True
ap.modifiers.new('s','SUBSURF').levels = 1
ap.rotation_euler = (math.radians(6), 0, math.radians(20))

# ---- apple skin shader
m = bpy.data.materials.new('skin'); m.use_nodes = True
n = m.node_tree.nodes; l = m.node_tree.links; n.clear()
out = n.new('ShaderNodeOutputMaterial'); bs = n.new('ShaderNodeBsdfPrincipled')
tc = n.new('ShaderNodeTexCoord')
mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (9,9,0.45)
nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.6; nz.inputs['Detail'].default_value = 2; nz.inputs['Roughness'].default_value = .4
l.new(tc.outputs['Object'], mp.inputs['Vector']); l.new(mp.outputs['Vector'], nz.inputs['Vector'])
# vertical blush gradient (yellow near cavity/base, deep red on the sides)
sep = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Object'], sep.inputs['Vector'])
zr = n.new('ShaderNodeMapRange'); zr.inputs['From Min'].default_value=-.8; zr.inputs['From Max'].default_value=.8
l.new(sep.outputs['Z'], zr.inputs['Value'])
mix1 = n.new('ShaderNodeMath'); mix1.operation='ADD'
ab = n.new('ShaderNodeMath'); ab.operation='ABSOLUTE'
cen = n.new('ShaderNodeMath'); cen.operation='SUBTRACT'; cen.inputs[1].default_value=.5
l.new(zr.outputs['Result'], cen.inputs[0]); l.new(cen.outputs['Value'], ab.inputs[0])
yel = n.new('ShaderNodeMapRange'); yel.inputs['From Min'].default_value=.44; yel.inputs['From Max'].default_value=.50; yel.inputs['To Min'].default_value=0; yel.inputs['To Max'].default_value=.35
l.new(ab.outputs['Value'], yel.inputs['Value'])
nzs = n.new('ShaderNodeMath'); nzs.operation='MULTIPLY'; nzs.inputs[1].default_value=.55
l.new(nz.outputs['Fac'], nzs.inputs[0])
l.new(yel.outputs['Result'], mix1.inputs[0]); l.new(nzs.outputs['Value'], mix1.inputs[1])
cr = n.new('ShaderNodeValToRGB')
cr.color_ramp.elements[0].position=.05; cr.color_ramp.elements[0].color=(.09,.002,.005,1)
cr.color_ramp.elements[1].position=.88; cr.color_ramp.elements[1].color=(.56,.20,.035,1)
e = cr.color_ramp.elements.new(.30); e.color=(.34,.008,.014,1)
e2 = cr.color_ramp.elements.new(.52); e2.color=(.50,.022,.024,1)
l.new(mix1.outputs['Value'], cr.inputs['Fac'])
# lenticels: tiny, soft, uneven pale dots
vo = n.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value=34; l.new(tc.outputs['Object'], vo.inputs['Vector'])
dot = n.new('ShaderNodeMapRange'); dot.inputs['From Min'].default_value=.07; dot.inputs['From Max'].default_value=.19; dot.inputs['To Min'].default_value=1; dot.inputs['To Max'].default_value=0
l.new(vo.outputs['Distance'], dot.inputs['Value'])
nv = n.new('ShaderNodeTexNoise'); nv.inputs['Scale'].default_value=5; l.new(tc.outputs['Object'], nv.inputs['Vector'])
vr = n.new('ShaderNodeMapRange'); vr.inputs['From Min'].default_value=.35; vr.inputs['From Max'].default_value=.65; vr.inputs['To Min'].default_value=.15; vr.inputs['To Max'].default_value=1
l.new(nv.outputs['Fac'], vr.inputs['Value'])
dm = n.new('ShaderNodeMath'); dm.operation='MULTIPLY'; l.new(dot.outputs['Result'], dm.inputs[0]); l.new(vr.outputs['Result'], dm.inputs[1])
dm2 = n.new('ShaderNodeMath'); dm2.operation='MULTIPLY'; dm2.inputs[1].default_value=.42; l.new(dm.outputs['Value'], dm2.inputs[0])
mx = n.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.inputs[7].default_value=(.82,.62,.48,1)
l.new(dm2.outputs['Value'], mx.inputs[0]); l.new(cr.outputs['Color'], mx.inputs[6])
# russet colour in the stem cavity, dry brown at the base
vm = n.new('ShaderNodeVectorMath'); vm.operation='MULTIPLY'; vm.inputs[1].default_value=(1,1,0); l.new(tc.outputs['Object'], vm.inputs[0])
vl = n.new('ShaderNodeVectorMath'); vl.operation='LENGTH'; l.new(vm.outputs['Vector'], vl.inputs[0])
zp = n.new('ShaderNodeMath'); zp.operation='GREATER_THAN'; zp.inputs[1].default_value=0; l.new(sep.outputs['Z'], zp.inputs[0])
zn = n.new('ShaderNodeMath'); zn.operation='LESS_THAN'; zn.inputs[1].default_value=0; l.new(sep.outputs['Z'], zn.inputs[0])
rt = n.new('ShaderNodeMapRange'); rt.inputs['From Min'].default_value=.32; rt.inputs['From Max'].default_value=.10; rt.inputs['To Min'].default_value=0; rt.inputs['To Max'].default_value=.75; l.new(vl.outputs['Value'], rt.inputs['Value'])
rb = n.new('ShaderNodeMapRange'); rb.inputs['From Min'].default_value=.24; rb.inputs['From Max'].default_value=.07; rb.inputs['To Min'].default_value=0; rb.inputs['To Max'].default_value=.95; l.new(vl.outputs['Value'], rb.inputs['Value'])
ft = n.new('ShaderNodeMath'); ft.operation='MULTIPLY'; l.new(rt.outputs['Result'], ft.inputs[0]); l.new(zp.outputs['Value'], ft.inputs[1])
fb = n.new('ShaderNodeMath'); fb.operation='MULTIPLY'; l.new(rb.outputs['Result'], fb.inputs[0]); l.new(zn.outputs['Value'], fb.inputs[1])
mb = n.new('ShaderNodeMix'); mb.data_type='RGBA'; mb.inputs[7].default_value=(.13,.06,.03,1); l.new(fb.outputs['Value'], mb.inputs[0]); l.new(mx.outputs[2], mb.inputs[6])
mt = n.new('ShaderNodeMix'); mt.data_type='RGBA'; mt.inputs[7].default_value=(.20,.10,.04,1); l.new(ft.outputs['Value'], mt.inputs[0]); l.new(mb.outputs[2], mt.inputs[6])
l.new(mt.outputs[2], bs.inputs['Base Color'])
# waxy sheen + subsurface + micro bump
rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value=.18; rr.inputs['To Max'].default_value=.34; l.new(nz.outputs['Fac'], rr.inputs['Value'])
l.new(rr.outputs['Result'], bs.inputs['Roughness'])
bs.inputs['Subsurface Weight'].default_value=.18; bs.inputs['Subsurface Radius'].default_value=(.9,.15,.08); bs.inputs['Subsurface Scale'].default_value=.06
bs.inputs['Coat Weight'].default_value=.6; bs.inputs['Coat Roughness'].default_value=.06; bs.inputs['Specular IOR Level'].default_value=.6
bn = n.new('ShaderNodeBump'); bn.inputs['Strength'].default_value=.08
nz2 = n.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value=260; nz2.inputs['Detail'].default_value=3; l.new(tc.outputs['Object'], nz2.inputs['Vector'])
l.new(nz2.outputs['Fac'], bn.inputs['Height']); l.new(bn.outputs['Normal'], bs.inputs['Normal'])
l.new(bs.outputs['BSDF'], out.inputs['Surface'])
ap.data.materials.append(m)


# ---- water droplets on the skin
import random
random.seed(7)
dm_ = bpy.data.materials.new('water'); dm_.use_nodes=True
db = dm_.node_tree.nodes['Principled BSDF']
db.inputs['Base Color'].default_value=(1,1,1,1); db.inputs['Roughness'].default_value=0.0
db.inputs['IOR'].default_value=1.33; db.inputs['Transmission Weight'].default_value=1.0
for k in range(DROPLETS):
    th=random.uniform(.45,1.45); ph=random.uniform(-1.9,-0.2)
    p=surf(th,ph); nrm=Vector((p.x,p.y,p.z*0.9)).normalized()
    r=random.uniform(.018,.05)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=12, location=p+nrm*r*0.35)
    d=bpy.context.object; d.scale=(1,1,.7); d.parent=ap
    for pl in d.data.polygons: pl.use_smooth=True
    d.data.materials.append(dm_)

# ---- dried sepals (the dried flower) at the base
sepm = bpy.data.materials.new('sepal'); sepm.use_nodes=True
sbp = sepm.node_tree.nodes['Principled BSDF']; sbp.inputs['Base Color'].default_value=(.09,.05,.025,1); sbp.inputs['Roughness'].default_value=.85
for k in range(5):
    ph = 2*math.pi*k/5 + .3
    base = Vector((.10*math.cos(ph), .10*math.sin(ph), -.815))
    dv = Vector((-.45*math.cos(ph), -.45*math.sin(ph), -1)).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=.026, radius2=.004, depth=.075, location=base+dv*.035)
    sp_ = bpy.context.object; sp_.rotation_euler = dv.to_track_quat('Z','Y').to_euler(); sp_.scale=(1,.55,1); sp_.parent=ap
    for pl in sp_.data.polygons: pl.use_smooth=True
    sp_.data.materials.append(sepm)

# ---- stem
cu = bpy.data.curves.new('stem','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.036; cu.bevel_resolution=6; cu.use_fill_caps=True
sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
for pt,co in zip(sp.bezier_points,[(0,0,.52),(.03,-.02,.80),(.13,-.06,1.06)]):
    pt.co=co; pt.handle_left_type=pt.handle_right_type='AUTO'
for pt,rd in zip(sp.bezier_points,[1.0,.62,1.08]): pt.radius=rd
so = bpy.data.objects.new('stem',cu); sc.collection.objects.link(so)
sm = bpy.data.materials.new('wood'); sm.use_nodes=True
snt=sm.node_tree.nodes; sl=sm.node_tree.links
sb = snt['Principled BSDF']; sb.inputs['Roughness'].default_value=.8
stc = snt.new('ShaderNodeTexCoord'); smp = snt.new('ShaderNodeMapping'); smp.inputs['Scale'].default_value=(40,40,6)
sn = snt.new('ShaderNodeTexNoise'); sn.inputs['Scale'].default_value=3; sn.inputs['Detail'].default_value=6
sl.new(stc.outputs['Object'],smp.inputs['Vector']); sl.new(smp.outputs['Vector'],sn.inputs['Vector'])
scr = snt.new('ShaderNodeValToRGB'); scr.color_ramp.elements[0].color=(.05,.03,.015,1); scr.color_ramp.elements[1].color=(.26,.16,.075,1)
sl.new(sn.outputs['Fac'],scr.inputs['Fac']); sl.new(scr.outputs['Color'],sb.inputs['Base Color'])
sbn = snt.new('ShaderNodeBump'); sbn.inputs['Strength'].default_value=.7
sl.new(sn.outputs['Fac'],sbn.inputs['Height']); sl.new(sbn.outputs['Normal'],sb.inputs['Normal'])
so.data.materials.append(sm)
so.rotation_euler = ap.rotation_euler
# freshly broken stem tip
bpy.ops.mesh.primitive_uv_sphere_add(radius=.043, segments=20, ring_count=10, location=(.13,-.06,1.075))
tip=bpy.context.object; tip.scale=(1,1,.5); tip.parent=so
tm=bpy.data.materials.new('cut'); tm.use_nodes=True
tb=tm.node_tree.nodes['Principled BSDF']; tb.inputs['Base Color'].default_value=(.42,.30,.16,1); tb.inputs['Roughness'].default_value=.9
tip.data.materials.append(tm)

# ---- shadow-catcher floor
bpy.ops.mesh.primitive_plane_add(size=30, location=(0,0,-.79))
fl = bpy.context.object; fl.is_shadow_catcher = True; fl.visible_glossy = False

# ---- turntable: everything that should turn is parented to one empty
tt = bpy.data.objects.new('turntable', None); sc.collection.objects.link(tt)
ap.parent = tt; so.parent = tt
# ---- studio lighting: big soft key, rim, low fill
def area(name,loc,energy,size,color=(1,1,1)):
    d = bpy.data.lights.new(name,'AREA'); d.energy=energy; d.size=size; d.color=color
    o = bpy.data.objects.new(name,d); sc.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector((0,0,0))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return d
k=area('key',(-4.0,-3.2,5.2),380,3.0,(1,.97,.93)); k.shape='RECTANGLE'; k.size=2.2; k.size_y=5.5
area('strip',(4.5,-2.5,1.8),45,2.5,(1,1,1))
area('rim',(3.5,2.5,2.2),260,2.2,(.85,.92,1))
area('fill',(2.5,-4,0.3),60,3)
w = bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
w.node_tree.nodes['Background'].inputs['Color'].default_value=(.05,.05,.055,1); w.node_tree.nodes['Background'].inputs['Strength'].default_value=.25

# ---- camera (85mm look, apple placed left of frame)
cam = bpy.data.cameras.new('c'); cam.lens=85; cam.sensor_width=36
cam.dof.use_dof=True; cam.dof.aperture_fstop=9
co = bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
co.location=(0,-12.5,1.7)
co.rotation_euler=(Vector((0,0,.1))-co.location).to_track_quat('-Z','Y').to_euler()
cam.dof.focus_object=ap; cam.shift_x=.244; cam.shift_y=-.03

sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=S
sc.cycles.use_denoising = True; sc.cycles.max_bounces=6; sc.cycles.use_adaptive_sampling=True
sc.render.resolution_x=W; sc.render.resolution_y=H; sc.render.film_transparent=True
sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'
_vt=[x.identifier for x in sc.view_settings.bl_rna.properties['view_transform'].enum_items]
sc.view_settings.view_transform='Khronos PBR Neutral' if 'Khronos PBR Neutral' in _vt else ('AgX' if 'AgX' in _vt else 'Standard')
sc.render.filepath=OUT if False else os.path.join(OUTDIR,'tmp.png')
sc.render.use_overwrite = True
def render_one(path):
    sc.render.filepath = path
    try:
        bpy.ops.render.render(write_still=True)
    except RuntimeError:
        print('Denoiser not available in this Blender build, rendering without it')
        sc.cycles.use_denoising = False
        bpy.ops.render.render(write_still=True)
# ---- FIT CHECK: make sure no part of the object is ever cut by an edge of the picture
import numpy as np
MARGIN = 0.03   # keep at least 3% of the picture free on every side
def collect_points():
    tt.rotation_euler = (0,0,0); tt.location = (0,0,0); bpy.context.view_layer.update()
    deg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in bpy.data.objects:
        if o.type not in ('MESH','CURVE') or o is tt: continue
        p = o; inside = False
        while p:
            if p is tt: inside = True; break
            p = p.parent
        if not inside: continue
        ev = o.evaluated_get(deg); me = ev.to_mesh()
        if len(me.vertices) == 0:
            ev.to_mesh_clear(); continue
        arr = np.empty(len(me.vertices)*3, dtype=np.float32); me.vertices.foreach_get('co', arr)
        M = np.array(o.matrix_world)
        pts.append(arr.reshape(-1,3)[::3] @ M[:3,:3].T + M[:3,3]); ev.to_mesh_clear()
    return np.concatenate(pts)
def fit_margin(P, tilt_deg, lift):
    cam_obj = sc.camera; V = np.array(cam_obj.matrix_world.inverted())
    Pm = np.array(cam_obj.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H)); PV = Pm @ V
    worst = 1.0
    for k in range(NF):
        t = k/NF; th = 2*math.pi*t; ph = math.radians(tilt_deg)*math.sin(2*math.pi*t)
        cz, sz, cx, sx = math.cos(th), math.sin(th), math.cos(ph), math.sin(ph)
        Rz = np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]]); Rx = np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
        Q = P @ (Rx @ Rz).T; Q[:,2] += lift*math.sin(math.pi*t)**0.5
        h = np.concatenate([Q, np.ones((len(Q),1))], axis=1) @ PV.T
        u = (h[:,0]/h[:,3]+1)/2; v = (h[:,1]/h[:,3]+1)/2
        worst = min(worst, u.min(), 1-u.max(), v.min(), 1-v.max())
    return worst
_P = collect_points(); _lift, _tilt = LIFT, TILT_DEG
for _try in range(8):
    _m = fit_margin(_P, _tilt, _lift)
    print('FIT CHECK: smallest free margin %.1f%% of the picture (float %.2f, tilt %.0f)' % (_m*100, _lift, _tilt), flush=True)
    if _m >= MARGIN: break
    if _lift > 0.02: _lift *= 0.6
    else: _tilt -= 10
else:
    print('WARNING: the object is too big for the picture during the turn. Move the camera back.', flush=True)
LIFT, TILT_DEG = _lift, _tilt
print('FIT CHECK RESULT: float %.2f, tilt %.0f' % (LIFT, TILT_DEG), flush=True)

done_before = sum(1 for k in range(NF) if os.path.exists(os.path.join(OUTDIR,'frame_%04d.png'%(k+1))))
t_start = time.time(); rendered = 0
for k in range(NF):
    path = os.path.join(OUTDIR,'frame_%04d.png'%(k+1))
    if os.path.exists(path):
        continue
    t = k/NF
    tt.rotation_mode = 'ZXY'   # spin first, then tip toward / away from the camera
    tt.rotation_euler = (math.radians(TILT_DEG)*math.sin(2*math.pi*t), 0, 2*math.pi*t)
    tt.location.z = LIFT*math.sin(math.pi*t)**0.5
    render_one(path)
    rendered += 1
    el = time.time()-t_start; per = el/rendered
    left = (NF-done_before-rendered)*per
    print('FRAME %d/%d done | elapsed %.0f s | about %.0f min left' % (k+1, NF, el, left/60), flush=True)
    json.dump({'frames_done':done_before+rendered,'frames_total':NF,'elapsed_s':round(el),'eta_s':round(left)}, open(os.path.join(OUTDIR,'progress.json'),'w'))
print('ALL_FRAMES_DONE', NF)
