"""Author selection of the already closed main boundary; retain all eight residues.
Does not repair/voxelize/remesh the selected component.
"""
from pathlib import Path
import json,hashlib,datetime
import numpy as np,trimesh
D=Path(__file__).resolve().parents[1];B=D.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=D/'joints/construction/H6_front_few_contact_hulls_trial.stl'
assert sha(p)=='00accfa873114dba3b11f3470854f5bac21ed4cf57c0ec5acb4b3354afc1884d'
m=trimesh.load_mesh(p,process=True);parts=sorted(m.split(only_watertight=False),key=lambda x:abs(x.volume),reverse=True)
assert parts[0].is_volume and all(abs(q.volume)<1e-5 for q in parts[1:])
h=D/'history/front-final-numeric-boundaries';h.mkdir(exist_ok=True);rows=[]
for i,q in enumerate(parts[1:],1):
 f=h/('boundary%03d.stl'%i);q.export(f,file_type='stl_ascii');rows.append({'path':f.relative_to(B).as_posix(),'sha256':sha(f),'signed_volume_diagnostic_mm3':float(q.volume),'area_mm2':float(q.area),'closed':bool(q.is_volume),'faces':len(q.faces),'bounds_mm':q.bounds.tolist(),'classification':'Explicit clipping-boundary residue retained for independent localization. Signed volume of an open boundary is only a diagnostic, not material mass.'})
out=D/'joints/output/H6_front_dressed_service_final.stl'
assert not out.exists(),'Do not overwrite a published candidate'
parts[0].export(out,file_type='stl_ascii');r=trimesh.load_mesh(out,process=True)
assert r.is_volume and len(r.split(only_watertight=False))==1 and np.all(np.bincount(r.edges_unique_inverse)==2)
report={'status':'AUTHOR_CLOSED_FRONT_CANDIDATE_AWAITING_INDEPENDENT_REVIEW','source':{'path':p.relative_to(B).as_posix(),'sha256':sha(p)},'local_geometry_evidence':{'path':'mechanical/H6-body/evidence/front-few-contact-hulls-author-trial.json','sha256':sha(D/'evidence/front-few-contact-hulls-author-trial.json')},'output':{'path':out.relative_to(B).as_posix(),'sha256':sha(out),'faces':len(r.faces),'volume_mm3':float(r.volume),'center_mass_mm':r.center_mass.tolist(),'closed_single':True,'all_edges_two':True},'archived_boundaries':rows,'repair_limits':['No remeshing or smoothing during this selection; exported actual closed main unchanged.','Sleeve channels remove only new clothing. Bounded shoulder decorative edge changes have explicit actual prior-base differences, separately approved and measured.','Original pins, locks, bearing faces, microphone air paths and full finite-step arm withdrawal require hardware independent review before selection.'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(D/'evidence/front-final-author-selection.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(report['output'],flush=True)
