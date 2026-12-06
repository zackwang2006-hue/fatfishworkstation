"""Every frozen artistic component has a traceable physical/paint/reference disposition."""
from geometry_core import *
inv=json.loads((E/'frozen-artwork-inventory.json').read_text());trim=json.loads((E/'remaining-trim-coverage.json').read_text())['parts'];paint={(x['source'],x['component'])for x in trim if 'path'not in x};rows=[]
def classify(name,i,b):
 if name=='Head':
  if i==0:return ['head_core'],'physical closed face plus painted source eyes/mouth; invisible internal surface retired'
  if i in[1,2]:return ['front_bang_leftlock'],'physical headband/frill fused to removable front module'
  if i==3:return ['rear_hair'],'physical right head bow fused to rear module'
  return ['face_paint_texture'],'source eye/mouth/eyelash alpha cards or tiny head trim represented by visible-surface paint, not solidified independent geometry'
 if name=='Body':
  if i in[5,11,22]:return ['left_leg_shoe'],'physical source leg/shoe/strap closed and fused; paired locating pockets'
  if i in[4,10,23]:return ['right_leg_shoe'],'physical source leg/shoe/strap closed and fused; paired locating pockets'
  if i in[14,17]:return ['left_arm'],'physical hand/forearm joined to sleeve via internal wrist return'
  if i in[15,16]:return ['right_arm'],'physical hand/forearm joined to sleeve via internal wrist return'
  if (name,i)in paint:return ['garment_paint_finish'],'sub-.4mm or <.05mm2 source detail retained as paint/finish reference, not unsupported free solid'
  if i==1:return ['head_core','torso_front','torso_rear'],'neck above220 closes head core; lower invisible anatomy under clothing retired; visible surface carried by dressed torso where applicable'
  if i>=24:
   x=np.mean(np.array(b)[:,0]);return (['left_arm']if x<-24 else['right_arm']if x>24 else['torso_front','torso_rear']),'finite inward detail united to corresponding physical garment; hidden overlaps cleared'
  return ['torso_front','torso_rear','left_arm','right_arm','head_core'],'source garment clipped at arm-root and collar planes and fused to corresponding physical shells; source outer triangles/UV remain paint reference'
 if name=='Spring_59_skirt':
  if (name,i)in paint:return ['garment_paint_finish'],'tiny source finishing reference'
  return ['skirt','rear_cover'],'finite skirt/apron/frill merged with original electronics shell; rear lower hem fragment assigned to removable cover; hidden hand/leg/service clearance cut explicitly'
 if 'ribbon'in name or 'whale_tail'in name:return ['torso_rear','rear_cover'],'physical waist decoration split at Z163.85..164.15 natural service seam: upper bow fused to rear torso, lower tails/whale to removable cover. No unsupported seam bridge. Original source faces remain paint reference; hidden fit and continuous screw passages cut explicitly.'
 if name=='H5_Body_rear_decorative_layer':return ['torso_front','torso_rear'],'derived H5 rear garment strip finite-thickened; fixed shoulder wings assigned front, central service strip rear; not an additional source Body mass allowance'
 if 'hair'in name.lower():return ['front_bang_leftlock','right_frontlock','rear_hair','torso_rear'],'finite inward hair source; spatial union split into four service groups. Hidden lower rear fragments01..06 could not retain a reliable physical root after real wire/service cuts and are explicitly rear-surface paint references (root-authorized), with every failed source solid retained. Tiny chest flecks and sub-.4mm tip residue are finish references; no original open-hair mass added.'
 return ['unresolved_reference'],'NOT_COVERED_NEEDS_EXPLICIT_REVIEW'
for row in inv['rows']:
 raw=next(x for x in j['meshes']if x['source']==row['source']);m=trimesh.Trimesh(d[raw['key']+'_vertices'].copy(),d[raw['key']+'_faces'].copy(),process=True);m.merge_vertices(digits_vertex=5);cs=sorted(m.split(only_watertight=False),key=lambda c:c.area,reverse=True)
 assert len(cs)==row['components'],(row['source'],len(cs),row['components'])
 for i,c in enumerate(cs):
  targets,disposition=classify(row['source'],i,c.bounds.tolist());finger=hashlib.sha256(np.asarray(c.vertices,dtype='<f8').tobytes()+np.asarray(c.faces,dtype='<i8').tobytes()).hexdigest()
  rows.append({'source':row['source'],'source_key':row['key'],'source_raw_geometry_sha256':row['raw_sha256'],'component_index':i,'component_geometry_sha256':finger,'area_mm2':float(c.area),'bounds_mm':c.bounds.tolist(),'logical_destinations':targets,'disposition':disposition,'source_art_added_mass_g':0})
report={'status':'COMPLETE_COMPONENT_ACCOUNTING_NOT_A_PRINT_QUALIFICATION','source_npz_sha256':sha(H/'evidence/final_H5_source_meshes_mm.npz'),'source_readback_sha256':sha(H/'evidence/final-H5-readback.json'),'inventory_sha256':sha(E/'frozen-artwork-inventory.json'),'source_mesh_count':len(inv['rows']),'component_count':len(rows),'indexing':'Frozen inventory convention: trimesh3D raw process=True, merge_vertices(digits_vertex=5), split(only_watertight=False, default repair), sort area descending. Each exact component vertex/face array is separately hashed; source fingerprint and explicit dimensions disambiguate indices. Construction cleaned mesh uses6 digits and is recorded in each generator; left source leg IDs are[5,11,22],right[4,10,23].','material_accounting':'Retire all old open Body/Head/Hair/art mass rows. Count unique actual closed print-parts manifest once, plus explicit magnet/metal hardware. Paint/reference geometry contributes no separate solid mass.','source_outer_geometry_policy':'Frozen art reference vertex/face/UV arrays are not edited. Physical inward-return solids differ at hidden joints, service gaps, finite bridges and recorded small machining chips. No claim every source point remains on physical outer boundary.','rows':rows};(E/'source-component-coverage.json').write_text(json.dumps(report,indent=2));print('SOURCE_COVERAGE',len(rows),'components',len(inv['rows']),'sources',flush=True)
