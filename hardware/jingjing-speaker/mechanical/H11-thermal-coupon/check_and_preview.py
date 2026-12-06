from pathlib import Path
import json,hashlib,itertools
import numpy as np
import trimesh,cadquery as cq
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
V=PROJ/'verification/h11/mechanical';V.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
report=json.loads((ROOT/'coupon-manifest.json').read_text(encoding='utf-8'))
stl=ROOT/'output/C22_formal_P04_thermal_channel.stl';step=stl.with_suffix('.step')
m=trimesh.load_mesh(stl,process=True);q=cq.importers.importStep(str(step)).val()
def canonical(tri):return np.asarray(sorted([tuple(p) for p in tri])).ravel()
# The initial strict three-vertices-per-face assumption was rejected: sewing
# introduces two collinear-edge polygons and two negligible numerical faces.
# Do not repair the source or claim topology-lossless BREP conversion.
counts={};special=[]
for i,f in enumerate(q.Faces()):
 count=len(f.Vertices());counts[count]=counts.get(count,0)+1
 if count!=3:special.append({'face_index':i,'vertex_count':count,'area_mm2':f.Area()})
diagnostic={'status':'STRICT_TRIANGULAR_TOPOLOGY_ASSUMPTION_REJECTED_NOT_SOURCE_FAILURE','STEP_face_vertex_counts':counts,'special_faces':special,'source_STL_authoritative':True,'no_geometry_repair_applied':True}
(ROOT/'evidence/STEP-representation-diagnostic.json').write_text(json.dumps(diagnostic,indent=2),encoding='utf-8')
fig=plt.figure(figsize=(16,10));lo,hi=m.bounds
colors=np.where((m.triangles_center[:,0]>=-1e-8)[:,None],np.array([[.16,.46,.64,1]]),np.array([[.64,.66,.69,1]]))
for i,az,title in [(1,-65,'Electronics-side view'),(2,65,'Exterior-side view')]:
 ax=fig.add_subplot(2,3,i,projection='3d');ax.add_collection3d(Poly3DCollection(m.triangles,facecolors=colors,linewidths=0));ax.set_xlim(lo[0],hi[0]);ax.set_ylim(lo[1],hi[1]);ax.set_zlim(lo[2],hi[2]);ax.set_box_aspect(hi-lo);ax.view_init(25,az);ax.set_title(title);ax.set_xlabel('X');ax.set_ylabel('Y');ax.set_zlabel('Z mm')
shift=np.array(report['world_to_coupon_matrix'])[:3,3];point=np.array(report['features'][2]['coupon_point_mm'])
sectiondefs=[(3,0,point[0],[1,2],[[4.5,12],[5.5,9]],'Thin-edge YZ section'),(4,1,point[1],[0,2],[[0,7],[5.5,9]],'Thin-edge XZ section')]
sections=[]
for index,axis,value,dims,lims,title in sectiondefs:
 ax=fig.add_subplot(2,3,index);n=np.eye(3)[axis];seg=trimesh.intersections.mesh_plane(m,n,n*value)
 ax.add_collection(LineCollection(seg[:,:,dims],colors='#176b91',linewidths=1.2));ax.scatter([point[dims[0]]],[point[dims[1]]],s=20,c='#cc4136');ax.set_xlim(*lims[0]);ax.set_ylim(*lims[1]);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(title);ax.set_xlabel('XYZ'[dims[0]]+' mm');ax.set_ylabel('XYZ'[dims[1]]+' mm')
 fp=ROOT/'evidence'/f'C22_section_axis{axis}.npz';np.savez_compressed(fp,segments_coupon_mm=seg);sections.append(rec(fp))
airreportp=PROJ/'mechanical/H6-body/skin/evidence/thermal-side-channel-independent-review.json';airreport=json.loads(airreportp.read_text(encoding='utf-8'))
ports=[]
for index,idx in [(5,12),(6,15)]:
 path=next(x for x in airreport['parts'] if x['vent_index']==idx);track=np.array(path['path_mm'])+shift;z=track[0,2]
 ax=fig.add_subplot(2,3,index);seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,z]);ax.add_collection(LineCollection(seg[:,:,:2],colors='#445c6c',linewidths=1.2));ax.plot(track[:,0],track[:,1],'--',c='#e07d24',linewidth=1.4,label='Existing finite air-route witness');ax.scatter(track[[0,-1],0],track[[0,-1],1],c=['#2d8b57','#aa453a'],s=25);ax.set_xlim(-1,8);ax.set_ylim(0,22);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(f'Vent{idx} actual XY section Z={z:g}');ax.set_xlabel('X mm');ax.set_ylabel('Y mm');ax.legend(fontsize=7)
 fp=ROOT/'evidence'/f'C22_vent{idx}_section_and_route.npz';np.savez_compressed(fp,segments_coupon_mm=seg,air_route_coupon_mm=track);sections.append(rec(fp));ports.append({'id':f'C22-V{idx}','electronics_inlet_witness_coupon_mm':track[0].tolist(),'free_exit_witness_coupon_mm':track[-1].tolist(),'route_coupon_mm':track.tolist(),'note':'Last point can lie outside the cropped specimen in free air; not a new hole. No bulk-flow/washability guarantee.'})
fig.suptitle('C22 actual formal-P04 thermal coupon | blue=source region, grey=fixture | NOT SLICED / NOT PRINTED',fontsize=14);fig.tight_layout();fig.savefig(ROOT/'evidence/C22_actual_geometry_and_sections.png',dpi=150);plt.close(fig)
result={'status':'AUTHOR_ACTUAL_SECTION_AND_REPRESENTATION_REVIEW','source_path_base':'project-relative','sources':[rec(stl),rec(step),rec(ROOT/'coupon-manifest.json'),rec(airreportp)],'STEP_representation_diagnostic':diagnostic,'STL_faces':len(m.faces),'STEP_faces':len(q.Faces()),'STEP_STL_volume_difference_mm3':q.Volume()-m.volume,'sections':sections,'cleaning_port_witnesses':ports,'measurement_point':report['features'][2],'limitations':['No material SKU or slicer is selected. Geometry comparison is not print/support/removal qualification.','Microscopic source chord is retained to test process behavior, not an acceptance threshold or whole-wall thickness.','STEP is a sewn planar companion with numerical face details; authoritative print geometry is the source-bound STL.']}
(V/'C22-author-binding-and-sections.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({'face_vertex_counts':counts,'report':str(V/'C22-author-binding-and-sections.json')},indent=2))
