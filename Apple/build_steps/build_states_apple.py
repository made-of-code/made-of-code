"""
Made of Code - build steps of the apple (Blender)

Renders one picture for every small step in plan.json (see make_plan.py), so the left side of the video
can keep changing: points appear, lines join them, the ball turns into an apple, the stem grows, the
colour sweeps in, the lights come on, the shine arrives. Every picture uses the same camera, so each step
lines up exactly with the finished apple.

usage:  blender -b -P build_states_apple.py -- WIDTH HEIGHT SAMPLES plan.json OUTPUT_FOLDER
If it stops, run the same line again: finished steps are skipped.
"""
import bpy, bmesh, math, sys, os, json, time, random
from mathutils import Vector, Matrix

W, H, S_FULL = int(sys.argv[-5]), int(sys.argv[-4]), int(sys.argv[-3])
PLAN, OUTDIR = sys.argv[-2], sys.argv[-1]
os.makedirs(OUTDIR, exist_ok=True)


def build_and_render(P, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    mode = P['mode']
    rot = (math.radians(6), 0, math.radians(20))

    # ---------------- body: sphere that morphs into the apple ----------------
    fac = P.get('facets', 0)
    FACET_SEGS = {4: (10, 6), 3: (16, 10), 2: (24, 14), 1: (40, 24)}
    flat = mode == 'solid' and fac > 0.05
    segs = FACET_SEGS[max(1, min(4, int(round(fac * 4))))] if flat else ((128, 96) if mode == 'solid' else (40, 24))
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segs[0], v_segments=segs[1], radius=1.0)
    sh, dt, db, rd = P['sh'], P['dt'], P['db'], P['rd']
    for v in bm.verts:
        x, y, z = v.co
        th = math.acos(max(-1, min(1, z))); ph = math.atan2(y, x)
        rho = math.sin(th) * (1 + 0.11 * math.cos(th) * sh) * (0.97 + 0.03 * sh)
        rho *= 1 + (0.018 * math.cos(5 * ph + 0.6) * math.sin(th) + 0.012 * math.cos(3 * ph)) * rd
        zz = math.cos(th) * (0.97 - 0.02 * sh)
        zz -= 0.34 * math.exp(-(th / 0.38) ** 2) * dt
        zz += 0.13 * math.exp(-((math.pi - th) / 0.40) ** 2) * db
        zz += 0.015 * math.cos(2 * ph) * math.cos(th) * rd
        v.co = Vector((rho * math.cos(ph), rho * math.sin(ph), zz))

    dots_pts = []
    if mode in ('points', 'wire'):                              # keep the vertex positions for the glowing dots
        dots_pts = [v.co.copy() for v in bm.verts]
    if mode == 'wire':                                          # only a part of the net, sweeping around the ball
        faces = sorted(bm.faces, key=lambda f: math.atan2(f.calc_center_median().y, f.calc_center_median().x))
        keep = int(len(faces) * P['wire'])
        bmesh.ops.delete(bm, geom=faces[keep:], context='FACES')
    me = bpy.data.meshes.new('apple'); bm.to_mesh(me); bm.free()
    ap = bpy.data.objects.new('apple', me); sc.collection.objects.link(ap)
    for p in me.polygons: p.use_smooth = (mode == 'solid' and not flat)
    if mode == 'solid' and not flat: ap.modifiers.new('s', 'SUBSURF').levels = 1
    ap.rotation_euler = rot

    def emissive(name, rgb, strength):
        mt_ = bpy.data.materials.new(name); mt_.use_nodes = True
        b_ = mt_.node_tree.nodes['Principled BSDF']; b_.inputs['Base Color'].default_value = (*rgb, 1)
        b_.inputs['Emission Color'].default_value = (*rgb, 1); b_.inputs['Emission Strength'].default_value = strength
        return mt_

    if mode == 'points' or mode == 'wire':                      # glowing points
        order = list(range(len(dots_pts))); random.Random(3).shuffle(order)
        count = len(order) if mode == 'wire' else max(5, int(len(order) * P['dots']))
        dbm = bmesh.new()
        for i in order[:count]:
            bmesh.ops.create_icosphere(dbm, subdivisions=1, radius=.016, matrix=Matrix.Translation(dots_pts[i] * 0.97))
        dme = bpy.data.meshes.new('dots'); dbm.to_mesh(dme); dbm.free()
        dots = bpy.data.objects.new('dots', dme); sc.collection.objects.link(dots); dots.rotation_euler = rot
        dots.data.materials.append(emissive('dotmat', (.85, .93, 1.0), 2.5))
    if mode == 'points':
        ap.hide_render = True
    elif mode == 'wire':
        ap.data.materials.append(emissive('wire', (.3, .75, 1.0), 1.6))
        w_ = ap.modifiers.new('wf', 'WIREFRAME'); w_.thickness = .008; w_.use_replace = True

    # ---------------- skin shader (colour sweeps in from clay grey) ----------------
    if mode == 'solid':
        m = bpy.data.materials.new('skin'); m.use_nodes = True
        n = m.node_tree.nodes; l = m.node_tree.links; n.clear()
        out_n = n.new('ShaderNodeOutputMaterial'); bs = n.new('ShaderNodeBsdfPrincipled')
        tc = n.new('ShaderNodeTexCoord')
        mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (9, 9, 0.45)
        nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.6; nz.inputs['Detail'].default_value = 2; nz.inputs['Roughness'].default_value = .4
        l.new(tc.outputs['Object'], mp.inputs['Vector']); l.new(mp.outputs['Vector'], nz.inputs['Vector'])
        sep = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Object'], sep.inputs['Vector'])
        zr = n.new('ShaderNodeMapRange'); zr.inputs['From Min'].default_value = -.8; zr.inputs['From Max'].default_value = .8
        l.new(sep.outputs['Z'], zr.inputs['Value'])
        mix1 = n.new('ShaderNodeMath'); mix1.operation = 'ADD'
        ab = n.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'
        cen = n.new('ShaderNodeMath'); cen.operation = 'SUBTRACT'; cen.inputs[1].default_value = .5
        l.new(zr.outputs['Result'], cen.inputs[0]); l.new(cen.outputs['Value'], ab.inputs[0])
        yel = n.new('ShaderNodeMapRange'); yel.inputs['From Min'].default_value = .44; yel.inputs['From Max'].default_value = .50
        yel.inputs['To Min'].default_value = 0; yel.inputs['To Max'].default_value = .35
        l.new(ab.outputs['Value'], yel.inputs['Value'])
        nzs = n.new('ShaderNodeMath'); nzs.operation = 'MULTIPLY'; nzs.inputs[1].default_value = .55 * P['streak']
        l.new(nz.outputs['Fac'], nzs.inputs[0])
        l.new(yel.outputs['Result'], mix1.inputs[0]); l.new(nzs.outputs['Value'], mix1.inputs[1])
        cr = n.new('ShaderNodeValToRGB')
        cr.color_ramp.elements[0].position = .05; cr.color_ramp.elements[0].color = (.09, .002, .005, 1)
        cr.color_ramp.elements[1].position = .88; cr.color_ramp.elements[1].color = (.56, .20, .035, 1)
        e = cr.color_ramp.elements.new(.30); e.color = (.34, .008, .014, 1)
        e2 = cr.color_ramp.elements.new(.52); e2.color = (.50, .022, .024, 1)
        l.new(mix1.outputs['Value'], cr.inputs['Fac'])
        vo = n.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 34; l.new(tc.outputs['Object'], vo.inputs['Vector'])
        dot = n.new('ShaderNodeMapRange'); dot.inputs['From Min'].default_value = .07; dot.inputs['From Max'].default_value = .19
        dot.inputs['To Min'].default_value = 1; dot.inputs['To Max'].default_value = 0
        l.new(vo.outputs['Distance'], dot.inputs['Value'])
        nv = n.new('ShaderNodeTexNoise'); nv.inputs['Scale'].default_value = 5; l.new(tc.outputs['Object'], nv.inputs['Vector'])
        vr = n.new('ShaderNodeMapRange'); vr.inputs['From Min'].default_value = .35; vr.inputs['From Max'].default_value = .65
        vr.inputs['To Min'].default_value = .15; vr.inputs['To Max'].default_value = 1
        l.new(nv.outputs['Fac'], vr.inputs['Value'])
        dm = n.new('ShaderNodeMath'); dm.operation = 'MULTIPLY'; l.new(dot.outputs['Result'], dm.inputs[0]); l.new(vr.outputs['Result'], dm.inputs[1])
        dm2 = n.new('ShaderNodeMath'); dm2.operation = 'MULTIPLY'; dm2.inputs[1].default_value = .42 * P['spots']; l.new(dm.outputs['Value'], dm2.inputs[0])
        mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[7].default_value = (.82, .62, .48, 1)
        l.new(dm2.outputs['Value'], mx.inputs[0]); l.new(cr.outputs['Color'], mx.inputs[6])
        vm = n.new('ShaderNodeVectorMath'); vm.operation = 'MULTIPLY'; vm.inputs[1].default_value = (1, 1, 0); l.new(tc.outputs['Object'], vm.inputs[0])
        vl = n.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; l.new(vm.outputs['Vector'], vl.inputs[0])
        zp = n.new('ShaderNodeMath'); zp.operation = 'GREATER_THAN'; zp.inputs[1].default_value = 0; l.new(sep.outputs['Z'], zp.inputs[0])
        zn = n.new('ShaderNodeMath'); zn.operation = 'LESS_THAN'; zn.inputs[1].default_value = 0; l.new(sep.outputs['Z'], zn.inputs[0])
        rt = n.new('ShaderNodeMapRange'); rt.inputs['From Min'].default_value = .32; rt.inputs['From Max'].default_value = .10
        rt.inputs['To Min'].default_value = 0; rt.inputs['To Max'].default_value = .75; l.new(vl.outputs['Value'], rt.inputs['Value'])
        rb = n.new('ShaderNodeMapRange'); rb.inputs['From Min'].default_value = .24; rb.inputs['From Max'].default_value = .07
        rb.inputs['To Min'].default_value = 0; rb.inputs['To Max'].default_value = .95; l.new(vl.outputs['Value'], rb.inputs['Value'])
        ft = n.new('ShaderNodeMath'); ft.operation = 'MULTIPLY'; l.new(rt.outputs['Result'], ft.inputs[0]); l.new(zp.outputs['Value'], ft.inputs[1])
        fb = n.new('ShaderNodeMath'); fb.operation = 'MULTIPLY'; l.new(rb.outputs['Result'], fb.inputs[0]); l.new(zn.outputs['Value'], fb.inputs[1])
        mb = n.new('ShaderNodeMix'); mb.data_type = 'RGBA'; mb.inputs[7].default_value = (.13, .06, .03, 1); l.new(fb.outputs['Value'], mb.inputs[0]); l.new(mx.outputs[2], mb.inputs[6])
        mt = n.new('ShaderNodeMix'); mt.data_type = 'RGBA'; mt.inputs[7].default_value = (.20, .10, .04, 1); l.new(ft.outputs['Value'], mt.inputs[0]); l.new(mb.outputs[2], mt.inputs[6])
        # colour sweeps in from the bottom: grey clay -> skin
        zv = n.new('ShaderNodeMapRange'); zv.inputs['From Min'].default_value = -.9; zv.inputs['From Max'].default_value = .9
        l.new(sep.outputs['Z'], zv.inputs['Value'])
        dd = n.new('ShaderNodeMath'); dd.operation = 'SUBTRACT'; dd.inputs[0].default_value = -0.15 + 1.3 * P['col']; l.new(zv.outputs['Result'], dd.inputs[1])
        ff_ = n.new('ShaderNodeMapRange'); ff_.inputs['From Min'].default_value = -.0833; ff_.inputs['From Max'].default_value = .0833
        ff_.inputs['To Min'].default_value = 0; ff_.inputs['To Max'].default_value = 1; l.new(dd.outputs['Value'], ff_.inputs['Value'])
        sw = n.new('ShaderNodeMix'); sw.data_type = 'RGBA'; sw.inputs[6].default_value = (.62, .62, .65, 1)
        l.new(ff_.outputs['Result'], sw.inputs[0]); l.new(mt.outputs[2], sw.inputs[7])
        l.new(sw.outputs[2], bs.inputs['Base Color'])
        # shine and glow arrive step by step
        rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = .18; rr.inputs['To Max'].default_value = .34; l.new(nz.outputs['Fac'], rr.inputs['Value'])
        if P['coat'] >= 0.999:
            l.new(rr.outputs['Result'], bs.inputs['Roughness'])
        else:
            bs.inputs['Roughness'].default_value = .85 if P['col'] < .05 else (.62 - .36 * P['coat'])
        bs.inputs['Subsurface Weight'].default_value = .18 * P['sss']
        bs.inputs['Subsurface Radius'].default_value = (.9, .15, .08); bs.inputs['Subsurface Scale'].default_value = .06
        bs.inputs['Coat Weight'].default_value = .6 * P['coat']; bs.inputs['Coat Roughness'].default_value = .06
        bs.inputs['Specular IOR Level'].default_value = .25 + .35 * P['coat']
        bn = n.new('ShaderNodeBump'); bn.inputs['Strength'].default_value = .08 * P['col']
        nz2 = n.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 260; nz2.inputs['Detail'].default_value = 3; l.new(tc.outputs['Object'], nz2.inputs['Vector'])
        l.new(nz2.outputs['Fac'], bn.inputs['Height']); l.new(bn.outputs['Normal'], bs.inputs['Normal'])
        l.new(bs.outputs['BSDF'], out_n.inputs['Surface'])
        ap.data.materials.append(m)

        # ---------------- dried flower (base), stem and its tip ----------------
        sepm = bpy.data.materials.new('sepal'); sepm.use_nodes = True
        sbp = sepm.node_tree.nodes['Principled BSDF']; sbp.inputs['Base Color'].default_value = (.09, .05, .025, 1); sbp.inputs['Roughness'].default_value = .85
        for k in range(5):
            ph = 2 * math.pi * k / 5 + .3
            base = Vector((.10 * math.cos(ph), .10 * math.sin(ph), -.815))
            dv = Vector((-.45 * math.cos(ph), -.45 * math.sin(ph), -1)).normalized()
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=.026, radius2=.004, depth=.075, location=base + dv * .035)
            sp_ = bpy.context.object; sp_.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler(); sp_.scale = (1, .55, 1); sp_.parent = ap
            for pl in sp_.data.polygons: pl.use_smooth = True
            sp_.data.materials.append(sepm)
            if not P['sepals']: sp_.hide_render = True
        if P['stem'] > 0.01:
            cu = bpy.data.curves.new('stem', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .036; cu.bevel_resolution = 6; cu.use_fill_caps = True
            sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
            for pt, co in zip(sp.bezier_points, [(0, 0, .52), (.03, -.02, .80), (.13, -.06, 1.06)]):
                pt.co = co; pt.handle_left_type = pt.handle_right_type = 'AUTO'
            for pt, rd_ in zip(sp.bezier_points, [1.0, .62, 1.08]): pt.radius = rd_
            cu.bevel_factor_end = min(1.0, max(0.02, P['stem']))
            so = bpy.data.objects.new('stem', cu); sc.collection.objects.link(so)
            sm = bpy.data.materials.new('wood'); sm.use_nodes = True
            snt = sm.node_tree.nodes; sl = sm.node_tree.links
            sb = snt['Principled BSDF']; sb.inputs['Roughness'].default_value = .8
            stc = snt.new('ShaderNodeTexCoord'); smp = snt.new('ShaderNodeMapping'); smp.inputs['Scale'].default_value = (40, 40, 6)
            sn = snt.new('ShaderNodeTexNoise'); sn.inputs['Scale'].default_value = 3; sn.inputs['Detail'].default_value = 6
            sl.new(stc.outputs['Object'], smp.inputs['Vector']); sl.new(smp.outputs['Vector'], sn.inputs['Vector'])
            scr = snt.new('ShaderNodeValToRGB'); scr.color_ramp.elements[0].color = (.05, .03, .015, 1); scr.color_ramp.elements[1].color = (.26, .16, .075, 1)
            sl.new(sn.outputs['Fac'], scr.inputs['Fac']); sl.new(scr.outputs['Color'], sb.inputs['Base Color'])
            sbn = snt.new('ShaderNodeBump'); sbn.inputs['Strength'].default_value = .7
            sl.new(sn.outputs['Fac'], sbn.inputs['Height']); sl.new(sbn.outputs['Normal'], sb.inputs['Normal'])
            so.data.materials.append(sm); so.rotation_euler = rot
            if P['stem'] >= 0.99:                                # freshly broken stem tip
                bpy.ops.mesh.primitive_uv_sphere_add(radius=.043, segments=20, ring_count=10, location=(.13, -.06, 1.075))
                tip = bpy.context.object; tip.scale = (1, 1, .5); tip.parent = so
                tm = bpy.data.materials.new('cut'); tm.use_nodes = True
                tb = tm.node_tree.nodes['Principled BSDF']; tb.inputs['Base Color'].default_value = (.42, .30, .16, 1); tb.inputs['Roughness'].default_value = .9
                tip.data.materials.append(tm)

    # ---------------- floor shadow and lights ----------------
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -.79))
    fl = bpy.context.object; fl.is_shadow_catcher = True; fl.visible_glossy = False
    if P['shadow'] <= 0: fl.hide_render = True

    def area(name, loc, energy, size, color=(1, 1, 1)):
        d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.size = size; d.color = color
        o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
        o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        return d
    key_z = 5.2 + 3.6 * (1 - P['shadow']) if P['shadow'] > 0 else 5.2
    k = area('key', (-4.0, -3.2, key_z), 380 * P['key'], 3.0, (1, .97, .93)); k.shape = 'RECTANGLE'; k.size = 2.2; k.size_y = 5.5
    if P['rim'] > 0:
        area('strip', (4.5, -2.5, 1.8), 45 * P['rim'], 2.5)
        area('rim', (3.5, 2.5, 2.2), 260 * P['rim'], 2.2, (.85, .92, 1))
    if P['fill'] > 0:
        area('fill', (2.5, -4, 0.3), 60 * P['fill'], 3)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (.05, .05, .055, 1)
    ramp = max(0.0, min(1.0, (P['key'] - .4) / .6))
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = .7 - .45 * ramp

    # ---------------- camera: the same for every step ----------------
    cam = bpy.data.cameras.new('c'); cam.lens = 85; cam.sensor_width = 36
    cam.dof.use_dof = True; cam.dof.aperture_fstop = 9 + (1 - P['dof']) * 23
    co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    co.location = (0, -12.5, 1.7)
    co.rotation_euler = (Vector((0, 0, .1)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    cam.dof.focus_object = ap; cam.shift_x = .244; cam.shift_y = -.03

    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
    sc.cycles.samples = S_FULL if (P['key'] >= .8 or P['coat'] > 0) else max(16, S_FULL // 2)
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x = W; sc.render.resolution_y = H; sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    vt = [x.identifier for x in sc.view_settings.bl_rna.properties['view_transform'].enum_items]
    sc.view_settings.view_transform = 'Khronos PBR Neutral' if 'Khronos PBR Neutral' in vt else ('AgX' if 'AgX' in vt else 'Standard')
    sc.render.filepath = out
    try:
        bpy.ops.render.render(write_still=True)
    except RuntimeError:
        sc.cycles.use_denoising = False
        bpy.ops.render.render(write_still=True)


plan = json.load(open(PLAN))['states']
t0 = time.time(); done = 0
for i, st in enumerate(plan, 1):
    out = os.path.join(OUTDIR, 'state_%03d_%s.png' % (i, st['name']))
    if os.path.exists(out): continue
    build_and_render(st['P'], out); done += 1
    el = time.time() - t0
    left = (len(plan) - i) * el / done
    print('STATE %d/%d done (%s) | elapsed %.0f s | about %.0f min left' % (i, len(plan), st['name'], el, left / 60), flush=True)
    json.dump({'states_done': i, 'states_total': len(plan), 'eta_s': round(left)}, open(os.path.join(OUTDIR, 'progress.json'), 'w'))
json.dump([os.path.basename(os.path.join(OUTDIR, 'state_%03d_%s.png' % (i, st['name']))) for i, st in enumerate(plan, 1)], open(os.path.join(OUTDIR, 'states.json'), 'w'))
print('ALL_STATES_DONE', len(plan))
