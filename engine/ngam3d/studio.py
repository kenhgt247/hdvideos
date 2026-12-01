"""NGAM 3D pilot: reusable Blender mesh characters, pose controls and a handoff.
Run with blender -b -t 4 -P engine/ngam3d/studio.py -- OUTDIR.
No online calls. No publication. The .blend is editable and contains the animation.
"""
import bpy, math, sys, os
from mathutils import Vector
from math import sin, cos, pi
OUT=os.path.abspath(sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'preview3d')
os.makedirs(OUT,exist_ok=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
S=bpy.context.scene
FPS=12; N=120
S.render.fps=FPS; S.frame_start=1; S.frame_end=N
S.render.engine='BLENDER_WORKBENCH'
S.render.resolution_x=540; S.render.resolution_y=960; S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.display.shading.light='STUDIO'
S.display.shading.studio_light='paint.sl'
S.display.shading.color_type='MATERIAL'
S.display.shading.show_shadows=True
S.display.shading.show_cavity=True
S.display.shading.cavity_type='BOTH'
S.display.shading.curvature_ridge_factor=1.0
S.display.shading.curvature_valley_factor=.65
S.display.shading.show_specular_highlight=True
S.display.shading.show_object_outline=False
S.display.shading.background_type='WORLD'
S.world.color=(.22,.22,.22)
S.display.render_aa='8'
def mat(name,col,rough=.6):
    m=bpy.data.materials.new(name);m.diffuse_color=(*col,1)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*col,1);b.inputs['Roughness'].default_value=rough
    return m
skin=mat('Warm skin',(.83,.49,.28)); boyskin=mat('Bin warm skin',(.96,.62,.39))
hair=mat('Chestnut hair',(.055,.025,.014)); whitehair=mat('Silver hair',(.72,.75,.71))
shirt=mat('Linen oat',(.60,.37,.19)); orange=mat('Apricot cotton',(.96,.38,.055))
pants=mat('Indigo trousers',(.12,.22,.38)); gray=mat('Charcoal trousers',(.12,.13,.14))
shoe=mat('Leather',(.16,.072,.025)); ivory=mat('Cream cotton',(.92,.86,.72))
white=mat('Eye whites',(.97,.94,.87)); iris=mat('Brown iris',(.18,.074,.028)); pupil=mat('Pupil',(.012,.009,.008))
dark=mat('Mouth and brows',(.12,.035,.025)); lip=mat('Lips',(.52,.16,.12))
blush=mat('Warm cheeks',(.87,.32,.22)); metal=mat('Glasses bronze',(.30,.18,.065))
wood=mat('Old teak',(.31,.13,.045)); wall=mat('Warm ochre plaster',(.82,.65,.37))
tile=mat('Terracotta',(.59,.26,.14)); grout=mat('Mortar',(.37,.20,.13))
green=mat('Jade leaves',(.12,.32,.14)); green2=mat('Bamboo tips',(.30,.48,.16))
ceramic=mat('Celadon ceramic',(.45,.68,.56)); cream=mat('Bowl glaze',(.93,.88,.71))
rice=mat('Rice',(.94,.91,.80)); sky=mat('Sky',(.51,.67,.67))
def bind(o,name,m,parent=None):
    o.name=name
    if m:o.data.materials.append(m)
    if parent:o.parent=parent
    return o
def smooth(o):
    if o.type=='MESH':
        for p in o.data.polygons:p.use_smooth=True
    return o
def empty(name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);S.collection.objects.link(o)
    if parent:o.parent=parent
    o.location=loc;return o
def ball(name,loc,scale,m,parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16)
    o=bind(bpy.context.object,name,m,parent);o.location=loc;o.scale=scale
    return smooth(o)
def box(name,loc,scale,m,bevel=.03,parent=None):
    bpy.ops.mesh.primitive_cube_add()
    o=bind(bpy.context.object,name,m,parent);o.location=loc;o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        mod=o.modifiers.new('Rounded edges','BEVEL');mod.width=bevel;mod.segments=3
        mod=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o
