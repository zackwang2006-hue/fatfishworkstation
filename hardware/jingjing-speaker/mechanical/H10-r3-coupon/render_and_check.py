from pathlib import Path
import json,hashlib,math
import numpy as np
import cadquery as cq
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
V=PROJ/'verification/h10/mechanical';V.mkdir(exist_ok=True,parents=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
r=read(ROOT/'coupon-manifest.json');step=ROOT/'output/C21_R3_AF4p2_post_and_root.step';stl=step.with_suffix('.stl')
q=cq.importers.importStep(str(step)).val();m=trimesh.load_mesh(stl,process=True)
fig=plt.figure(figsize=(14,8));ax=fig.add_subplot(221,projection='3d')
colors=np.where((m.triangles_center[:,2]>4.0001)[:,None],np.array([[.15,.43,.61,1]]),np.array([[.63,.66,.69,1]]))
poly=Poly3DCollection(m.triangles,facecolors=colors,linewidths=0);ax.add_collection3d(poly)
lo,hi=m.bounds;ax.set_xlim(lo[0],hi[0]);ax.set_ylim(lo[1],hi[1]);ax.set_zlim(lo[2],hi[2]);ax.set_box_aspect(hi-lo);ax.view_init(25,50)
ax.set_title('Actual C21 STL | blue: source ROI; grey: fixture');ax.set_xlabel('X');ax.set_ylabel('Y');ax.set_zlabel('Z mm')
sections=[]
for idx,z in enumerate([14.5,15.99,16.5],start=2):
 ax=fig.add_subplot(2,2,idx);seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,z]);ax.add_collection(LineCollection(seg[:,:,:2],colors='#176c96',linewidths=1.5));ax.set_xlim(-4.5,4.5);ax.set_ylim(-4.5,4.5);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(f'Actual section coupon Z={z} / world Z={z+148}');ax.set_xlabel('X mm');ax.set_ylabel('Y mm')
 np.savez_compressed(ROOT/'evidence'/f'C21_section_Z{z}.npz',world_segments_mm=seg)
 sections.append({'coupon_Z_mm':z,'world_Z_mm':z+148,'segments':len(seg)})
fig.suptitle('C21 true AF4.2 R3 post/root coupon | fixture changes full-part restraint | NOT PRINTED',fontsize=13);fig.tight_layout();fig.savefig(ROOT/'evidence/C21_actual_STL_and_sections.png',dpi=150);plt.close(fig)
# Exact actual-nut continuous +Y entry sweep, filled thread void conservative.
nutpath=PROJ/r['actual_nut']['source']['path'];nut=cq.importers.importStep(str(nutpath)).val().translate((-8,6,-148))
from scipy.spatial import ConvexHull
pts=np.array([[v.X,v.Y] for v in nut.Vertices()]);cloud=np.vstack([pts,pts+[0,12]]);h=cloud[ConvexHull(cloud).vertices]
sw=cq.Workplane('XY').polyline(h.tolist()).close().extrude(1.6).translate((0,0,14.2)).val();iv=q.intersect(sw).Volume();assert iv<1e-7
# Exact preservation of full roof source after the prescribed translation.
source=cq.importers.importStep(str(PROJ/r['source']['path'])).val().translate((-8,6,-148))
roof=cq.Workplane('XY').box(9,9,2).translate((0,0,17)).val()
roof_loss=source.intersect(roof).cut(q).Volume();roof_added=q.intersect(roof).cut(source).Volume();assert max(roof_loss,roof_added)<1e-8
out={'status':'AUTHOR_ACTUAL_COUPON_GEOMETRY_CHECK_ONLY','sources':[{'path':str(p.relative_to(PROJ)).replace('\\','/'),'sha256':sha(p)} for p in [step,stl,nutpath,ROOT/'coupon-manifest.json']], 'single_valid_STEP':q.isValid() and len(q.Solids())==1,'single_closed_STL':m.is_volume and len(trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces))))==1,'actual_nut_continuous_entry_mm':12,'actual_nut_entry_intersection_mm3':iv,'roof_source_loss_mm3':roof_loss,'roof_source_added_mm3':roof_added,'sections':sections,'limits':['No calibrated torque, strength or creep result.','Nonrepresentative flange only defines a local fixture, not the real full carrier stiffness.']}
(V/'C21-author-geometry-review.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
