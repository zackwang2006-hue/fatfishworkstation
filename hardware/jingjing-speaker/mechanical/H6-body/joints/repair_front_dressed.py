"""Author-side local repair, not independent acceptance of the resulting front shell.

Uses recorded 0.005 mm contact-fan separation followed by double precision mesh
reconstruction (no voxel/remesh), and joins two real decoration fragments with
explicit small capsule bridges. Full coplanar base union was rejected after an
actual-STL failure; mechanical interface preservation is independently checked.
All original inputs and unsuccessful candidates are retained.
"""
from pathlib import Path
import json, hashlib, datetime
import numpy as np
import trimesh
import manifold3d as mf

D=Path(__file__).resolve().parents[1]
B=D.parents[1]
C=D/'joints/construction'
# Rejected bridge experiment only: never overwrite the selected published front.
OUT=D/'joints/construction/H6_front_cross_arm_bridge_trial.stl'
E=D/'evidence/front-cross-arm-bridge-author-trial.json'
sources=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
 return p
def load(p):
 source(p);m=trimesh.load_mesh(p,process=True)
 s=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
 assert s.status()==mf.Error.NoError,(p,s.status())
 return m,s
def export(s,p):
 z=s.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False)
 m.export(p,file_type='stl_ascii')
 return trimesh.load_mesh(p,process=True)
raw=D/'skin/output/parts/H6_front_torso_print_candidate.stl'
source(raw)
index=D/'skin/evidence/dressed-roundtrip-boundaries.json';source(index)
rows=next(x for x in json.loads(index.read_text('utf8'))['parts'] if 'front_torso' in x['source'])['boundaries']
boundary=D/'skin/construction/dressed-roundtrip-boundaries'
original,orig=load(boundary/'H6_front_torso_print_candidate_boundary0000.stl')
main,s=load(C/'H6_front_float64_tolerance_0.stl')
source(C/'H6_front_contact_fan_repair.json')
base,bs=load(D/'arm-joints/output/H6_front_torso_arm_mount.stl')
print('loaded',flush=True)
before={'original_main_missing_base_mm3':abs((bs-orig).volume()),'fan_repaired_missing_base_mm3':abs((bs-s).volume()),'fan_repair_removed_mm3':abs((orig-s).volume()),'fan_repair_added_mm3':abs((s-orig).volume())}
print('baseline comparison only; whole-base union rejected because actual STL failed',before,flush=True)
bridges=[]
for i in [1,2]:
 p=boundary/f'H6_front_torso_print_candidate_boundary{i:04d}.stl';m,part=load(p)
 closest,distance,tri=trimesh.proximity.closest_point(main,m.vertices)
 j=int(np.argmin(distance));a=np.asarray(closest[j]);b=np.asarray(m.vertices[j])
 axis=(b-a)/np.linalg.norm(b-a);a=a-.35*axis;b=b+.35*axis
 # A circular capsule gives real section through both fragments, not a zero-area touch.
 tm=trimesh.creation.cylinder(radius=.50,segment=np.array([a,b]),sections=64)
 bridge=mf.Manifold(mf.Mesh64(np.asarray(tm.vertices,np.float64),np.asarray(tm.faces,np.uint64)))
 for point in [a,b]:bridge=bridge+mf.Manifold.sphere(.50,64).translate(point.tolist())
 overlap_main=abs((bridge^s).volume());overlap_fragment=abs((bridge^part).volume())
 assert overlap_main>.01 and overlap_fragment>.01,(i,overlap_main,overlap_fragment)
 bp=C/f'H6_front_decoration_bridge_{i}.stl';export(bridge,bp)
 bridges.append({'fragment':p.relative_to(B).as_posix(),'fragment_volume_mm3':float(m.volume),'closest_surface_gap_mm':float(distance[j]),'endpoints_mm':[a.tolist(),b.tolist()],'radius_mm':.5,'bridge_volume_mm3':bridge.volume(),'bridge_main_overlap_mm3':overlap_main,'bridge_fragment_overlap_mm3':overlap_fragment,'path':bp.relative_to(B).as_posix(),'sha256':sha(bp)})
 s=s+bridge+part
 print('bridge',i,bridges[-1],flush=True)
rd=export(s,OUT)
parts=rd.split(only_watertight=False)
rs=mf.Manifold(mf.Mesh64(np.asarray(rd.vertices,np.float64),np.asarray(rd.faces,np.uint64)))
excluded=rows[3:]
r={'status':'AUTHOR_REPAIR_CANDIDATE_REQUIRES_INDEPENDENT_REVIEW','authorship':'Integration agent performed this repair; generation checks are not independent acceptance.',
 'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':sources,
 'method':['Only the recorded contact-fan vertices were displaced inward by 0.005 mm.','Mesh64 roundtrip with default tolerance; no global smoothing, voxelization or tolerance-based simplification.','Whole-base coplanar union failed actual STL and is archived; this candidate retains the repaired source main boundary. Exact mechanical-region preservation requires independent checks.','Two explicit 1 mm diameter capsule bridges join the two real small decoration pieces.','Other microscopic internal/cut-boundary components remain archived in the original boundary inventory; none is silently claimed as a separate printed object.'],
 'before':before,'bridges':bridges,
 'excluded_archived_boundaries':excluded,'excluded_count':len(excluded),'excluded_signed_volume_sum_mm3':sum(x['signed_volume_mm3']for x in excluded),'excluded_abs_volume_sum_mm3':sum(abs(x['signed_volume_mm3'])for x in excluded),
 'output':{'path':OUT.relative_to(B).as_posix(),'sha256':sha(OUT),'faces':len(rd.faces),'vertices':len(rd.vertices),'volume_mm3':float(rd.volume),'center_mass_mm':rd.center_mass.tolist(),'bounds_mm':rd.bounds.tolist(),'watertight':bool(rd.is_watertight),'winding_consistent':bool(rd.is_winding_consistent),'is_volume':bool(rd.is_volume),'components':len(parts),'all_components':[{'faces':len(x.faces),'volume_mm3':float(x.volume),'watertight':bool(x.is_watertight)}for x in parts]},
 'original_base_missing_from_final_mm3':abs((bs-rs).volume()),
 'unmodified_sources':all(sha(B/x['path'])==x['sha256']for x in sources),
 'limits':['Not a whole-body static, acoustic, printing or service approval.','Added shoulder decoration bridges and restored base require independent collision checks against final rear shell, dressed arms, head and hardware.','Material, print resolution, local strength and finishing remain unverified.']}
E.write_text(json.dumps(r,indent=2)+'\n','utf8')
print(json.dumps({'before':r['before'],'output':{k:v for k,v in r['output'].items()if k!='all_components'},'original_base_missing_from_final_mm3':r['original_base_missing_from_final_mm3'],'stable':r['unmodified_sources']}),flush=True)
assert rd.is_watertight and rd.is_volume and len(parts)==1,'Actual STL roundtrip failed; candidate retained.'
