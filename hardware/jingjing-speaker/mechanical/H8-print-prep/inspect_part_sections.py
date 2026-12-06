"""Deterministic, source-locked registration points and actual mesh sections.

Not a slicer, wall-thickness certificate, or production tolerance approval.
"""
from pathlib import Path
import json,hashlib,math,gc
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from process_rules import candidate_limits
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
O=ROOT/'inspection';O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
plan=load(ROOT.parent/'H7-print-prep/process-plan-19-parts.json')
native=load(PROJ/'requirements/h1e-mechanical-interface.json')
def world(board,p):return (np.asarray(native['boards'][board]['world_from_board'])@np.r_[p,1])[:3].tolist()
# Targets are meaningful mount/body locations. Their actual surface witnesses are subsequently
# found on the source triangles; none is fabricated from the whole-object bounding box.
# Each section is (world axis index, coordinate, purpose).
spec={
'P01':{'anchors':[[-30,29,97],[30,29,97],[0,-25,120]],'sections':[(2,87,'Main/USB lower access'),(2,97,'rear window and lower mount region'),(2,137,'hand/skirt hidden joint')],'features':[('rear service window lower corners',[[-33,30,88],[33,30,88]],'Track actual section edges and retained bezel; do not accept a nominal whole-width bbox.'),('USB access axis',[[12.68,22.6,77.59]],'Test actual selected plug and downward insertion path; plug not finally selected.')],'cleaning':[('rear service opening',[0,40,110],[0,-1,0]),('lower access from skirt underside',[12.68,22.6,70],[0,0,1])]},
'P02':{'anchors':[[-24,-10.5,193.5],[24,-10.5,193.5],[0,10,219.8]],'sections':[(2,225,'neck locating pins'),(1,-10.5,'female arm key/M2 root'),(2,215,'Mic/shoulder inner walls')],'features':[('neck two pins',[[-4,10,225],[4,10,225]],'Nominal Ø3, pitch8; pair must be gauged with real core pockets.'),('female arm locating sockets',[[-18,-10.5,189],[18,-10.5,189],[-18,-10.5,198],[18,-10.5,198]],'Nominal Ø2.7 female bores in fixed front; Ø2.4 male keys belong to arms. Pitch9; preserve lock bearing/service clearance.')],'cleaning':[('open rear of torso',[0,25,195],[0,-1,0]),('left microphone outer air port',world('MicLeft',[3,5.125,6.5]),'local +w'),('right microphone outer air port',world('MicRight',[3,5.125,6.5]),'local +w')]},
'P03':{'anchors':[[0,8.719321,180],[0,20.486573,211],[18,18,195]],'sections':[(2,180,'lower M2 access'),(2,211,'upper M2 access'),(2,214.5,'right shoulder release seam')],'features':[('rear screw axes',[[0,8.719321,180],[0,20.486573,211]],'Two M2 axes +Y, head seats at listed Y; keep +Y removal seam free.')],'cleaning':[('inner open side',[0,6,195],[0,1,0]),('upper screw/tool mouth',[0,26,211],[0,-1,0])]},
'P04':{'anchors':[[-30,31.319982,97],[30,31.367044,97],[0,35,131]],'sections':[(2,97,'lower cover M2 seats'),(2,131,'speaker/cover/large tail region'),(2,151.8,'upper thermal slot row'),(2,154.5,'upper thermal slot row 2'),(1,80,'enlarged tail fin section')],'features':[('four cover M2 axes',[[-30,31.319982,97],[30,31.367044,97],[-8,10.987197,158],[8,10.826881,158]],'Ø2.4 through/head clearance4.4; profile limits do not replace actual seating.'),('speaker outlet ROI',[[0,35,131]],'81 Ø2.4 holes, no paint/support; separate inspection of side thermal exits.')],'cleaning':[('inside speaker duct opening',[0,11.4,131],[0,1,0]),('lower vent inlet',[0,30,101.5],[0,1,0]),('upper shallow side exit',[4.5,20,151.8],[-1,0,0]),('upper shallow side exit 2',[4.5,20,154.5],[-1,0,0])]},
'P05':{'anchors':[[-30,28.25,97],[30,28.25,97],[8,6.75,158]],'sections':[(2,97,'lower bezel seats'),(2,158,'upper bezel seats')],'features':[('four pressure seats',[[-30,29,97],[30,29,97],[-8,7.5,158],[8,7.5,158]],'Actual seats/bores and +Y extraction surfaces, not outer bbox width.')],'cleaning':[('open ring',[0,20,120],[0,1,0])]},
'P06':{'anchors':[[-19.5,-10.5,189],[-19.5,-10.5,198],[-37,5,155]],'sections':[(0,-18,'male arm keys cross-section'),(2,193.5,'arm M2 bearing'),(2,130,'hand/skirt mating region')],'features':[('double arm male keys',[[-18,-10.5,189],[-18,-10.5,198]],'Ø2.4 male keys, pitch9; mating Ø2.7 sockets are in P02. Mask keys/shoulder bearing; use C03/C04 calibration.')],'cleaning':[('hidden sleeve root',[-19.5,-10.5,193.5],[-1,0,0])]},
'P07':{'anchors':[[19.5,-10.5,189],[19.5,-10.5,198],[37,5,155]],'sections':[(0,18,'male arm keys cross-section'),(2,193.5,'arm M2 bearing'),(2,130,'hand/skirt mating region')],'features':[('double arm male keys',[[18,-10.5,189],[18,-10.5,198]],'Ø2.4 male keys, pitch9; mating Ø2.7 sockets are in P02. Keep sleeve lace intact.')],'cleaning':[('hidden sleeve root',[19.5,-10.5,193.5],[1,0,0])]},
'P08':{'anchors':[[-13.613689,5.239105,80],[-13.613689,-12,10],[-13.613689,12,12]],'sections':[(2,78,'short/long leg sockets'),(2,74,'long socket bottom approach'),(2,15,'shoe material')],'features':[('two leg sockets',[[-13.613689,2.739105,78],[-13.613689,7.739105,76]],'Ø3.3, pitch5, short bottom76/long72, top80; end-face80.2 bridge gives .2 glue gap.')],'cleaning':[('short blind socket',[-13.613689,2.739105,80],[0,0,-1]),('long blind socket',[-13.613689,7.739105,80],[0,0,-1])]},
'P09':{'anchors':[[13.640068,5.475157,80],[13.640068,-12,10],[13.640068,12,12]],'sections':[(2,78,'short/long leg sockets'),(2,74,'long socket bottom approach'),(2,15,'shoe material')],'features':[('two leg sockets',[[13.640068,2.975157,78],[13.640068,7.975157,76]],'Ø3.3, pitch5, short bottom76/long72; real paired gauge C13/C14 required.')],'cleaning':[('short blind socket',[13.640068,2.975157,80],[0,0,-1]),('long blind socket',[13.640068,7.975157,80],[0,0,-1])]},
'P10':{'anchors':[[-4,10,220],[4,10,220],[0,-10,240]],'sections':[(2,224,'neck pockets and M2 lock'),(1,33,'rear hair locating pins'),(2,248,'internal face/neck bridge')],'features':[('neck blind sockets',[[-4,10,224],[4,10,224]],'Ø3.3, bottom228/open220; current neck lock Ø2.2/Ø4.3 with actual bearing Y2.2.'),('rear hair male keys',[[-9,33,252],[9,33,252]],'Ø3 pins,18 pitch, rear seat Y31.5.')],'cleaning':[('bottom neck openings',[0,10,220],[0,0,1]),('neck lock tool mouth',[0,-20,224],[0,1,0]),('rear lock nut slot',[-20,28.3,252],[1,0,0])]},
'P11':{'anchors':[[0,-20,264],[-23,-5,252],[-25,-18,200]],'sections':[(1,-20.45,'front magnet seat'),(2,170,'left front lock tip'),(2,175,'left front lock thin zone')],'features':[('front magnet seat',[[0,-20.45,264]],'Use measured Ø3x1 magnet and actual embedded seat; catalogue pull force is not retention acceptance.')],'cleaning':[('magnet recess',[0,-19.9,264],[0,-1,0]),('front lock inner open side',[-25,-10,200],[0,-1,0])]},
'P12':{'anchors':[[18,-.4,250.5],[24,-5,250],[25,-18,200]],'sections':[(1,-.4,'right magnet seat'),(2,170,'right front lock tip'),(2,175,'right front lock thin zone')],'features':[('right front magnet seat',[[18,-.4,250.5]],'Measured Ø2x1 magnet; partial original backing is a separate adhesive/retention risk.')],'cleaning':[('magnet recess',[18,.1,250.5],[0,-1,0]),('right lock inner open side',[25,-10,200],[0,-1,0])]},
'P13':{'anchors':[[-9,31.5,252],[9,31.5,252],[0,45,230]],'sections':[(1,33,'rear hair sockets'),(2,252,'M2 tool corridor'),(2,144,'rear hair low tip'),(2,150,'rear hair distal thin zone')],'features':[('rear hair sockets',[[-9,33,252],[9,33,252]],'Ø3.3, pitch18, pocketY31.3..34.6; nominal blind wall1.1 is not certified global minimum.'),('rear M2 tool line',[[0,37.7,252]],'Ø4.3 tool/head entry, Ø2.2 shaft; maintain actual annular bearing.')],'cleaning':[('inner rear-hair open side',[0,31,252],[0,1,0]),('rear tool outlet',[0,80,252],[0,-1,0])]},
'E01':{'anchors':[[-8,-6,165.5],[8,-6,165.5],[0,-14,131]],'sections':[(2,80.5,'paired leg key bridge'),(2,131,'speaker cup wall'),(2,165.5,'upper torso load posts')],'features':[('leg key reference',[[-13.613689,7.739105,76],[13.640068,7.975157,76]],'Ø3 keys; tip lengths match C13/C14 pair geometry.'),('speaker pocket radial section',[[0,7,131]],'Cup OD44 / driver pocketØ41; minimum intended cup rim wall1.5; actual unit maxØ40.2 and silicone collar separate.')],'cleaning':[('open speaker cup',[0,8.5,131],[0,-1,0]),('side wire gland hole',[22,2,125],[-1,0,0])]},
'E02':{'anchors':[[-13,-9,106],[13,-9,106],[0,15,104]],'sections':[(2,105.8,'Audio PCB support plane approach'),(2,108,'M3 cradle upper path'),(2,90,'Main clearance under ears')],'features':[('Audio board mount axes',[[-13,-9,106],[13,-9,106],[-13,10,106],[13,10,106]],'26x19 pitch from actual Audio holes; board-planeZ106. Measure axes/support heights, not tray width.')],'cleaning':[('tray open volume',[0,15,105],[0,-1,0])]},
'E03':{'anchors':[world('MicLeft',[3,-3.2,-4.3]),world('MicLeft',[0,4,-3.3]),world('MicLeft',[6,8,-3.3])],'sections':[],'features':[('Mic rear M2 axis',[world('MicLeft',[3,-3.2,-3.8])],'Ø2.3; localw−4.3..−3.3 pressure plate, actual B-C0G max−3.05 leaves only.25 nominal.')],'cleaning':[('small pressure plate screw opening',world('MicLeft',[3,-3.2,-4.3]),'local+w')]},
'E04':{'anchors':[world('MicRight',[3,-3.2,-4.3]),world('MicRight',[0,4,-3.3]),world('MicRight',[6,8,-3.3])],'sections':[],'features':[('Mic rear M2 axis',[world('MicRight',[3,-3.2,-3.8])],'Ø2.3; confirm pressure edge and tongue fit on actual small assembly.')],'cleaning':[('small pressure plate screw opening',world('MicRight',[3,-3.2,-4.3]),'local+w')]},
'E05':{'anchors':[[-62,-53,-17],[62,-53,-17],[-62,73,-17]],'sections':[(2,-14.45,'M2.5 pocket side entry'),(2,-1,'roof and load insert clearance')],'features':[('cover four-pocket pattern',[[-62,-53,-14.45],[62,-53,-14.45],[-62,73,-14.45],[62,73,-14.45]],'124x126 pattern; AF5.2×2.3 pocket, shankØ2.8. C16 supplies actual section, not full pattern.'),('metal ballast envelope interface',[[0,10,-2]],'150x140 interior nominal, steel146x136; inspect roof/side support without substituting resin for metal load path.')],'cleaning':[('open underside',[0,10,-17],[0,0,1]),('first nut side entry',[-55.5,-53,-14.45],[-1,0,0])]},
'E06':{'anchors':[[-62,-53,-17],[62,-53,-17],[-62,73,-17]],'sections':[(2,-18.75,'M2.5 countersink mouth'),(2,-17.55,'M2.5 cone throat'),(1,-30,'foot/tool openings cross-section')],'features':[('four cover countersinks',[[-62,-53,-19],[62,-53,-19],[-62,73,-19],[62,73,-19]],'Ø2.8 through / Ø5.2 mouth /90deg cone; actual C17 profile and metal screw flushness.'),('three steel spacer clearance holes',[[-67,-30,-18],[67,-30,-18],[0,73.5,-18]],'Ø8.7 aroundOD8 steel spacer; radial.35 shared with hole-centre and purchased-size error.'),('four root tool access',[[-5,36,-18],[5,36,-18],[-5,48,-18],[5,48,-18]],'Ø6.6 aroundcapØ5.5/washerØ6; do not introduce resin compression contact.')],'cleaning':[('open plate faces',[0,10,-19],[0,0,1])]},
}

