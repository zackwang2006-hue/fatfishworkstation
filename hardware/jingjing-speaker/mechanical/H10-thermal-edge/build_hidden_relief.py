"""Finite hidden-lip subtraction study, never overwrites approved H6T P04."""
from pathlib import Path
import json,hashlib
import numpy as np
import cadquery as cq
import trimesh,manifold3d as mf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
for sub in ['output','construction','evidence']:(ROOT/sub).mkdir(exist_ok=True,parents=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
def solid(m):
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError;return q
def tm(q):
 d=q.to_mesh64();return trimesh.Trimesh(d.vert_properties[:,:3],d.tri_verts,process=False)
def write(q,p):
 p.write_text(trimesh.exchange.stl.export_stl_ascii(tm(q)),encoding='ascii');m=trimesh.load_mesh(p,process=True)
 return {'source':rec(p),'single_closed_body':bool(m.is_volume and len(trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces))))==1),'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist()}
src=PROJ/'mechanical/H6T-tail/output/H6T_P04_tail_enlarged_R4.stl';assert sha(src)=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7'
m=trimesh.load_mesh(src,process=True);q=solid(m)
# This plane follows the locally measured inner roof slope, retreats the feather
# to ~0.30mm vertical section, and stays below/before the separate external adornment.
x0,x1=7.3,8.3;y0=lambda x:15.10-.4977*(x-7.8157868944172515)
poly=[[x0,y0(x0)],[x1,y0(x1)],[x1,15.9],[x0,15.9]]
cqcut=cq.Workplane('XY').polyline(poly).close().extrude(.6).translate((0,0,155.25)).val()
cp=ROOT/'construction/thermal_hidden_lip_R1_negative.step';cq.exporters.export(cqcut,str(cp));cq.exporters.export(cqcut,str(cp.with_suffix('.stl')),tolerance=.001,angularTolerance=.05)
cut=solid(trimesh.load_mesh(cp.with_suffix('.stl'),process=True));removed=q^cut;new=q-cut
out=ROOT/'output/H10_P04_hidden_thermal_lip_R1_candidate.stl';assert not out.exists()
record=write(new,out);rm=write(removed,ROOT/'construction/H10_hidden_lip_R1_removed.stl')
assert record['single_closed_body'],'Candidate is not one actual closed printable body'
# Preserve existing protected air exactly; no added material by Boolean construction.
airp=PROJ/'mechanical/H6-body/joints/construction/cover-thermal-side-relief/two_vent_underside_negative.stl'
air=solid(trimesh.load_mesh(airp,process=True));old_air=float((q^air).volume());new_air=float((new^air).volume())
newm=trimesh.load_mesh(out,process=True)
# Check actual positive-Z endpoint sections just before the new face.
xs=np.linspace(x0+.01,x1-.01,51);pts=np.array([[x,y0(x)-.005,155.2501] for x in xs]);inside=m.contains(pts)
loc,ri,ti=m.ray.intersects_location(pts,np.tile([0,0,1],(len(pts),1)),multiple_hits=True);roof={}
for p,i in zip(loc,ri):roof[int(i)]=min(float(p[2]),roof.get(int(i),np.inf))
widths=[{'x_mm':float(x),'y_mm':float(pts[i,1]),'starts_inside_material':bool(inside[i]),'vertical_roof_interval_mm':roof[i]-155.25 if i in roof and inside[i] else None} for i,x in enumerate(xs)]
fig,axs=plt.subplots(1,2,figsize=(12,5))
for ax,x in zip(axs,[7.5,7.8157868944]):
 for label,mesh,col in [('frozen P04',m,'#687988'),('hidden relief candidate',newm,'#169572')]:
  seg=trimesh.intersections.mesh_plane(mesh,[1,0,0],[x,0,0]);sel=np.any((seg[:,:,1]>14)&(seg[:,:,1]<18)&(seg[:,:,2]>154.5)&(seg[:,:,2]<156.5),axis=1);seg=seg[sel]
  ax.add_collection(LineCollection(seg[:,:,1:],colors=col,linewidths=1.3,label=label))
 ax.set_xlim(14,18);ax.set_ylim(154.5,156.5);ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=8);ax.set_title(f'Actual YZ section X={x:.3f}mm');ax.set_xlabel('Y mm');ax.set_ylabel('Z mm')
fig.suptitle('One hidden thermal-lip retreat candidate | outer-view/air checks pending | not printed');fig.tight_layout();fig.savefig(ROOT/'evidence/thermal_hidden_R1_sections.png',dpi=160);plt.close(fig)
r={'status':'LOCAL_HIDDEN_RELIEF_CANDIDATE_PENDING_OUTER_VIEW_REVIEW','source_path_base':'project-relative','baseline':rec(src),'candidate':record,'negative':rec(cp),'removed':rm,'definition':{'XY_polygon_mm':poly,'Z_interval_mm':[155.25,155.85],'kind':'Pure subtraction from the original source. No new material or rerouted air duct.','scope':'Approximately1mm-wide subsection of vent15 hidden terminal lip; not all upper-vent thin endpoints.'},'source_vs_candidate_volume_delta_mm3':float(q.volume()-new.volume()),'existing_air_overlap_source_mm3':old_air,'existing_air_overlap_candidate_mm3':new_air,'new_endpoint_vertical_sections':widths,'bounds_unchanged_within_1e_6':bool(np.max(np.abs(np.asarray(record['bounds_mm'])-m.bounds))<1e-6),'limits':['The specified vertical interval is not a normal-wall global minimum.','Source surface is removed inside the stated ROI. Any visible surface difference means review-only, not automatic promotion.','No actual slicer, print, support-removal or thermal performance test.','Other thermal thin endpoints are not represented as resolved.']}
(ROOT/'evidence/thermal-hidden-R1-author.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
print(json.dumps({'candidate':record,'removed_mm3':removed.volume(),'new_air_overlap':new_air,'min_valid_section':min([w['vertical_roof_interval_mm'] for w in widths if w['vertical_roof_interval_mm'] is not None],default=None)},indent=2))
