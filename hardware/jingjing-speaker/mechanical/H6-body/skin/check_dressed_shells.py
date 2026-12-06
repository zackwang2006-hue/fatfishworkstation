from geometry_core import *
from triangle_prism_trial import tr
B=R.parent;out=R/'evidence';records=[]
def load(p):return mm(trimesh.load_mesh(p))
frontp=O/'H6_front_torso_dressed.stl';q=load(frontp);before=q.volume();air=[]
for a in json.loads((H/'evidence/H5-microphone-interface-tight.json').read_text())['placements']:
 T=np.array(a['board_local_to_world'])
 for lo,hi,r in [(1.249,1.651,.7),(1.65,2.901,1.6),(2.9,10.,1.)]:
  air.append(mf.Manifold.cylinder(hi-lo,r,r,64).translate([3,5.125,lo]).transform(T[:3,:]))
air=mf.Manifold.batch_boolean(air,mf.OpType.Add);q=q-air;p=O/'H6_front_torso_dressed_airways.stl';tr(q).export(p)
cutrecord={'original':str(frontp.relative_to(R)),'original_sha256':sha(frontp),'airway_removed_mm3':float(before-q.volume()),'output':str(p.relative_to(R)),'sha256':sha(p),'method':'After all garment/bridge fusion, subtract exact continuous MEMS entry -> boot cavity -> exterior throat along frozen microphone board axes. Throat extends to w10 to exit all source clothing, not a blind bore.'};(E/'dressed-front-airway-cut.json').write_text(json.dumps(cutrecord,indent=2))
parts=[p,O/'H6_rear_torso_dressed.stl',O/'H6_curved_cover_with_waist_decor.stl']
obs=[]
for report,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('neck-hardware-report.json','neck-hardware'),('torso-hardware-report.json','torso-hardware'),('cover-hardware-report.json','cover-hardware')]:
 rp=B/report
 if not rp.exists():continue
 for a in json.loads(rp.read_text())['parts']:
  if a.get('role')=='integrated_shell_construction_feature':continue
  f=B/folder/(a['name']+'.stl')
  if f.exists():obs.append(f)
obs += [B/'arm-joints/output'/f'H6_{s}_arm_two_key_M2.stl'for s in ['Left','Right']]
obs += [O/(n+'.stl')for n in ['H6_face_neck_pair_ready','H6_bang_leftlock_pair_ready','H6_right_frontlock_pair_ready','H6_rear_hair_service_candidate','H6_skirt_art_integrated_candidate']]
obs += [H/'output/H5_removable_curved_bezel.stl']
loaded=[]
for p in obs:
 m=trimesh.load_mesh(p);loaded.append((p,m.bounds,mm(m)))
for p in parts:
 m=trimesh.load_mesh(p);a=mm(m);hits=[]
 for fp,bb,b in loaded:
  if np.any(m.bounds[0]>bb[1])or np.any(m.bounds[1]<bb[0]):continue
  inter=a^b;v=float(inter.volume())
  if v>.01:
   hits.append({'other':str(fp),'sha256':sha(fp),'volume_mm3':v,'bounds_mm':tr(inter).bounds.tolist()})
 for fp in parts:
  if fp==p:continue
  b=load(fp);v=float((a^b).volume())
  if v>.01:hits.append({'other':str(fp),'sha256':sha(fp),'volume_mm3':v})
 rec={'path':str(p.relative_to(R)),'sha256':sha(p),'closed':bool(m.is_volume),'components':len(m.split(only_watertight=False,repair=False)),'hits':hits};records.append(rec);print(p.stem,len(hits),[(Path(x['other']).stem,round(x['volume_mm3'],3))for x in hits],flush=True)
(E/'dressed-shells-initial-static.json').write_text(json.dumps({'status':'EXACT_STATIC_SCREEN_NOT_ASSEMBLY_RELEASE','parts':records,'obstacle_count':len(obs),'threshold_mm3':.01},indent=2))