def exact_anchor(mesh,tree,target):
 # Each recorded point lies exactly on an input triangle. Centroid-neighbour search only selects
 # a useful patch; it is not advertised as a globally certified nearest-distance measurement.
 _,ids=tree.query(target,k=min(64,len(mesh.faces)));ids=np.atleast_1d(ids)
 near=trimesh.triangles.closest_point(mesh.triangles[ids],np.tile(np.asarray(target),(len(ids),1)))
 distances=np.linalg.norm(near-np.asarray(target),axis=1);k=int(np.argmin(distances));fi=int(ids[k])
 return {'planned_target_world_mm':target,'actual_surface_point_world_mm':near[k].tolist(),'source_triangle_index':fi,'source_triangle_vertices_world_mm':mesh.triangles[fi].tolist(),'normal':mesh.face_normals[fi].tolist(),'distance_to_planned_target_mm':float(distances[k]),'method':'point on closest among64 centroid-neighbour triangles; actual point, not a global proximity certificate'}
def section(mesh,axis,value):
 normal=np.eye(3)[axis];org=normal*value
 seg=trimesh.intersections.mesh_plane(mesh,normal,org)
 dims=[i for i in range(3) if i!=axis]
 return seg,seg[:,:,dims]
results=[]
for p in plan['parts']:
 id=p['id'];source=PROJ/p['baseline']['path_from_project_root'];assert sha(source)==p['baseline']['sha256']
 m=trimesh.load_mesh(source,process=True);assert m.is_watertight
 tree=cKDTree(m.triangles_center);sp=spec[id]
 anchors=[exact_anchor(m,tree,x) for x in sp['anchors']]
 aa=np.array([x['actual_surface_point_world_mm'] for x in anchors]);rank=int(np.linalg.matrix_rank(aa[1:]-aa[0],tol=1e-6));assert rank>=2,id
 features=[]
 for j,(name,centres,note) in enumerate(sp['features']):
  features.append({'id':f'{id}-M{j+1:02}','name':name,'design_reference_coordinates_mm':centres,'actual_local_surface_witnesses':[exact_anchor(m,tree,x) for x in centres],'inspection_method':'Register on declared datum surface patches; fit actual bore/pin/seat/section. Coordinates identify the specific interface, not overall bbox. Do not interpret a point at a hole axis as a material point.','nominal_and_function':note,'measured_values':None,'production_acceptance':None})
 secs=[]
 section_specs=sp['sections']
 if not section_specs:
  # Actual Mic plate world XY/Z sections through the screw and board-edge levels.
  z0=world('MicLeft' if id=='E03' else 'MicRight',[3,-3.2,-3.8])[2]
  z1=world('MicLeft' if id=='E03' else 'MicRight',[3,5,-3.8])[2]
  section_specs=[(2,z0,'Mic screw section'),(2,z1,'Mic rear plate/PCB edge section')]
 fig,axes=plt.subplots(1,len(section_specs),figsize=(5.1*len(section_specs),5),squeeze=False)
 for j,(ax,val,purpose) in enumerate(section_specs):
  seg,s2=section(m,ax,val);out=O/f'{id}_section_{j+1:02}.npz';np.savez_compressed(out,world_segments_mm=seg)
  a=axes[0,j];a.add_collection(LineCollection(s2,colors='#156086',linewidths=.65));a.autoscale();a.set_aspect('equal');a.grid(alpha=.2)
  dims=[i for i in range(3) if i!=ax];a.set_xlabel('XYZ'[dims[0]]+' mm');a.set_ylabel('XYZ'[dims[1]]+' mm');a.set_title(f'{id}: '+purpose+f'\n{"XYZ"[ax]}={val:.3f} mm',fontsize=9)
  secs.append({'axis':'XYZ'[ax],'coordinate_mm':val,'purpose':purpose,'segment_count':len(seg),'file':out.relative_to(ROOT).as_posix(),'sha256':sha(out),'meaning':'Exact plane/triangle intersection of source STL; not a slicer layer or proof of global wall thickness.'})
 fig.suptitle('H8 actual frozen geometry sections | unprinted / process not qualified',fontsize=11)
 fig.tight_layout();png=O/f'{id}_actual_sections.png';fig.savefig(png,dpi=150);plt.close(fig)
 r={'id':id,'name_zh':p['name_zh'],'source':p['baseline'],'datum_scheme':{'type':'three non-collinear actual source-surface registration witness patches; not a fabricated plane or full ISO datum fixture','witnesses':anchors,'rank':rank,'fixture_or_scan_registration_validation':None},'features':features,'sections':secs,'section_image':{'path':png.relative_to(ROOT).as_posix(),'sha256':sha(png)},'cleaning_entries':[{'name':x[0],'planned_coordinate_mm':x[1],'direction':x[2],'current_status':'identified design access; connected drain/vent under final build orientation NOT yet slicer-proven'} for x in sp['cleaning']],'source_boundary_mesh':{'watertight':bool(m.is_watertight),'winding_consistent':bool(m.is_winding_consistent),'surface_connected_components':len(trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy'))},'candidate_limits':candidate_limits(),'coupon_refs':p['coupon_ids']+(['C16','C17','C18','C19','C20'] if id in ['E05','E06'] else []),'paint_mask':p['paint_mask'],'orientation_candidate':p['orientation_candidate'],'support_candidate':p['supports'],'new_drains_authorized':False,'speaker_chamber_drain_prohibition':id in ['E01','P04'],'actual_inspection_results':None}
 dump(O/f'{id}_inspection.json',r);results.append(r)
 print(id,'anchors',len(anchors),'features',len(features),'sections',len(secs),flush=True)
 del m,tree;gc.collect()
report={'status':'REAL_SOURCE_REGISTRATION_AND_SECTION_EVIDENCE_NOT_SLICE_RELEASE','part_count':len(results),'parts':results,'source_plan_sha256':sha(ROOT.parent/'H7-print-prep/process-plan-19-parts.json'),'official_tolerance_source':{'path_from_project':'verification/h7/sources/jlc-process-source-manifest.json','sha256':sha(PROJ/'verification/h7/sources/jlc-process-source-manifest.json')},'limits':['No production parts, slicer supports, layer island/cup/peel simulation or manufacturing process approval.','No geometry changes, hollowing or drainage holes applied.','Each point has actual source triangle evidence; design axis points remain explicitly distinct from material witnesses.','Local profile reference +/-0.2 is only a review trigger. Functional acceptance requires independently established measured operating min/max, not the nominal CAD coupon variant; paired-axis error also consumes clearance.','A single closed boundary does not prove wash reachability, drainage in the proposed orientation or absence of print-time suction cups.','19 final numerical production acceptance bands remain supplier/sample-dependent; do not fill them with nominal CAD values.']}
dump(ROOT/'part-inspection-plan.json',report)
print('19-part actual section/inspection proposal complete')
