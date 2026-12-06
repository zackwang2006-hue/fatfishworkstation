"""Build a reproducible headless assembly script from the prior audited renderer, without changing H4."""
from pathlib import Path
import json,numpy as np,trimesh,hashlib,shutil,sys
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';D=R.parent
for old,new in [('SKIN_H4_curved_perforated_cover_with_duct','H5_curved_perforated_cover_with_duct'),('SKIN_H4_fixed_curved_lip_with_seats','H5_removable_curved_bezel')]:
 target=R/'output'/(new+'.stl')
 if not target.exists():shutil.copy2(H4/'skin/output'/(old+'.stl'),target)
own=['H5_skirt_shell_clearance','H5_torso_front_integrated_clearance','H5_torso_rear_clearance','H5_curved_perforated_cover_with_duct','H5_removable_curved_bezel']
rows=[];arrays={}
for i,n in enumerate(own):
 p=R/'output'/(n+'.stl');m=trimesh.load_mesh(p,process=True);assert m.is_volume,n;key=f'mesh_{i}';arrays[key+'_v']=m.vertices;arrays[key+'_f']=m.faces;rows.append({'name':n,'key':key,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist(),'role':'physical_print_part_candidate','source_coverage':('Skirt structural foundation Z76..164'if 'skirt_shell'in n else'central torso structural foundation Z164..220; separate decorative arms and legs excluded'if 'torso_'in n else'rear removable service closure')})