def tube(name,pts,r,m,parent=None):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=12;cu.bevel_depth=r;cu.bevel_resolution=3
    sp=cu.splines.new('BEZIER');sp.bezier_points.add(len(pts)-1)
    for b,p in zip(sp.bezier_points,pts):
        b.co=p;b.handle_left_type=b.handle_right_type='AUTO'
    o=bpy.data.objects.new(name,cu);S.collection.objects.link(o);return bind(o,name,m,parent)
def ring(name,loc,R,r,m,parent=None):
    bpy.ops.mesh.primitive_torus_add(major_segments=40,minor_segments=10,major_radius=R,minor_radius=r)
    o=bind(bpy.context.object,name,m,parent);o.location=loc;o.rotation_euler=(pi/2,0,0);return smooth(o)
def segment(name,r,m,parent):
    # Unit cylinder, oriented and scaled by the pose controls, not redrawn per frame.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12)
    o=bind(bpy.context.object,name,m,parent);return smooth(o)
def position_segment(o,a,b,r):
    a,b=Vector(a),Vector(b);v=b-a
    o.location=(a+b)/2;o.rotation_mode='QUATERNION'
    o.rotation_quaternion=Vector((0,0,1)).rotation_difference(v.normalized())
    o.scale=(r,r,v.length/2+r*.55)
def key(o,f,paths=('location','rotation_quaternion','scale')):
    for p in paths:o.keyframe_insert(data_path=p,frame=f)
