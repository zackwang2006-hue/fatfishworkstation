"""H9 local hidden cheek reinforcement; all previous sources stay read-only."""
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
O=ROOT/'output';C=ROOT/'construction';E=ROOT/'evidence'
for p in [O,C,E]:p.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p)}
def metrics(s):
 b=s.BoundingBox();c=s.Center()
 return {'volume_mm3':s.Volume(),'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'COM_mm':[c.x,c.y,c.z],'valid':s.isValid(),'solids':len(s.Solids())}
source=PROJ/'mechanical/H6-body/internals/H6_01_carrier_with_leg_keys.step'
assert sha(source)=='582a2e91b2cb73a23c2d20e4f55c2130315615b1ece3d78c77de7b1a57d6b964'
old=cq.importers.importStep(str(source)).val();assert old.isValid() and len(old.Solids())==1
cheeks=[];defs=[]
for centre in [-8,8]:
 for side in [-1,1]:
  if centre*side>0:continue  # outboard side has no proven free volume inside the frozen waist
  x=centre+side*2.95
  # The opening was x=center +/-2.45. New material starts at2.45,
  # retaining the exact cavity boundary and its side insertion free. Local outer wall is1.0.
  s=cq.Workplane('XY').box(1.0,3.35,3.0).edges('|Z').fillet(.18).translate((x,-4.575,163)).val()
  cheeks.append(s);defs.append({'post_x':centre,'side':side,'center_mm':[x,-4.575,163],'box_size_mm':[1,3.35,3],'vertical_edge_fillet_mm':.18,'inboard_cheek_inner_abs_offset_mm':2.45,'Z_interval_mm':[161.5,164.5]})
reinforcement=cheeks[0]
for s in cheeks[1:]:reinforcement=reinforcement.fuse(s)
new=old.fuse(reinforcement).clean()
added=new.cut(old);lost=old.cut(new)
assert new.isValid() and len(new.Solids())==1
assert lost.Volume()<1e-8
for name,shape in [('H9_post_inboard_cheeks_R2_construction',reinforcement),('H9_E01_R2_added_material',added)]:
 cq.exporters.export(shape,str(C/(name+'.step')))
 cq.exporters.export(shape,str(C/(name+'.stl')),tolerance=.01,angularTolerance=.08)
step=O/'H9_E01_carrier_inboard_cheeks_R2_candidate.step';stl=O/'H9_E01_carrier_inboard_cheeks_R2_candidate.stl'
assert not step.exists() and not stl.exists(),'Do not overwrite a candidate'
cq.exporters.export(new,str(step));cq.exporters.export(new,str(stl),tolerance=.01,angularTolerance=.08)
back=cq.importers.importStep(str(step)).val();mesh=trimesh.load_mesh(stl,process=True)
assert back.isValid() and len(back.Solids())==1 and mesh.is_volume
groups=trimesh.graph.connected_components(mesh.face_adjacency,nodes=np.arange(len(mesh.faces)),engine='scipy');assert len(groups)==1
# Continuous mechanical cavities: original exact shape is retained and additions
# are screened against the original slot/hex/bore space in a bounded post ROI.
voids=[]
for x in [-8,8]:
 roi=cq.Workplane('XY').box(8,8,6).translate((x,-5,163)).val()
 cavity=roi.cut(old)
 # New material intentionally occupies ONLY external free space, not old cavity.
 # Restrict functional negatives to original explicit side-entry and bores.
 hole=cq.Workplane('XY').center(x,-6).circle(1.2).extrude(4.4).translate((0,0,161.8)).val()
 hexp=cq.Workplane('XY').center(x,-6).polygon(6,4.2/np.cos(np.pi/6)).extrude(2).translate((0,0,162)).val()
 entry=cq.Workplane('XY').box(4.9,5,2).translate((x,-3.5,163)).val()
 functional=hole.fuse(hexp).fuse(entry)
 voids.append({'post_x':x,'added_vs_original_functional_negative_mm3':added.intersect(functional).Volume(),'original_total_material_in_same_negative_mm3':old.intersect(functional).Volume()})
 assert added.intersect(functional).Volume()<1e-8
# Matched exact mesh sections at original critical mouth/roof and load path levels.
oldstl=PROJ/'mechanical/H6-body/internals/H6_01_carrier_with_leg_keys.stl'
oldmesh=trimesh.load_mesh(oldstl,process=True)
sections=[];fig,axes=plt.subplots(1,3,figsize=(14,4))
for ax,z in zip(axes,[162.5,163.99,164.25]):
 for label,m,col in [('frozen',oldmesh,'#687480'),('candidate',mesh,'#007dae')]:
  seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,z]);mask=np.any((seg[:,:,0]>3.5)&(seg[:,:,0]<12.5)&(seg[:,:,1]>-10)&(seg[:,:,1]<1),axis=1);seg=seg[mask]
  npz=E/f'post_R2_section_{z}_{label}.npz';np.savez_compressed(npz,world_segments_mm=seg)
  ax.add_collection(LineCollection(seg[:,:,:2],colors=col,linewidths=1.1,label=label))
 ax.autoscale();ax.set_xlim(3.5,12.5);ax.set_ylim(-10,.5);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(f'Right hidden post Z={z} mm');ax.set_xlabel('X mm');ax.set_ylabel('Y mm');ax.legend(fontsize=8)
 sections.append({'axis':'Z','value_mm':z})
fig.suptitle('H9 actual source/candidate sections | hidden post only | unprinted',fontsize=11);fig.tight_layout();fig.savefig(E/'post_R2_before_after_sections.png',dpi=160);plt.close(fig)
report={'status':'AUTHOR_CANDIDATE_NOT_PROMOTED','sources':[rec(source),rec(oldstl)],'part_id':'E01','candidate_STEP':rec(step),'candidate_STL':rec(stl),
 'definition':defs,'source_metrics':metrics(old),'candidate_metrics':metrics(back),'added_material_metrics':metrics(added),'source_material_removed_mm3':lost.Volume(),
 'added_material_sources':[rec(C/'H9_E01_R2_added_material.step'),rec(C/'H9_E01_R2_added_material.stl')],
 'functional_negative_checks':voids,'STL_roundtrip':{'single_closed_body':True,'faces':len(mesh.faces),'volume_mm3':float(mesh.volume)},
 'interpretation':'H8 shortest0.0538mm chord is an arc-to-open-slot terminal wedge atZ164, not whole post thickness. Two concealed inboard cheeks support the inner entry region; the outboard side remains unchanged due to frozen waist interference; this does not establish ultimate load or torque.',
 'preserved_interfaces':['Z166 upper bearing plane and M2 axis at(+/-8,-6)','AF4.2 nut cavity Z162..164','Ø2.4 axial bore','original side entry4.9mm wide','speaker cup and driver pocket','leg keys and all existing carrier material'],
 'partial_scope':'Only two inboard slot sides reinforced. Outboard terminal edges remain pending; do not claim complete post thin-wall closure.',
 'still_required':['Actual nearby assembly and nut insertion/tool trajectory checks','Measured resin shrinkage, print/support/cure, torque and creep tests','Whole candidate no claim of printer readiness']}
(E/'post-R2-candidate-author.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'STEP':report['candidate_STEP'],'STL':report['candidate_STL'],'added_mm3':added.Volume(),'removed_mm3':lost.Volume(),'candidate_solids':len(back.Solids())},indent=2))
