"""Bounded trial at the H8 thermal-edge warning; never replace the approved P04.

An unchanged outer roof plus an unchanged protected vent interval imposes a local
geometric upper bound on material thickness. A real trial pad demonstrates the
tradeoff; it is explicitly rejected if it consumes the existing air volume.
"""
from pathlib import Path
import json,hashlib
import numpy as np
import trimesh
import manifold3d as mf
import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
E=ROOT/'evidence';C=ROOT/'construction';F=ROOT/'failed-candidates'
for p in [E,C,F]:p.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p)}
def solid(m):
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
 assert q.status()==mf.Error.NoError
 return q
def tm(q):
 a=q.to_mesh64();return trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False)
def save(q,p):
 p.write_text(trimesh.exchange.stl.export_stl_ascii(tm(q)),encoding='ascii')
 m=trimesh.load_mesh(p,process=True)
 return {'file':rec(p),'closed':bool(m.is_volume),'components':len(trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy')),'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist()}
source=PROJ/'mechanical/H6T-tail/output/H6T_P04_tail_enlarged_R4.stl'
assert sha(source)=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7'
m=trimesh.load_mesh(source,process=True);q=solid(m)
point=np.array([7.8157868944172515,15.345382358231952,155.25])
probe=m.ray.intersects_location([point+[0,0,.0005]],[[0,0,1]],multiple_hits=True)
cross=sorted(float(x[2]) for x in probe[0] if x[2]>point[2]+.0001)
assert cross
roof_exit=cross[0]
# Explicit local underside trial, not a global remesh or exterior edit.
lo=point+[-.30,-.30,-.80];hi=point+[.30,.30,0]
pad=mf.Manifold.cube(hi-lo).translate(lo)
cqpad=cq.Workplane('XY').box(*(hi-lo)).translate(tuple((hi+lo)/2)).val()
cq.exporters.export(cqpad,str(C/'thermal_trial_pad.step'))
save(pad,C/'thermal_trial_pad.stl')
trial=q+pad
local_source=q^mf.Manifold.cube([2,2,2]).translate(point+[-1,-1,-1.25])
added=pad-local_source
assert 0<=added.volume()<=.28800001,'Reject nonphysical material delta'
trial_path=F/'H9_P04_thermal_underside_pad_REJECTED.stl';assert not trial_path.exists()
trial_output=save(trial,trial_path);added_output=save(added,C/'thermal_trial_added_material.stl')
# Original two-slot shallow air negative was authored against the real curved surface.
airp=PROJ/'mechanical/H6-body/joints/construction/cover-thermal-side-relief/two_vent_underside_negative.stl'
airm=trimesh.load_mesh(airp,process=True);air=solid(airm)
air_consumed=float((added^air).volume())
orig_air_overlap=float((q^air).volume())
assert air_consumed>1e-5,'Trial no longer demonstrates protected-air tradeoff; inspect before relabelling.'
# Local overlay shows the true contour, not just a scalar minimum.
fig,axes=plt.subplots(1,2,figsize=(12,5))
for ax,axis,val in zip(axes,[0,1],[point[0],point[1]]):
 dims=[i for i in range(3) if i!=axis]
 for label,mesh,col in [('approved P04',m,'#657781'),('rejected pad trial',tm(trial),'#c44431')]:
  n=np.eye(3)[axis];seg=trimesh.intersections.mesh_plane(mesh,n,n*val)
  center=point[dims];mask=np.any(np.all(np.abs(seg[:,:,dims]-center)<np.array([3,2.5]),axis=2),axis=1);seg=seg[mask]
  np.savez_compressed(E/f'thermal_section_{axis}_{label.replace(" ","_")}.npz',world_segments_mm=seg)
  ax.add_collection(LineCollection(seg[:,:,dims],colors=col,linewidths=1.2,label=label))
 ax.set_xlim(point[dims[0]]-2,point[dims[0]]+2);ax.set_ylim(153,157);ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=8)
 ax.scatter([point[dims[0]]],[point[2]],c='black',s=18);ax.set_xlabel('XYZ'[dims[0]]+' mm');ax.set_ylabel('Z mm');ax.set_title(f'Actual section {"XYZ"[axis]}={val:.3f} mm')
fig.suptitle('Hidden thermal-edge trial: rejected for consuming the preserved air passage',fontsize=11);fig.tight_layout();fig.savefig(E/'thermal_edge_constraint_sections.png',dpi=160);plt.close(fig)
# Source exterior witnesses outside the local pad are unchanged by construction;
# the part is rejected rather than asserting that all local outer faces stay visible.
report={'status':'THERMAL_PAD_REJECTED_KEEP_APPROVED_P04','sources':[rec(source),rec(airp)],'critical_point_mm':point.tolist(),
 'exact_vertical_material_interval_mm':[float(point[2]),roof_exit],'interval_length_mm':roof_exit-point[2],
 'interpretation':'This is the terminating wedge where the Z155.25 vent roof meets a sloping exterior, not a uniform0.0086mm main shell. Keeping both existing boundary surfaces fixed prevents increasing this local interval.',
 'trial_definition':{'pad_bounds_mm':[lo.tolist(),hi.tolist()],'nominal_target_depth_mm':.8,'kind':'hidden underside material addition only'},
 'trial_output':trial_output,'added_material':added_output,'added_volume_mm3':float(added.volume()),
 'existing_vent_air_consumed_mm3':air_consumed,'approved_source_overlap_with_same_negative_mm3':orig_air_overlap,
 'decision':'Do not promote. The trial consumes actual protected vent air. A complete obstruction/thermal rating is not asserted; preservation of the existing channel already fails.',
 'current_P04_geometry_changed':False,'tail_and_face_sources_changed':False,
 'remaining_options_not_applied':['Supplier evaluation of finite terminal-edge print/support handling','A separately authorized local vent/ornament redesign with new thermal/appearance validation; no blind filling or exterior clipping'],
 'limitations':['Vertical chord is local and directional, not global wall thickness or mechanical stress.','No manufactured sample, slicer, heat-flow or strength release.']}
(E/'thermal-edge-constraint.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'status':report['status'],'interval_mm':report['interval_length_mm'],'added_mm3':report['added_volume_mm3'],'protected_air_consumed_mm3':air_consumed,'trial':trial_output},indent=2))