def mesh_lathe(name,profile,m,parent=None,steps=48):
    verts=[(r*cos(2*pi*j/steps),r*sin(2*pi*j/steps),z) for r,z in profile for j in range(steps)]
    faces=[(i*steps+j,i*steps+(j+1)%steps,(i+1)*steps+(j+1)%steps,(i+1)*steps+j) for i in range(len(profile)-1) for j in range(steps)]
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new(name,me);S.collection.objects.link(o);bind(o,name,m,parent);return smooth(o)
def character(name,x,old):
    root=empty(name,loc=(x,0,0))
    root.rotation_euler.z=.16 if old else -.16
    sk=skin if old else boyskin;top=shirt if old else orange;tr=gray if old else pants
    hip=.73 if old else .52; shoulder=1.53 if old else 1.18; headz=1.99 if old else 1.59
    rx=.36 if old else .345;ry=.29 if old else .29;rz=.40 if old else .355
    for sign in (-1,1):
        xx=sign*(.145 if old else .12)
        ball(name+' leg',(xx,0,hip*.55),(.135 if old else .12,.14,hip*.55),tr,root)
        ball(name+' shoe',(xx,-.10,.105),(.148,.24,.105),shoe if old else ivory,root)
        if not old:
            ball('shoe sole',(xx,-.11,.057),(.15,.245,.047),orange,root)
            for a in range(2):tube('lace',[(xx-.08,-.22+a*.052,.16),(xx,-.22+a*.052,.18),(xx+.08,-.22+a*.052,.16)],.009,white,root)
    ball(name+' hips',(0,0,hip),(.31,.19,.20),tr,root)
    body=ball(name+' tailored shirt',(0,0,(hip+shoulder)/2),(.34 if old else .29,.21,(shoulder-hip)/2+.09),top,root)
    ball('neck',(0,0,shoulder+.10),(.115,.107,.17),sk,root)
    if old:
        for z in (hip+.12,hip+.26,hip+.40,hip+.54):
            ball('shirt button',(0,-.215,z),(.025,.014,.025),ivory,root)
        tube('shirt seam',[(0,-.19,hip+.06),(0,-.218,hip+.36),(0,-.18,shoulder-.03)],.012,wood,root)
        for sg in (-1,1):
            tube('collar',[(sg*.09,-.06,shoulder+.07),(sg*.17,-.18,shoulder-.02),(sg*.045,-.205,shoulder-.16)],.035,ivory,root)
        box('pocket',(.16,-.195,shoulder-.30),(.09,.025,.08),top,.014,root)
    else:
        ring('collar',(0,0,shoulder+.035),.126,.023,ivory,root).rotation_euler=(0,0,0)
        ball('shirt emblem',(.12,-.20,shoulder-.26),(.047,.015,.047),cream,root)
    hd=empty(name+' HEAD',root,(0,0,headz));hd.rotation_mode='XYZ'
    ball('face',(0,0,0),(rx,ry,rz),sk,hd)
    for sg in (-1,1):
        ball('ear',(sg*(rx-.008),-.015,-.026),(.085,.066,.11),sk,hd)
        ball('inner ear',(sg*(rx+.017),-.065,-.032),(.035,.014,.054),blush,hd)
    # Three-dimensional hair masses, not texture planes.
    if old:
        ball('silver back',(0,.105,.095),(rx*.98,.245,rz*.79),whitehair,hd)
        for sg in (-1,1):
            for k in range(5):
                q=ball('silver temple lock',(sg*(.278-.013*k),.005+.027*k,.12+.04*k),(.085,.115,.16),whitehair,hd)
                q.rotation_euler.y=sg*.3
        ball('forehead',(0,-.09,.12),(.306,.235,.255),sk,hd)
        for k in range(3):
            z=.19+.04*k;tube('forehead crease',[(-.115,-.307,z),(0,-.326,z+.012),(.115,-.307,z)],.006,lip,hd)
    else:
        ball('hair cap',(0,.055,.17),(.353,.29,.24),hair,hd)
        for i in range(5):
            q=ball('swept fringe',(-.245+.104*i,-.165,.175+.022*sin(i)),(.105,.135,.125),hair,hd)
            q.rotation_euler.y=-.35+.14*i
        q=ball('little cowlick',(.045,.025,.385),(.09,.085,.13),hair,hd);q.rotation_euler.y=-.45
        for sg in (-1,1):ball('sideburn',(sg*.29,-.03,.075),(.06,.105,.135),hair,hd)
    eyes=[]; brows=[]
    for sg in (-1,1):
        x0=sg*.132;z=.035 if old else .015
        eye=ball('eyeball',(x0,-.268,z),(.098,.052,.094 if old else .106),white,hd)
        ir=ball('iris',(x0,-.316,z),(.051,.021,.059 if old else .068),iris,hd)
        pu=ball('pupil',(x0,-.333,z),(.027,.012,.035),pupil,hd)
        gl=ball('eye catchlight',(x0-.014,-.342,z+.024),(.013,.006,.015),white,hd)
        eyes.append((eye,ir,pu,gl))
        brow=tube('eyebrow',[(x0-.075,-.293,z+.123),(x0,-.326,z+.144),(x0+.073,-.293,z+.128)],.022 if old else .024,whitehair if old else hair,hd)
        brows.append(brow)
        ball('cheek',(sg*.228,-.218,-.092),(.071,.023,.035),blush,hd)
        if old:
            ring('round eyeglasses',(x0,-.355,z),.111,.012,metal,hd)
            tube('glasses arm',[(sg*.244,-.35,z),(sg*.34,-.16,z),(sg*.35,.0,z)],.011,metal,hd)
    if old:tube('glasses bridge',[(-.025,-.355,.048),(0,-.367,.065),(.025,-.355,.048)],.011,metal,hd)
    ball('nose',(0,-.305,-.053),(.062 if old else .048,.069,.061),sk,hd)
    mouth=ball('mouth',(0,-.295,-.171 if old else -.142),(.077,.017,.021),dark,hd)
    tooth=ball('teeth',(0,-.312,-.164 if old else -.135),(.048,.006,.009),ivory,hd)
    if old:
        for sg in (-1,1):
            q=ball('moustache',(sg*.054,-.315,-.128),(.076,.022,.029),whitehair,hd);q.rotation_euler.y=sg*.18
    # Arm rig: shoulder/elbow/wrist controls and continuous overlapping meshes.
    arms={}
    for sg in (-1,1):
        arm=empty(name+(' right' if sg>0 else ' left')+' arm',root)
        u=segment('upper sleeve',.085,top,arm);v=segment('forearm',.071,top if old else sk,arm)
        e=ball('elbow',(0,0,0),(.084,.084,.084),top if old else sk,arm)
        cuff=ball('cuff',(0,0,0),(.077,.077,.06),top,arm) if old else None
        hand=empty('hand control',arm)
        ball('palm',(0,0,0),(.10,.071,.046),sk,hand)
        for k in range(4):
            ball('finger',(-.075+k*.047,-.045,-.004),(.026,.054,.025),sk,hand)
        ball('thumb',(sg*.083,.017,.026),(.035,.057,.027),sk,hand)
        arms[sg]=(u,v,e,cuff,hand,Vector((sg*(.28 if old else .24),0,shoulder-.04)))
    return dict(root=root,head=hd,eyes=eyes,mouth=mouth,tooth=tooth,arms=arms,old=old)
