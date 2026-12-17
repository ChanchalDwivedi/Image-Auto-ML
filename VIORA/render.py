import bpy as b, math,os
s=b.context.scene
s.render.engine='CYCLES';s.cycles.samples=3;s.render.resolution_percentage=100;s.render.resolution_x=s.render.resolution_y=520
s.world=b.data.worlds.new('Studio');s.world.color=(.85,.85,.95)
b.ops.object.camera_add(location=(0,-230,51),rotation=(math.pi/2,0,0))
s.camera=b.context.object;s.camera.data.type='ORTHO';s.camera.data.ortho_scale=112;s.camera.data.clip_end=500
for o in s.objects:
 if o.hide_get():o.hide_render=True
s.render.filepath=os.path.abspath('check.png')
b.ops.render.render(write_still=True)


