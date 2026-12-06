"""Physical, hidden two-key leg bridges fused to the existing load carrier."""
from pathlib import Path
import cadquery as cq,json,hashlib,shutil,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1];OLD=R.parent/'H5-body';O=R/'joints/output';O.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
oldname='H4_01_fixed_inner_carrier_cup';name='H6_01_carrier_with_leg_keys'
source=OLD/'internals'/(oldname+'.step');base=cq.importers.importStep(str(source)).val();solid=base
def zc(x,y,z0,z1,r):return cq.Workplane('XY',origin=(x,y,z0)).circle(r).extrude(z1-z0).val()
keys=[];bridges=[];feature_shapes=[]
for side,x,y in [('Right',13.6400682,5.4751571),('Left',-13.6136887,5.2391054)]:
 x0,x1=(x-2.5,29.)if x>0 else(-29.,x+2.5)
 bridge=cq.Workplane('XY').box(x1-x0,8.2,2.4).edges('|Z').fillet(.35).translate(((x1+x0)/2,y,81.4)).val()
 solid=solid.fuse(bridge);feature_shapes.append(bridge);bridges.append({'side':side,'bounds_mm':[[x0,y-4.1,80.2],[x1,y+4.1,82.6]],'attachment':'Actual union with carrier side rail X+/-28 atY6..12; no external skirt bulge.'})
 for kind,dy,z0,pocket0 in [('front_short',-2.5,76.2,76.),('rear_long',2.5,72.2,72.)]:
  pin=zc(x,y+dy,z0,80.3,1.5);solid=solid.fuse(pin);feature_shapes.append(pin)
  keys.append({'name':side+'_'+kind,'side':side,'x_mm':x,'y_mm':y+dy,'pin_diameter_mm':3,'pin_tip_z_mm':z0,'pin_root_z_mm':80.2,'receiving_hole_diameter_mm':3.3,'receiving_hole_z_range_mm':[pocket0,80.],'nominal_radial_glue_gap_mm':.15,'nominal_pin_tip_gap_mm':.2,'nominal_end_face_glue_gap_mm':.2})
solid=solid.clean();assert solid.isValid()and len(solid.Solids())==1
for ext in ['step','stl']:cq.exporters.export(solid,str(O/(name+'.'+ext)),**({'tolerance':.025,'angularTolerance':.08}if ext=='stl'else{}))
read=cq.importers.importStep(str(O/(name+'.step'))).val();assert read.isValid()and len(read.Solids())==1
def manifold(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32))),m.bounds
# Keep the original acoustic/interface triangulation. Re-tessellating the entire
# exact BREP changed coincident polygon contact phases at remote seals, so this
# printable union adds only the true new features to the frozen physical STL.
original_STL=OLD/'internals'/(oldname+'.stl');original_m,_=manifold(original_STL);m=original_m
for i,shape in enumerate(feature_shapes):
 construction=R/'joints/construction';construction.mkdir(exist_ok=True)
 p=construction/('construction_leg_key_feature_'+str(i)+'.stl');cq.exporters.export(shape,str(p),tolerance=.025,angularTolerance=.08);q,_=manifold(p);m=m+q
assert m.status()==mf.Error.NoError and len(m.decompose())==1
lost=abs((original_m-m).volume());assert lost<1e-5,lost
raw=m.to_mesh();outmesh=trimesh.Trimesh(vertices=raw.vert_properties[:,:3],faces=raw.tri_verts,process=False);assert outmesh.is_volume
outmesh.export(O/(name+'.stl'));bounds=outmesh.bounds
inputs=[{'path':original_STL.relative_to(H).as_posix(),'sha256':sha(original_STL),'retained_original_solid_volume_loss_mm3':lost}];hits=[];tiny=[]
for rp,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]:
 p=R/rp;d=json.loads(p.read_text());inputs.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)})
 for row in d['parts']:
  if row['name']in[oldname,name]or row.get('role')=='integrated_shell_construction_feature':continue
  bb=np.array(row['bounds_mm'])
  if(np.minimum(bounds[1],bb[1])-np.maximum(bounds[0],bb[0])<=1e-5).any():continue
  part=R/folder/(row['name']+'.stl');q,_=manifold(part);v=abs((m^q).volume())
  if v>.01:hits.append({'name':row['name'],'intersection_mm3':v})
  elif v>1e-7:tiny.append({'name':row['name'],'intersection_mm3':v})
