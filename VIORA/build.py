import bpy as b, math, os,json
from math import sin,cos,pi,radians
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.fps=24
mats={}
for name,h in zip('snow pearl iris blue sky graphite steel skin ink navy sea glow peach mouth pink gold mint'.split(),'eeeaff d3ccfc 9874ed 798cf6 63caff 474269 8582ac ffd5c7 20142c 28246b 39baff a0ffff ff9da9 640e29 ff5372 ffbb44 62e9c6'.split()):
 m=mats[name]=b.data.materials.new(name);m.use_nodes=True
 c=tuple((i/255)**2.2 for i in bytes.fromhex(h))+(1,)
 p=m.node_tree.nodes.get('Principled BSDF').inputs
 m.diffuse_color=p['Base Color'].default_value=c;p['Roughness'].default_value=.27
 if name in ('glow','sky','snow','skin','pearl','blue','iris','sea','peach'):
  p['Emission Color'].default_value=c;p['Emission Strength'].default_value=1.4 if name=='glow' else .16
bones={};parts=[];props={}
def bone(n,q,parent=None):
 bones[n]=(q,parent);return n
bone('Base',(0,0,15));bone('Body',(0,0,16),'Base');bone('Head',(0,0,44),'Body')
def mesh(n,mat,v,f,parent):
 d=b.data.meshes.new(n);d.from_pydata(v,[],f);d.materials.append(mats[mat]);d.update()
 o=b.data.objects.new(n,d);s.collection.objects.link(o)
 for a in d.polygons:a.use_smooth=True
 parts.append((o,parent));return o
