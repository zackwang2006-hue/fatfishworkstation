"""R3 removes only nonbearing side-entry terminal wedges. No skin changes."""
from pathlib import Path
import json,hashlib
import numpy as np
import cadquery as cq
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
def bbox(s):
 b=s.BoundingBox();return [[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]]
def met(s):return {'volume_mm3':s.Volume(),'bounds_mm':bbox(s),'valid':s.isValid(),'solid_count':len(s.Solids())}
def box(size,centre):return cq.Workplane('XY').box(*size).translate(centre).val()
src=PROJ/'mechanical/H6-body/internals/H6_01_carrier_with_leg_keys.step'
assert sha(src)=='582a2e91b2cb73a23c2d20e4f55c2130315615b1ece3d78c77de7b1a57d6b964'
old=cq.importers.importStep(str(src)).val()
cuts=[]
for x in [-8,8]:
 circle=cq.Workplane('XY').center(x,-6).circle(3.5).extrude(2).translate((0,0,162)).val()
 cuts.append(circle.intersect(box((8,4,2),(x,-2.75,163)))) # Y>=-4.75 only, exact slot-height
cutter=cuts[0].fuse(cuts[1]);new=old.cut(cutter).clean()
removed=old.cut(new);added=new.cut(old)
assert new.isValid() and len(new.Solids())==1 and added.Volume()<1e-8
out=ROOT/'output/H9_E01_slot_terminal_relief_R3_candidate.step'
assert not out.exists(), 'Refuse overwrite'
cq.exporters.export(new,str(out));cq.exporters.export(new,str(out.with_suffix('.stl')),tolerance=.01,angularTolerance=.08)
for name,shape in [('H9_R3_terminal_negative',cutter),('H9_R3_removed_terminal_wedges',removed)]:
 cq.exporters.export(shape,str(ROOT/'construction'/f'{name}.step'))
 cq.exporters.export(shape,str(ROOT/'construction'/f'{name}.stl'),tolerance=.005,angularTolerance=.05)
back=cq.importers.importStep(str(out)).val();m=trimesh.load_mesh(out.with_suffix('.stl'),process=True)
assert back.isValid() and len(back.Solids())==1 and m.is_volume
assert len(trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces))))==1
engpath=PROJ/'mechanical/H8-engineering-assembly/current-assembly-manifest.json'
eng=json.loads(engpath.read_text(encoding='utf-8'))
checks=[]
for x in [-8,8]:
 # Entire closed rear half of nut pocket and upper bearing roof protected by exact ROI.
 protected_back=box((8,8,2),(x,-8.75,163)) # Y<=-4.75
 roof=box((8,8,2),(x,-6,165))
 p=next(p for p in eng['parts'] if p['name']==f'H5_16_torso_M2nut_{x}')
 npth=PROJ/p['current_source']['path_from_project_root'];assert sha(npth)==p['current_source']['sha256']
 nut=cq.importers.importStep(str(npth)).val()
 # A 0.001mm overlap at the top simulates a planar contact-area witness, not torque.
 contact_old=old.intersect(nut.translate((0,0,.201))).Volume()/.001
 contact_new=back.intersect(nut.translate((0,0,.201))).Volume()/.001
 # Any removed material on actual nut vertical projected footprint would reduce this support.
 bb=bbox(nut);poly=[]
 from scipy.spatial import ConvexHull
 pts=np.array([[v.X,v.Y] for v in nut.Vertices()]);h=pts[ConvexHull(pts).vertices]
 outer=cq.Workplane('XY').polyline(h.tolist()).close().extrude(4).translate((0,0,161)).val()
 checks.append({'post_X_mm':x,'removed_in_rear_pocket_protected_mm3':removed.intersect(protected_back).Volume(),'removed_in_Z164_166_roof_mm3':removed.intersect(roof).Volume(),'removed_in_actual_nut_projected_footprint_mm3':removed.intersect(outer).Volume(),'nut_source':rec(npth),'bearing_area_witness_before_mm2':contact_old,'bearing_area_witness_after_mm2':contact_new,'bearing_witness_penetration_mm':.001})
 assert max(checks[-1][k] for k in ['removed_in_rear_pocket_protected_mm3','removed_in_Z164_166_roof_mm3','removed_in_actual_nut_projected_footprint_mm3'])<1e-7
 assert abs(contact_old-contact_new)<1e-5
oldstl=src.with_suffix('.stl');om=trimesh.load_mesh(oldstl,process=True)
fig,axs=plt.subplots(1,3,figsize=(14,4))
for ax,z in zip(axs,[162.5,163.99,164.25]):
 for label,q,col in [('source',om,'#636a75'),('R3 hidden terminal relief',m,'#158273')]:
  seg=trimesh.intersections.mesh_plane(q,[0,0,1],[0,0,z]);mask=np.any((seg[:,:,0]>3.5)&(seg[:,:,0]<12.5)&(seg[:,:,1]>-10)&(seg[:,:,1]<1),axis=1);seg=seg[mask]
  ax.add_collection(LineCollection(seg[:,:,:2],colors=col,linewidths=1.4,label=label))
  np.savez_compressed(ROOT/'evidence'/f'R3_section_{z}_{label.split()[0]}.npz',world_segments_mm=seg)
 ax.set_xlim(3.5,12.5);ax.set_ylim(-10,.5);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(f'Actual right post section Z={z}mm');ax.legend(fontsize=7)
fig.suptitle('R3: trim hidden terminal wedges; preserve nut bearing roof / no skin change / unprinted')
fig.tight_layout();fig.savefig(ROOT/'evidence/post_R3_terminal_sections.png',dpi=170);plt.close(fig)
r={'status':'AUTHOR_LOCAL_CANDIDATE_PENDING_REVIEW','method':'Remove existing open-slot terminal wedges; no rib is retained from R1/R2. Source and visible shells unchanged.','source':rec(src),'candidate_STEP':rec(out),'candidate_STL':rec(out.with_suffix('.stl')),'definition':{'post_centres_mm':[[-8,-6],[8,-6]],'post_radius_mm':3.5,'slot_half_width_mm':2.45,'trim_Z_mm':[162,164],'new_mouth_Y_mm':-4.75,'nominal_endpoint_side_web_mm':float(np.sqrt(3.5**2-1.25**2)-2.45),'old_arc_slot_end_Y_mm':float(-6+np.sqrt(3.5**2-2.45**2))},'source_metrics':met(old),'candidate_metrics':met(back),'removed_metrics':met(removed),'added_volume_mm3':added.Volume(),'bearing_and_pocket_checks':checks,'STL_roundtrip':{'single_closed_body':True,'volume_mm3':float(m.volume),'faces':len(m.faces)},'limits':['0.819mm is a specific planar section width at the trimmed side-entry end, not global minimum wall thickness or a strength result.','Existing top/bottom edge intersections still form geometric edges; no random-ray minimum has been turned into a whole-part qualification.','No material SKU, support placement, post-cure or screw torque has been physically qualified.']}
(ROOT/'evidence/post-R3-candidate-author.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
print(json.dumps({'candidate':r['candidate_STEP'],'removed_mm3':removed.Volume(),'added_mm3':added.Volume(),'side_web_mm':r['definition']['nominal_endpoint_side_web_mm'],'checks':checks},indent=2))