def pose_arm(c,sg,target,f):
    u,v,e,cuff,hand,shoulder=c['arms'][sg]
    bpy.context.view_layer.update()
    target=c['root'].matrix_world.inverted()@Vector(target)
    wrist=target+Vector((sg*.025,.052,.016))
    elbow=(shoulder+wrist)/2+Vector((sg*.085,.065,-.055))
    r=.093 if c['old'] else .078
    position_segment(u,shoulder,elbow,r);position_segment(v,elbow,wrist,r*.82)
    e.location=elbow
    if cuff:cuff.location=wrist;cuff.rotation_mode='QUATERNION';cuff.rotation_quaternion=v.rotation_quaternion;key(cuff,f)
    hand.location=target;hand.rotation_euler=(0,0,-sg*.10)
    key(u,f);key(v,f);key(e,f,('location',));key(hand,f,('location','rotation_euler'))
old=character('ONG TU',-.77,True);boy=character('BIN',.78,False)
# Cane stays in the free hand, anchored on the ground.
tube('walking cane',[(-1.19,-.32,.05),(-1.19,-.32,.85),(-1.19,-.32,1.03),(-1.12,-.34,1.09),(-1.06,-.34,1.03)],.027,wood)
# Courtyard / traditional house, composed for a portrait camera.
box('courtyard',(0,1,-.11),(4,5,.10),grout,0)
for i in range(-7,8):
    for j in range(-5,8):
        box('clay tile',(i*.53,j*.53,-.012),(.258,.258,.025),tile,.012)
box('house wall',(0,2.0,1.50),(3.2,.16,1.5),wall,.05)
box('door frame',(0,1.78,1.40),(.72,.08,1.36),wood,.04)
for sg in (-1,1):
    box('door panel',(sg*.33,1.68,1.39),(.31,.07,1.25),shirt,.03)
    for z in (.56,1.43,2.22):box('raised panel',(sg*.33,1.59,z),(.22,.035,.32),wood,.026)
    ball('door knob',(sg*.055,1.53,1.32),(.035,.035,.035),metal)
for x in (-1.68,1.68):
    box('window frame',(x,1.75,1.57),(.48,.07,.55),wood,.04)
    box('window interior',(x,1.66,1.57),(.40,.03,.46),green,.02)
    for k in range(-2,3):box('window bar',(x+k*.15,1.59,1.57),(.026,.04,.46),shirt,.008)
box('roof beam',(0,1.45,2.95),(3.4,.38,.12),wood,.04)
for i in range(-12,13):
    o=box('roof tile',(i*.28,1.46,3.06),(.142,.62,.10),tile,.04);o.rotation_euler.x=.20
for x in (-1.55,1.58):
    pot=mesh_lathe('garden pot',[(.17,0),(.22,.11),(.25,.32),(.27,.35),(.23,.37),(.20,.33),(.15,.06)],tile)
    pot.location=(x,.55,0)
    for j in range(7):
        a=2*pi*j/7
        tube('leaf',[(x,.55,.31),(x+.18*cos(a),.55+.18*sin(a),.60),(x+.36*cos(a),.55+.36*sin(a),.87+.09*sin(j))],.034,green if j%2 else green2)
