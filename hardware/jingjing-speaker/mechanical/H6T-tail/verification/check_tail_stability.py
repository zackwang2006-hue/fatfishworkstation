"""Reuse frozen H6 budgets; replace only changedP04 mass/COM and finishing COM box."""
from pathlib import Path
import argparse,json,hashlib,copy,datetime,math
import numpy as np,trimesh
from scipy.spatial import ConvexHull
B=Path(__file__).resolve().parents[3];R=Path(__file__).resolve().parents[1];O=R/'verification'
ap=argparse.ArgumentParser();ap.add_argument('--revision',required=True);ap.add_argument('--sha',required=True);a=ap.parse_args();rev=a.revision
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();src=[]
def read(p):src.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});return json.loads(p.read_text('utf8'))
p=R/('output/H6T_P04_tail_enlarged_'+rev+'.stl');assert sha(p)==a.sha;src.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1
f=B/'verification/h6/final-H6-stability-independent.json';base=read(f);index=read(B/'mechanical/H6-body/skin/current-print-parts.json')
freeze=read(B/'verification/h6/final-review-freeze-manifest.json');assert next(x['sha256']for x in freeze['files']if x['path']==f.relative_to(B).as_posix())==sha(f)
prior=next(x for x in base['actual_CAD_entries']if x['name']=='H6_rear_cover_final');rho=prior['density_assumption_g_cm3'];mass=float(m.volume*rho/1000);ratio=mass/prior['mass_g']
boxes=np.array([m.bounds if x['id']=='P04'else x['bounds_mm']for x in index['print_parts']]);whole=np.array([boxes[:,0].min(0),boxes[:,1].max(0)])
poly=np.array(base['feet_point_xy_mm']);poly=poly[ConvexHull(poly).vertices];ground=base['ground_world_z_mm'];lever=base['force_world_z_mm']-ground
def ratio_min(d,z,lo,hi):
 r=0.
 for _ in range(200):
  massv=np.where(d-r*z>=0,lo,hi);new=float(massv@d/(massv@z))
  if abs(new-r)<1e-13:return new
  r=new
 raise RuntimeError('ratio did not converge')
cases=[];budgets={}
for mode,q0 in base['budgets'].items():
 q=copy.deepcopy(q0);changes=[]
 for row in q:
  if row['id']=='H6_rear_cover_final':
   row['mass_g']=[v*ratio for v in row['mass_g']];row['com_mm']=[[float(v),float(v)]for v in m.center_mass];changes.append(row['id'])
  if row['id']=='new_print_finishing_and_joint_adhesive':row['com_mm']=[[float(x),float(y)]for x,y in zip(*whole)];changes.append(row['id'])
 assert 'H6_rear_cover_final'in changes;budgets[mode]=q
 lo=np.array([x['mass_g'][0]for x in q]);hi=np.array([x['mass_g'][1]for x in q]);com=np.array([x['com_mm']for x in q]);edges=[]
 for pa,pb in zip(poly,np.roll(poly,-1,axis=0)):
  e=pb-pa;n=np.array([e[1],-e[0]])/np.linalg.norm(e);xy=np.stack([com[:,i,int(n[i]>=0)]for i in [0,1]],1);d=n@pa-xy@n;z=com[:,2,1]-ground;mv=np.where(d>=0,lo,hi)
  edges.append({'edge_mm':[pa.tolist(),pb.tolist()],'tip_threshold_N':float(mv@d*9.80665/1000/lever),'min_tilt_deg':math.degrees(math.atan(ratio_min(d,z,lo,hi))),'incline10_margin_mm':ratio_min(d-z*math.tan(math.radians(10)),np.ones_like(d),lo,hi)})
 cases.append({'case':mode,'changed_budget_rows_only':changes,'mass_interval_g':[float(lo.sum()),float(hi.sum())],'min_tip_threshold_N':min(x['tip_threshold_N']for x in edges),'min_tilt_deg':min(x['min_tilt_deg']for x in edges),'min_incline10_margin_mm':min(x['incline10_margin_mm']for x in edges),'edges':edges})
gate=next(x for x in cases if x['case']=='all20_zero_unweighed_lower');oldgate=next(x for x in base['cases']if x['case']=='all20_zero_unweighed_lower')
out={'scope':'ChangedP04 only mass/COM update,unchanged S6/PCB/other print parts use frozen H6 budgets','source_bindings':src,'old_P04':prior,'new_P04':{'volume_mm3':float(m.volume),'mass_g':mass,'density_assumption_g_cm3':rho,'COM_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist()},'mass_delta_g':mass-prior['mass_g'],'CAD_nominal_total_g':base['actual_CAD_nominal_g']+mass-prior['mass_g'],'finishing_0to20g_COM_box_mm':whole.tolist(),'budgets':budgets,'cases':cases,'force_world_Z_mm':base['force_world_z_mm'],'ground_Z_mm':ground,'three_feet_xy_mm':poly.tolist(),'old_gate':oldgate,'gate':{'min_tip_threshold_N':gate['min_tip_threshold_N'],'required_N':1.5,'incline10_margin_mm':gate['min_incline10_margin_mm'],'passed_under_assumptions':gate['min_tip_threshold_N']>=1.5 and gate['min_incline10_margin_mm']>0},'limits':base['limits']+['Shape/self-intersection and attachment qualification are independent gates; a stable numerical mass budget does not validate the tail mesh.'],'all_sources_stable':all(sha(B/x['path'])==x['sha256']for x in src),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
dest=O/(rev+'-stability-independent.json');assert not dest.exists();dest.write_text(json.dumps(out,indent=2)+'\n','utf8');print(json.dumps({'mass_delta_g':out['mass_delta_g'],'gate':out['gate'],'stable':out['all_sources_stable']}),flush=True)