def sp(x,e):return math.copysign(abs(x)**e,x)
def egg(n,mat,q,r,parent='Body',e=1,N=16):
 v=[];f=[]
 for j in range(N//2+1):
  a=pi*(j*2/N-.5)
  for i in range(N):
   t=i*2*pi/N
   v.append(tuple(k*w for k,w in zip(r,(sp(cos(a)*cos(t),e),sp(cos(a)*sin(t),e),sp(sin(a),e)))))
   if j:
    u=j*N+i;l=j*N+(i+1)%N;f.append((u-N,l-N,l,u))
 o=mesh(n,mat,v,f,parent);o.location=q;return o
def H(n,m,q,r,e=1,N=32):return egg(n,m,q,r,'Head',e,N)
H('Helmet','iris',(0,0,72),(29,24,28),.88,64)
H('Crown','pearl',(0,0,93),(14,17,7.3),.64)
H('Top inset','blue',(0,-9,99),(7,5,1.4),.5)
H('Seal','graphite',(0,-14,70),(24,11,19.8),.84,64)
H('Porcelain','skin',(0,-15,70),(23.5,11,19.2),.84,64)
H('Nose','skin',(0,-26,65),(1.4,.8,1))
egg('Neck','graphite',(0,0,44),(9,9,3))
egg('Chassis','snow',(0,0,28),(16,13,16),'Body',.78,40)
egg('Bib','blue',(0,-8,38),(11,5,6),e=.65)
egg('Display','navy',(0,-13,38),(4,.6,1.8),e=.4)
egg('Hatch','steel',(0,-12,24),(7,1.5,5),e=.55)
egg('Slot','graphite',(0,-13.5,26),(3,.3,.55),e=.45)
for x in [-2,0,2]:
 egg('Status','glow',(x,-13.65,38),(.42,.2,1 if x==0 else .55))
 egg('Battery','glow',(x,12.8,30),(.6,.5,.6))
for d,L in [(-1,'R'),(1,'L')]:
 def P(n,m,x,y,z,a,c,h,parent,e=1):return egg(n,m,(x*d,y,z),(a,c,h),parent,e,24)
 for x,m,r in [(28,'blue',11),(30,'iris',10),(32,'sky',8),(33,'glow',6),(33.6,'blue',5)]:
  P('Ear',m,x,0,71,1.9,r,r,'Head',.8)
 P('Blush','peach',15,-23.65,62,3,.42,1.25,'Head')
 for x,z,y in [(10,36,-11),(9,24,-11.6),(10,35,11)]:P('Bolt','steel',x,y,z,.6,.6,.6,'Body')
 A=bone('Arm'+L,(15*d,0,39),'Body');F=bone('Fore'+L,(20*d,0,29),A);W=bone('Hand'+L,(23*d,-2,20),F)
 bone('Grip'+L,(23*d,-3,16),W)
 P('Shoulder','graphite',15,0,39,4,4,4,A)
 P('Pauldron','iris',17.4,0,35,4.5,5,6,A,.8).rotation_euler.y=-d*.45
 P('Elbow','graphite',20,0,29,3.8,4,4,F)
 P('Gauntlet','pearl',21.8,-1,24.7,5,5,5.8,F,.75).rotation_euler.y=-d*.32
 P('Pad','sky',25,-2,25,2,4,4,F)
 P('Palm','graphite',23,-2,19,3,3,3,W)
 P('Thumb','steel',20,-3,17,1.25,1.4,2.6,W).rotation_euler.y=d*.55
 for i in range(3):
  J=bone('Digit'+L+str(i),(24*d,i*1.7-4,18),W)
  P('Finger','steel',24,i*1.7-4,16,1,1,2.6,J)
  P('Tip','graphite',23.4,i*1.7-4,14.2,1,1,1.5,J).rotation_euler.y=d*.6
 T=bone('Hip'+L,(9*d,0,15),'Base');K=bone('Knee'+L,(10*d,0,10),T);B=bone('Boot'+L,(11*d,0,5),K)
 P('Thigh','graphite',9,0,14,5.8,6,5,T)
 P('Shin','pearl',10,0,9,6.4,6.5,5,K,.75)
 P('Toe','blue',11,-2,4,7.4,9,4,B,.75)
 P('Sole','graphite',11,-2,1,7.6,9.2,1,B,.48)
faces='Neutral Happy Curious Thinking Confused Excited Sleepy Concerned Surprised Sad Proud Wink'.split()
def face(i):
 blink=i==12
 if blink:i=0
 start=len(parts)
 for d in [-1,1]:
  closed=blink or i in [1,6,10] or (i==11 and d==1)
  k=.004 if closed else 1
  x=11*d;y=-24.85
  for name,m,r,off,z in [('Liner','ink',6.7,0,71),('White','snow',6.35,.35,70.6),('Iris','sea',5.7,.75,70.7),('Depth','navy',5,1,71.3),('Pupil','ink',4.2,1.35,71.6),('Spark','snow',1.25,2.3,74),('Glimmer','glow',.55,2.4,68)]:
   H(name,m,(x+(-2 if name=='Spark' else 0),y-off,z),(r*k,(1.65 if name=='Liner' else 1.25)*k,r*k),1,24)
  for j in range(2):H('Stars','gold',(x,-29,71),((3 if j else .8),.4,(.8 if j else 3)) if i==5 else (.001,)*3)
  for j in range(11):
   t=j/5-1
   H('Lid','ink',(x+t*5,y,71+(1-t*t)*(-2 if blink or i==6 else 2)),(1,.7,.56) if closed else (.001,)*3,1,8)
   H('Brow','ink',(x+t*3.2,-23.8,82+.5*(1-t*t)+t*d*([0,0,.7,1,1,0,0,-1,0,-1,0,0][i])+(d if i in (2,3) else 0)),(.82,.75,.58),1,10)
 w,h=[(4,.35),(5,2),(1,.95),(2,.3),(1.6,.8),(5,2),(1.6,1.6),(2,.3),(2,2.3),(2.6,.35),(4,.35),(4,2)][i]
 for j in range(21):
  t=j/10-1
  H('Smile','mouth',(w*t,-25.4,60+t*t*(-.8 if i in (3,7,9) else .9 if w>=4 else 0)),(.49,.55,max(.19,h*math.sqrt(max(0,1-t*t)))),1,10)
 H('Tongue','pink',(0,-26,58.9),(2,.2,.63) if w>=4 and h>1 else (.001,)*3)
 return parts[start:]
base=face(0)
for i in range(1,13):
 tmp=face(i)
 for (o,_),(t,_) in zip(base,tmp):
  if not o.data.shape_keys:o.shape_key_add(name='Basis')
  key=o.shape_key_add(name='Blink' if i==12 else faces[i])
  for a,c in zip(key.data,t.data.vertices):a.co=c.co+t.location-o.location
  b.data.objects.remove(t,do_unlink=True)
 del parts[-len(tmp):]

b.ops.object.select_all(action='DESELECT')
for o,_ in base:o.select_set(True)
b.context.view_layer.objects.active=base[0][0]
b.ops.object.join()
del parts[-len(base):]
faceMesh=b.context.object
faceMesh.name='Expression'
parts.append((faceMesh,'Head'))
def prop(n,q,parent=None):
 global group,origin
 group=bone(n,q,parent);origin=Vector(q);props[n]=[]
def add(m,x,y,z,a,c,h,e=.35):
 o=egg('Kit_'+group,m,origin+Vector((x,y,z)),(a,c,h),group,e)
 props[group].append(o.name);return o
prop('Lens',(23,-3,16),'GripL')
add('graphite',0,0,-4,1.4,1.4,6)
for j in range(24):
 t=j*pi/12;add('iris',9*sin(t),0,9+9*cos(t),1.67,1.4,1.25,1)
prop('Camera',(23,-5,16),'GripL')
add('graphite',0,-2,2,8,4,5);add('blue',0,-6,2,4,3,4);add('navy',0,-9,2,3,1,3);add('glow',-1,-10,3,.8,.3,.8)
prop('Photo',(-23,-4,16),'GripR')
add('snow',0,-1,3,6,.6,5);add('blue',0,-2,3,5,.3,4);add('gold',2,-2.4,5,1,.3,1,1)
prop('Bin',(-26,-22,1))
add('iris',0,0,6,12,8,6);add('pearl',0,0,12,13,9,1);add('navy',0,0,13,11,7,.4)
prop('Trays',(27,-21,1))
for j,m in enumerate(['mint','blue','iris']):
 add(m,0,0,2+j*5,11,8,2);add('snow',0,-8,2+j*5,6,.3,1)
prop('Brush',(23,-4,16),'GripL')
add('blue',0,0,-5,1,1,10);add('iris',0,0,-14,6,3,2)
for j in range(-5,6):add('pearl',j,0,-16,.45,2,1)
prop('Laptop',(0,-24,24))
add('iris',0,0,0,20,10,1);add('blue',0,-10,12,20,1,12);add('glow',0,-11,12,4,.5,3)
for i in range(-4,5):
 for j in range(4):add('navy',i*4,j*3-4,1.1,1.7,1.2,.25)
prop('Treadmill',(0,0,-3))
add('iris',0,0,0,23,45,2);add('graphite',0,0,2,19,43,1)
for d in [-1,1]:add('steel',18*d,-36,21,2,2,20)
add('blue',0,-36,42,21,5,3)
prop('Chart',(56,0,52))
add('blue',0,0,0,20,1,16)
for j in range(5):add('glow',j*7-14,-1,-9+j*2,2,.5,4+j*2)
prop('Confetti',(0,0,80))
for j in range(30):add(['gold','mint','pink'][j%3],(36+j%13)*(-1)**j,j%9,j*2-30,1,.5,2).rotation_euler.y=j
prop('Pillow',(0,0,0));add('iris',0,0,4,35,22,6,.8)
prop('Mug',(23,-5,16),'GripL')
add('pearl',4,-3,3,5,5,6,.55);add('mouth',4,-3,9,4,4,.35);add('sky',4,-8,3,2,.5,2)
prop('Ball',(11,-15,8));add('snow',0,0,0,8,8,8,1)
for d in [-1,1]:
 for j in range(3):
  v=[0]*3;v[j]=7*d;add('iris',*v,3,3,3,1)
prop('Wall',(54,-31,49));add('pearl',0,0,0,32,2,55)
prop('Pack',(0,14,31),'Body')
add('steel',0,0,0,16,6,8)
for d in [-1,1]:
 add('blue',17*d,0,0,6,6,14,.7);add('graphite',17*d,0,-13,5,5,3);add('glow',17*d,0,-23,4,4,10,1)
prop('Parcel',(23,-6,16),'GripL')
add('iris',0,-5,1,8,7,7);add('gold',0,-5,1,2,7.3,7.3)
prop('Tools',(-23,-4,16),'GripR')
add('steel',0,0,3,1,1,8)
for d in [-1,1]:add('steel',2*d,0,11,1,1,3)
rig=b.data.armatures.new('VIORA')
obj=b.data.objects.new('VIORA',rig);s.collection.objects.link(obj);b.context.view_layer.objects.active=obj
b.ops.object.mode_set(mode='EDIT')
for n,(q,p) in bones.items():
 a=rig.edit_bones.new(n);a.head=q;a.tail=Vector(q)+Vector((0,1,0))
 if p:a.parent=rig.edit_bones[p]
b.ops.object.mode_set(mode='OBJECT')
b.context.view_layer.update()
for o,p in parts:
 w=o.matrix_world.copy();o.parent=obj;o.parent_type='BONE';o.parent_bone=p;o.matrix_world=w
for names in props.values():
 for n in names:b.data.objects[n].hide_set(True);b.data.objects[n].hide_render=True
clips={}
obj.animation_data_create()
for i,line in enumerate("""Idle 0
Hover 0
Welcome 1
Think 3
Point 2
Search 2 Lens
Photograph 11 Camera
Sort 0 Photo Bin Trays
Type 0 Laptop
Run 5 Treadmill
Analyse 2 Chart
Celebrate 5 Confetti
Concern 7
Sleep 6 Pillow
Dance 1
Coffee 10 Mug
Kick 5 Ball
Peek 11 Wall
Fly 5 Pack
Rest 0
Collect 0 Photo Bin
Clean 0 Brush
Download 1 Parcel
Repair 2 Tools
Sit 10
Recline 6 Pillow""".splitlines(),1):
 if i>=23:i+=1  # Preserve published clip IDs
 label,emotion,*items=line.split();name='R%02d_'%i+label
 clips[name]=[int(emotion),items]
 act=b.data.actions.new(name);act.use_fake_user=True;obj.animation_data.action=act
 for frame in range(0,73,3):
  t=frame*pi/36;u=sin(t);v=cos(t);w=(1-v)/2
  pose={'Head':(3*u,2*v,4*u),'Body':(1.5*u,0,0)};loc={}
  def arm(l,x,y=0,f=0,z=0):
   pose['Arm'+l]=(x,y,z);pose['Fore'+l]=(f,0,0)
  def sit():
   for l in 'LR':pose['Hip'+l]=(-85,0,0)
  if i==2:
   loc['Base']=(0,0,12+3*u)
   for d,l in [(1,'L'),(-1,'R')]:arm(l,0,-d*(25+6*v),-12);pose['Knee'+l]=(25,0,0)
  if i in [3,5,11]:
   arm('L',-12,-(111+12*sin(3*t) if i==3 else 68+8*u),0)
   pose['HandL']=(0,25*sin(3*t) if i==3 else 0,0)
   pose['Head']=(0,-6,20*u if i==3 else 27)
   if i!=3:
    for j in [1,2]:pose['DigitL'+str(j)]=(75,0,0)
  if i in [4,6,7,16]:
   arm('L',-47,20,-82-12*u,-18);pose['Head']=(7*u,-9,10*v)
   if i==6:pose['Body']=(23,0,18*u)
   if i==7:pose['HandL']=(15*u,0,0)
   if i==16:pose['HandL']=(-25*w,0,0)
  if i in [8,21,25]:
   arm('R',-35-35*w,-15,-35*w,15);pose['HandR']=(22*u,0,15*v);pose['Body']=(9,0,28*u)
   arm('L',-20-30*w,24,-40*w)
  if i==9:
   for d,l in [(1,'L'),(-1,'R')]:arm(l,-35+5*d*sin(4*t),d*19,-25);pose['Hand'+l]=(15*d*sin(6*t),0,0)
   pose['Head']=(12+3*u,0,5*v)
  if i in [10,15]:
   for d,l in [(1,'L'),(-1,'R')]:
    a=d*sin(2*t);arm(l,40*a,-d*(54+35*a if i==15 else 0),-52)
    pose['Hip'+l]=(42*a-14,0,0);pose['Knee'+l]=(55*max(0,a),0,0);pose['Boot'+l]=(-18*a,0,0)
   pose['Body']=(10,8*u,12*v);loc['Base']=(5*u if i==15 else 0,0,2*abs(sin(2*t)))
  if i==12:
   loc['Base']=(0,0,15*w);loc['Confetti']=(0,0,20*u)
   for d,l in [(1,'L'),(-1,'R')]:arm(l,0,-d*(25+95*w));pose['Knee'+l]=(40*w,0,0)
  if i==13:
   pose['Head']=(10,7*u,0);arm('L',-50,32,-45);arm('R',-50,-32,-45)
  if i in [14,20,26,27]:
   if i!=20:sit();loc['Base']=(0,0,-3 if i!=26 else -9)
   pose['Body']=(-65+2*u if i in [14,27] else -7,0,0);pose['Head']=(8*u,6*v,0)
   if i==14:pose['Head']=(12+3*u,19,0)
  if i==17:
   pose['HipL']=(-65*w,0,0);pose['KneeL']=(30*max(0,u),0,0);arm('R',15,20*w);loc['Ball']=(0,-43*w,18*sin(pi*w));pose['Ball']=(360*w,0,0)
  if i==18:loc['Base']=(45-35*w,0,0);pose['Body']=(0,-17*w,0);arm('L',-56,-25,-20)
  if i==19:pose['Base']=(38,0,8*u);loc['Base']=(0,0,28+6*v);arm('L',-150,0,-18);pose['KneeR']=(45+10*u,0,0)
  if i==22:arm('L',-10+14*u,-9*v);pose['Body']=(10,0,14*u)
  if i==24:arm('L',-45,18,-30*w);pose['HandL']=(15*u,0,0)
  if i in (6,7,16):
   arm('L',-90-12*w,15,-48-10*u,-24)
   pose['Body']=(15+5*w,0,10*u if i==6 else -4)
   pose['Head']=(7*w,5*u,10*u)
  if i==8:
   pose['Body']=(17,0,52*w)
   arm('R',-22-30*sin(pi*w),-12-20*w,-24*sin(pi*w),25*w)
  if i==25:
   pose['HandR']=(22*u,0,45*sin(4*t))
  if i==11:
   pose['Head']=(3*u,0,42+6*u)
   arm('R',-40,-25,-45)
  if i==20:
   pose['Head']=(2*u,0,12*v)
  for n in bones:
   a=obj.pose.bones[n];a.rotation_mode='XYZ';a.rotation_euler=tuple(map(radians,pose.get(n,(0,0,0))));a.location=loc.get(n,(0,0,0))
   for path in ['rotation_euler','location']:a.keyframe_insert(path,frame=frame+1)
  for propName in items:
   if bones[propName][1]:
    from mathutils import Euler
    p=obj.pose.bones[propName]
    rot=Euler((0,0,0)).to_matrix()
    parent=bones[propName][1]
    while parent:
     rot=obj.pose.bones[parent].rotation_euler.to_matrix() @ rot
     parent=bones[parent][1]
    tilt={'Mug':(-25*w,0,0),'Tools':(0,0,45*sin(4*t)),'Photo':(75*w,0,0)}.get(propName,(0,0,0))
    p.rotation_euler=(rot.transposed() @ Euler(tuple(map(radians,tilt))).to_matrix()).to_euler()
    p.keyframe_insert('rotation_euler',frame=frame+1)
 obj.animation_data.action=None
 tr=obj.animation_data.nla_tracks.new();tr.name=name;tr.strips.new(name,1,act);tr.mute=True
for a in obj.pose.bones:a.matrix_basis.identity();a.rotation_euler=(0,0,0);a.location=(0,0,0)
b.context.view_layer.update()
s.frame_end=73;s.frame_set(1)
os.makedirs('public',exist_ok=True)
json.dump(dict(clips=clips,faces=faces,props=props),open('catalog.json','w'))
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('VIORA.blend'))
for names in props.values():
 for n in names:b.data.objects[n].hide_set(False);b.data.objects[n].hide_render=False
b.ops.export_scene.gltf(filepath=os.path.abspath('public/VIORA.glb'),export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_frame_step=3,export_morph_normal=False)
b.ops.export_scene.fbx(filepath=os.path.abspath('VIORA.fbx'),add_leaf_bones=False,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=True,bake_anim_step=3)