for n in ['H5_skirt_shell_clearance','H5_torso_front_integrated_clearance','H5_torso_rear_clearance','H5_curved_perforated_cover_with_duct','H5_removable_curved_bezel']:
 p=OLD/'skin/output'/(n+'.stl');q,bb=manifold(p);inputs.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)});v=abs((m^q).volume())
 if v>.01:hits.append({'name':n,'intersection_mm3':v})
 elif v>1e-7:tiny.append({'name':n,'intersection_mm3':v})
c=solid.Center();b=solid.BoundingBox()
report={'status':'CANDIDATE_NOT_APPLIED'if hits else'APPLIED_ACTUAL_FUSED_LEG_KEY_CARRIER','source':{'path':source.relative_to(H).as_posix(),'sha256':sha(source)},'native_interface_unchanged':True,'new_part_name':name,'bridges':bridges,'keys':keys,'original_volume_mm3':base.Volume(),'new_volume_mm3':solid.Volume(),'added_volume_mm3':solid.Volume()-base.Volume(),'static_intersections_over_0p01_mm3':hits,'tiny_intersections':tiny,'inputs':inputs,'new_STEP_sha256':sha(O/(name+'.step')),'new_STL_sha256':sha(O/(name+'.stl')),'limits':['Frontshort/rearlong geometry is based on real leg-wall screen; glue cure, adhesion, shrinkage and breaking load untested.','Carrier is a one-piece reprint with integrated bridges. Do not print old carrier plus separate overlaid bridge objects.','Selected main-board removal path needs independent retest; nominal static clearance alone is insufficient.','Source skirts and artwork are separate, and final decorative geometry still needs joint review.']}
(R/'evidence/leg-carrier-static-screen.json').write_text(json.dumps(report,indent=2),encoding='utf8')
assert not hits,hits
history=R/'history/leg-key-carrier-before-modification';history.mkdir(parents=True,exist_ok=True)
for rp in ['internals-report.json','harness-report.json']:
 p=R/rp;target=history/(sha(p)[:12]+'-'+p.name)
 if not target.exists():shutil.copy2(p,target)
for ext in ['step','stl']:
 p=R/'internals'/(oldname+'.'+ext)
 if p.exists():
  assert p.resolve().is_relative_to(R.resolve())and history.resolve().is_relative_to(R.resolve());shutil.move(str(p),str(history/p.name))
 shutil.copy2(O/(name+'.'+ext),R/'internals'/(name+'.'+ext))
p=R/'internals-report.json';d=json.loads(p.read_text());row=next(q for q in d['parts']if q['name']in[oldname,name]);row.update(name=name,volume_mm3=solid.Volume(),mass_g=solid.Volume()*row['density']/1000,com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],note='H6 derived fixed carrier with physical side-rail leg bridges and two keys per leg. H5 body / electronics poses unchanged. Full original acoustic cup and PCB mount geometry retained.')
d['H6_leg_key_derivation']={'source_H5_report_sha256':sha(OLD/'internals-report.json'),'evidence':'evidence/leg-carrier-static-screen.json','replaced_part':oldname,'new_part':name};p.write_text(json.dumps(d,indent=2),encoding='utf8')
p=R/'harness-report.json';d=json.loads(p.read_text())
for v in d['base_report_inputs']:
 if (R/v['report']).exists():v['sha256']=sha(R/v['report'])
d['H6_geometry_reuse_note']='Wire and FFC meshes remain byte-identical to H5; report input bindings updated to H6 carrier / support and independently checked for intersection.';p.write_text(json.dumps(d,indent=2),encoding='utf8')
contract={'revision':'H6-double-dowel-leg-interface-01','units':'mm','bridge_part':name,'carrier_source_STEP_sha256':sha(O/(name+'.step')),'pin_definitions':keys,'receiving_part_owner':'H6 skin printable legs','assembly':'Dry-fit both asymmetric-length pins; apply compatible adhesive to blind-hole walls and end plane; seat with0.2mm nominal end-plane glue gap atZ80..80.2. Adhesive type, cure and strength pending.','wall_evidence':'mechanical/H6-body/skin/evidence/leg-double-dowel-rear-long-wall-screen.json'}
(H/'requirements/h6-leg-mount-interface.json').write_text(json.dumps(contract,indent=2),encoding='utf8')
print(json.dumps({'added_volume_mm3':report['added_volume_mm3'],'collisions':hits,'tiny':tiny,'keys':keys}),flush=True)
