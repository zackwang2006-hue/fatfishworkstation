"""Dense aperture-plane grid for layout optimization; actual curved face and current character surfaces."""
from pathlib import Path
import bpy,json,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';d=np.load(H4/'skin/evidence/curved-cover-closed-blank.npz');outer=BVHTree.FromPolygons([Vector(v/1000)for v in d['outer_vertices']],d['outer_faces'].tolist(),all_triangles=True)
vv=[];ff=[]
for o in bpy.context.scene.objects:
 if o.type!='MESH'or not('source_object'in o or'source_parent'in o):continue
 o.data.calc_loop_triangles();b=len(vv);vv.extend([o.matrix_world@v.co for v in o.data.vertices]);ff.extend([tuple(b+i for i in t.vertices)for t in o.data.loop_triangles])
tree=BVHTree.FromPolygons(vv,ff,all_triangles=True);x=np.arange(-20.1,20.1001,.15);z=np.arange(110.9,151.1001,.15);dist=np.full((len(x),len(z)),100.);yy=np.zeros_like(dist);axis=Vector((0,1,0))
for i,a in enumerate(x):
 for j,b in enumerate(z):
  h=outer.ray_cast(Vector((a/1000,.1,b/1000)),Vector((0,-1,0)),.2)
  if h[0]is None:dist[i,j]=0;continue
  yy[i,j]=h[0].y*1000;q=tree.ray_cast(h[0]+axis*.00005,axis,.1)
  if q[0]is not None:dist[i,j]=q[3]*1000+.05
np.savez_compressed(R/'input/grille_nearfield_grid.npz',x=x,z=z,distance=dist,outer_y=yy);print('GRID_READY',dist.shape,flush=True)