np.savez_compressed(R/'input/final_physical_shell_meshes.npz',**arrays);(R/'input/final_physical_shell_meshes.json').write_text(json.dumps(rows,indent=2))
s=(H4/'skin/assemble_H4.py').read_text();s=s.replace("s.name='H4_slim_integrated_review_candidate'","s.name='H5_closed_body_review_candidate'")
s=s.replace("(EVI/'microphone-front-pair-interface.json')","(EVI/'H5-microphone-interface-tight.json')")
s=s.replace("p+no*.0015","p+no*.001")
start=s.index("   M=np.array(m['board_local_to_world']);origin=");end=s.index('\n else:',start);s=s[:start]+s[end:]
s=s.replace("83.3],[25.3,25.3,95.3]","85.3],[25.3,25.3,97.3]").replace("101],[16.3,13.3,107.5]","102.5],[16.3,13.3,109.]")
s=s.replace("[21.98,27.9,84]","[21.98,27.9,88]").replace("[-6,24.95,84]","[-6,24.95,88]")
s=s.replace("[-19,19.85,45]","[-19,19.25,45]")
s=s.replace("profile=[(90.8,32),(102,32),(110,29),(132,24)","profile=[(87.8,32.6),(102,32.6),(106,31.8),(110.4,31.8),(113,28.6),(132,24)")
decor='''# Separate the actual central rear Body decoration as an editable removable reference;
# this preserves its original UV and does not label its thin artist surface printable.
derived_decor=[];body=next(o for o in chars if o['source_object']=='Body');bm=bmesh.new();bm.from_mesh(body.data)
for z in [180.,211.]:
 p=Vector((0,0,z/1000));planes=[(Vector((0,0,0)),Vector((0,-1,0))),(Vector((0,.06,0)),Vector((0,1,0)))]
 for a in np.linspace(0,2*np.pi,48,endpoint=False):
  n=Vector((math.cos(a),0,math.sin(a)));planes.append((p+n*.0022,n))
 cut(bm,planes)
for co,no in [(Vector((0,0,.164)),Vector((0,0,1))),(Vector((0,0,.22)),Vector((0,0,1))),(Vector((0,.00525,0)),Vector((0,1,0)))]:bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-8,plane_co=co,plane_no=no)
profiledata=np.load(ROOT/'input/torso_radial_profile.npz');rr=profiledata['radius'];zz=profiledata['z']
def rear_piece(f):
 p=f.calc_center_median()*1000
 if p.z<164 or p.z>220 or p.y<5.25:return False
 az=math.atan2(p.y-5,p.x)%(2*math.pi)*180/math.pi;i=int(az);q=(p.z-164)/.5;k=min(len(rr)-2,max(0,int(q)));t=q-k;rad=(rr[k,i]*(1-t)+rr[k+1,i]*t)*(1-(az-i))+(rr[k,(i+1)%360]*(1-t)+rr[k+1,(i+1)%360]*t)*(az-i)
 return math.hypot(p.x,p.y-5)<=rad+.85
back=bm.copy();bmesh.ops.delete(back,geom=[f for f in back.faces if not rear_piece(f)],context='FACES');bmesh.ops.delete(bm,geom=[f for f in bm.faces if rear_piece(f)],context='FACES')
for bb in [bm,back]:
 loose=[v for v in bb.verts if not v.link_faces]
 if loose:bmesh.ops.delete(bb,geom=loose,context='VERTS')
bm.to_mesh(body.data);bm.free();me=bpy.data.meshes.new('H5_rear_Body_original_UV');back.to_mesh(me);back.free()
for mat in body.data.materials:me.materials.append(mat)
o=bpy.data.objects.new('H5_Body_rear_decorative_layer',me);s.collection.objects.link(o);o['source_parent']='Body';o['role']='decorative_unclosed_reference';o['note']='Actual source mesh separated to follow rear service part; artwork print thickness/attachment pending.';derived_decor.append(o)
'''
s=s.replace('def material(name,color):',decor+'\ndef material(name,color):')
# H4 fixed-source files are read-only fallbacks for unchanged rear-cover fasteners.
s=s.replace("path=CAD/report_rel;report=json.loads(path.read_text());", "path=CAD/report_rel;folderbase=CAD\n if not path.exists():path=CAD.parent/'H4-slim'/report_rel;folderbase=CAD.parent/'H4-slim'\n report=json.loads(path.read_text());")
s=s.replace("  o=stl(CAD/folder/(row['name']+'.stl'));", "  if row['name'].endswith('_MIC_front_cradle'):continue\n  o=stl(folderbase/folder/(row['name']+'.stl')); ")
s=s.replace("('cover-hardware-report.json','cover-hardware')]", "('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]")
if '--variant'in sys.argv:s=s.replace('path=CAD/report_rel;folderbase=CAD','path=CAD/report_rel;folderbase=CAD\n if report_rel in [\'internals-report.json\',\'harness-report.json\']:folderbase=CAD/\'variants/main87-audio106\';path=folderbase/report_rel')
start=s.index("for name in ['SKIN_H4_curved_perforated_cover_with_duct'");end=s.index("layer=cover.data.uv_layers.new",start)
s=s[:start]+'''ownrows=json.loads((ROOT/'input/final_physical_shell_meshes.json').read_text());owndata=np.load(ROOT/'input/final_physical_shell_meshes.npz');shells=[]
for row in ownrows:
 me=bpy.data.meshes.new(row['name']);me.from_pydata((owndata[row['key']+'_v']/1000).tolist(),[],owndata[row['key']+'_f'].tolist());me.update();o=bpy.data.objects.new(row['name'],me);s.collection.objects.link(o);o['role']=row['role'];o['physical_scale']=1.;o['source_stl_sha256']=row['sha256'];o.data.materials.append(navy);parts.append(o);shells.append(o)
cover=bpy.data.objects['H5_curved_perforated_cover_with_duct'];''' +s[end:]
s=s.replace("'H4_COMPACT_REAL_WINDOW_FULL_PART_ASSEMBLY_REVIEW_NOT_PRINT_RELEASE'","'H5_CLOSED_STRUCTURAL_SUBSET_ASSEMBLY_REVIEW_NOT_MANUFACTURE_RELEASE'")
s=s.replace("H4-source-assembly.json","H5-source-assembly.json").replace("H4_FULL_COMPACT_ASSEMBLY_READY","H5_BODY_ASSEMBLY_READY").replace("H4_RENDER_READY","H5_RENDER_READY")
s=s.replace("report['mic_pose_input_sha256']=", "report['physical_shell_parts']=ownrows\nreport['mic_pose_input_sha256']=")
start=s.index(";report['removable_frame_repair_sha256']");end=s.index('\n# Studio',start);s=s[:start]+s[end:]
s=s.replace("for o in chars+[cover]:o.hide_render=inside","for o in chars+derived_decor+[cover,bpy.data.objects['H5_skirt_shell_clearance'],bpy.data.objects['H5_torso_rear_clearance']]:o.hide_render=inside")
s=s.replace("render('H4_front',28);render('H4_rear',155);render('H4_side',90);render('H4_internal',-28,True)","render('H5_front',28);render('H5_rear',155);render('H5_side',90);render('H5_internal',155,True)")
s=s.replace("for o in chars+[cover]:o.hide_render=False","for o in chars+derived_decor+shells:o.hide_render=False")
s=s.replace('for o in chars+parts:o.hide_set(False);o.select_set(True)','for o in chars+derived_decor+parts:o.hide_set(False);o.select_set(True)')
s=s.replace("report['physical_shell_parts']=ownrows","report['derived_decoration_parts']=[{'name':o.name,'source':'Body','role':'decorative_unclosed_reference','vertices':len(o.data.vertices),'faces':len(o.data.polygons)}for o in derived_decor]\nreport['physical_shell_parts']=ownrows")
s=s.replace("Jingjing_H4_slim_review_candidate","Jingjing_H5_closed_body_review_candidate")
s=s.replace('h1c-mechanical-interface.json','h1d-mechanical-interface.json')
s=s.replace("'Closed service cover/lip/duct are real solids; other source joins, leg attachment and cavity finishing remain production tasks.'","'Five structural shell parts are independently closed candidates; artist face/hair/arms/legs remain unclosed decoration references, not watertight by association.'")
s=s.replace("'Mic clip retention, material/tolerance, full acoustic/thermal/RF/strength tests remain pending.'","'Mic front cradles are integrated into the structural front torso; actual screw retention, material/tolerance, acoustic/thermal/RF/strength testing still pending.'")
(R/'assemble_H5.py').write_text(s);print('ASSEMBLY_SCRIPT_READY',len(s),len(rows))