# Bowl is an independent asset. The underside remains on the supporting palms.
bowl=empty('CELADON BOWL - prop')
mesh_lathe('ceramic bowl',[(0,0),(.10,0),(.13,.045),(.19,.11),(.215,.19),(.21,.205),(.19,.20),(.17,.12),(.095,.045),(0,.045)],cream,bowl)
mesh_lathe('jade band',[(.144,.063),(.157,.079),(.16,.085)],ceramic,bowl)
ball('rice mound',(0,0,.15),(.175,.175,.065),rice,bowl)
# A subtle visible repair line, rather than geometry that may break the rim.
tube('bowl repair mark',[(.04,-.205,.19),(.055,-.184,.14),(.033,-.154,.075)],.008,wood,bowl)
def smoothstep(v):
    v=max(0,min(1,v));return v*v*(3-2*v)
def lerp(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
# 10 second blocking: question, reveal/transfer, quiet shared reaction.
for f in range(1,N+1):
    t=(f-1)/FPS
    k=smoothstep((t-3.0)/1.15)
    k2=smoothstep((t-4.55)/1.2)
    bp=lerp((-.42,-.36,1.22),(.02,-.44,1.20),k) if t<4.55 else lerp((.02,-.44,1.20),(.48,-.38,1.06),k2)
    bowl.location=bp;key(bowl,f,('location',))
    op=(bp[0]-.10,bp[1],bp[2]-.03)
    yp=(bp[0]+.10,bp[1],bp[2]-.03)
    if t<4.15:yp=lerp((.52,-.22,.75),(.12,-.44,1.17),smoothstep((t-2.7)/1.45))
    if t>4.55:op=lerp((-.08,-.44,1.17),(-.49,-.19,.96),smoothstep((t-4.55)/1.2))
    pose_arm(old,1,op,f);pose_arm(old,-1,(-1.19,-.32,1.03),f)
    pose_arm(boy,-1,yp,f);pose_arm(boy,1,(1.05,-.16,.73),f)
    for c in (old,boy):
        talking=(.4<t<2.5 and not c['old']) or (3.05<t<5.65 and c['old']) or (6.65<t<9.35 and c['old'])
        nod=.032*sin(t*3) if talking else .023*sin(t*2)
        c['head'].rotation_euler=(.045+nod,0, (.13 if c['old'] else -.13)+.02*sin(t*2))
        key(c['head'],f,('rotation_euler',))
        amp=.018+.035*abs(sin(t*16)) if talking else .015
        c['mouth'].scale.z=amp;c['tooth'].scale.z=.009 if talking else .003
        key(c['mouth'],f,('scale',));key(c['tooth'],f,('scale',))
        blink=min(abs(t-b) for b in ([1.7,4.1,7.5] if c['old'] else [2.5,5.6,8.1]))<.10
        for eye,ir,pu,gl in c['eyes']:
            for o,z in ((eye,.094 if c['old'] else .106),(ir,.059 if c['old'] else .068),(pu,.035),(gl,.015)):
                o.scale.z=z*(.07 if blink else 1);key(o,f,('scale',))
# Composition: slow camera push, not a flat fixed shot.
bpy.ops.object.camera_add(location=(0,-9,3.22));cam=bpy.context.object;S.camera=cam
cam.data.type='ORTHO';cam.data.ortho_scale=4.15
for f,zoom,tx,tz in [(1,4.15,0,1.49),(36,4.15,0,1.49),(66,3.80,0,1.45),(N,4.04,0,1.48)]:
    cam.location=(tx,-9,3.22)
    cam.rotation_euler=(Vector((tx,0,tz))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=zoom
    key(cam,f,('location','rotation_euler'));cam.data.keyframe_insert(data_path='ortho_scale',frame=f)
S.frame_set(1)
S.render.filepath=os.path.join(OUT,'frames','frame_')
os.makedirs(os.path.join(OUT,'frames'),exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'ngam3d_studio.blend'))
bpy.ops.render.render(animation=True)
