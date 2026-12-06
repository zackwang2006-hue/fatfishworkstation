"""Actual-source straight access probes and per-feature wash/vent limitations.

These sampled air paths are not fluid simulation, drain qualification or slicer cup analysis.
No character surface is changed and no drain is added to the speaker chamber.
"""
from pathlib import Path
import json,hashlib,gc,sys,warnings
observed_warnings=[]
warnings.showwarning=lambda message,category,filename,lineno,file=None,line=None: observed_warnings.append({"message":str(message),"category":category.__name__,"file":filename,"line":lineno})
import numpy as np
import trimesh
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
OUT=ROOT/'cleaning-access';OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
plan=read(ROOT/'part-inspection-plan.json');native=read(PROJ/'requirements/h1e-mechanical-interface.json')
def w(b,p):return (np.asarray(native['boards'][b]['world_from_board'])@np.r_[p,1])[:3].tolist()
# For a blind pocket, stop short of its designed bottom; access must use the same mouth
# for both liquid and air. That limitation is never relabelled as two independent drains.
routes={
'P01':[('electronic bay via rear window',[0,50,115],[0,8,115],1,'open shell, rotate to drain through rear opening; USB opening is secondary only')],
'P02':[('open torso rear',[0,30,195],[0,8,195],1,'open rear; separately flush two narrow Mic ducts'),('left Mic skin channel',w('MicLeft',[3,5.125,2.91]),w('MicLeft',[3,5.125,6.6]),.1,'Ø2 skin throat; preserve stepped air path; do not paint or ream blindly'),('right Mic skin channel',w('MicRight',[3,5.125,2.91]),w('MicRight',[3,5.125,6.6]),.1,'same narrow duct restriction')],
'P03':[('rear panel inner opening',[0,0,195],[0,10,195],.5,'inner side remains open before assembly; tool recesses separately rinse')],
'P04':[('speaker duct centre',[0,10,131],[0,16,131],.25,'clean open inner duct before attaching driver; no new chamber drain'),('upper side thermal slot 1',[4.5,20,151.8],[0,20,151.8],.1,'design-location probe only; actual curved lateral route is separately source-verified in H6/H6T'),('upper side thermal slot 2',[4.5,20,154.5],[0,20,154.5],.1,'same shallow side exit, actual location depends on curved surface')],
'P05':[('open ring',[0,0,125],[0,50,125],1,'ring is open; four screw bores remain narrow features')],
'P06':[('arm M2 nut side entry',[-21.25,-6.9,193.5],[-21.25,-10.5,193.5],.1,'real open nut pocket, not the solid locating pins'),('arm M2 through bore',[-14,-10.5,193.5],[-22.6,-10.5,193.5],.1,'open before actual nut/screw assembly')],
'P07':[('arm M2 nut side entry',[21.25,-6.9,193.5],[21.25,-10.5,193.5],.1,'real open nut pocket, not solid locating pins'),('arm M2 through bore',[14,-10.5,193.5],[22.6,-10.5,193.5],.1,'open before actual nut/screw assembly')],
'P08':[('short leg blind socket',[-13.6136887,2.7391054,80.1],[-13.6136887,2.7391054,76.1],.1,'Ø3.3; stop .1 before floor; invert for flushing'),('long leg blind socket',[-13.6136887,7.7391054,80.1],[-13.6136887,7.7391054,72.1],.1,'Ø3.3×8 depth; no second opening')],
'P09':[('short leg blind socket',[13.6400682,2.9751571,80.1],[13.6400682,2.9751571,76.1],.1,'Ø3.3; same mouth for fluid/air'),('long leg blind socket',[13.6400682,7.9751571,80.1],[13.6400682,7.9751571,72.1],.1,'Ø3.3×8; flush and inspect floor')],
'P10':[('left neck blind socket',[-4,10,219.9],[-4,10,227.9],.1,'Ø3.3×8, not a connected double-drain'),('right neck blind socket',[4,10,219.9],[4,10,227.9],.1,'same'),('neck screw through channel',[0,-20,224],[0,14.4,224],.1,'Ø4.3 entrance/Ø2.2 bore; mask paint and remove trapped wash liquid before cure')],
'P11':[('front magnet pocket',[0,-19.8,264],[0,-20.9,264],.05,'blind magnet pocket; rinse/dry before adhesive, do not use catalogue pull-force as bond acceptance')],
'P12':[('right magnet pocket',[18,.2,250.5],[18,-.85,250.5],.05,'blind pocket/partial backing; actual adhesive gap and support require coupon test')],
'P13':[('left rear hair blind socket',[-9,31.2,252],[-9,34.5,252],.1,'Ø3.3×3.3; same mouth vent'),('right rear hair blind socket',[9,31.2,252],[9,34.5,252],.1,'same'),('rear screw through channel',[0,80,252],[0,29.3,252],.1,'Ø4.3 tool channel/Ø2.2 bore; no support scars on bearing')],
'E01':[('open voice cup',[0,8.6,131],[0,-11.8,131],.5,'large driver mouth is the wash entrance before assembly; forbidden to drill a new chamber drain'),('existing side wire opening',[23,2,125],[18,2,125],.1,'existing sealed cable route only; do not widen without seal review')],
'E02':[('open removable tray',[0,24,104],[0,4,104],.5,'open tray; nut slots/board seats require local rinse and dry inspection')],
'E03':[('left pressure plate M2 bore',w('MicLeft',[3,-3.2,-4.4]),w('MicLeft',[3,-3.2,-3.2]),.1,'Ø2.3 through, not an added escape hole')],
'E04':[('right pressure plate M2 bore',w('MicRight',[3,-3.2,-4.4]),w('MicRight',[3,-3.2,-3.2]),.1,'same')],
'E05':[('base large open underside',[0,10,-18],[0,10,-2.1],1,'open underside, no new hollowing'),('M2.5 nut pocket side inlet',[-55.5,-53,-14.45],[-62,-53,-14.45],.15,'actual side entry; do not block with supports or leave uncured resin under roof')],
'E06':[('cover countersink',[-62,-53,-19.1],[-62,-53,-16.9],.15,'Ø2.8 through + countersink; plate has no hidden hollowing'),('foot spacer bore',[-67,-30,-19.1],[-67,-30,-16.9],.2,'Ø8.7 through; no resin load-bearing contact intended')],
}
for side in [-1,1]:
    for z in [189,198]:
        routes['P02'].append((f'arm female locating bore side{side} z{z}',[side*19.8,-10.5,z],[side*15.6,-10.5,z],.1,'actual Ø2.7 bore; same mouth wash/vent, paired pin fit separate'))
results=[]
for p in plan['parts']:
    if len(sys.argv)>1 and p['id'] not in sys.argv[1:]:
        results.append(read(OUT/f"{p['id']}_cleaning.json"));continue
    source=PROJ/p['source']['path_from_project_root'];assert sha(source)==p['source']['sha256']
    m=trimesh.load_mesh(source,process=True);assert m.is_watertight
    rr=[]
    for name,a,b,r,note in routes[p['id']]:
        a=np.array(a,dtype=float);b=np.array(b,dtype=float);d=b-a;length=np.linalg.norm(d);d/=length
        e=np.eye(3)[int(np.argmin(np.abs(d)))];u=np.cross(d,e);u/=np.linalg.norm(u);v=np.cross(d,u)
        starts=[a]+[a+r*(u*np.cos(t)+v*np.sin(t)) for t in np.linspace(0,2*np.pi,8,endpoint=False)]
        starts=np.asarray(starts);dirs=np.tile(d,(len(starts),1))
        loc,ray,tri=m.ray.intersects_location(starts,dirs,multiple_hits=True)
        allhits=[]
        for point,ri,fi in zip(loc,ray,tri):
            dist=float((point-starts[ri])@d)
            if 1e-5<dist<length-1e-5:allhits.append({'ray':int(ri),'distance_mm':dist,'point_world_mm':point.tolist(),'source_triangle':int(fi)})
        inside_start=m.contains(starts).tolist();inside_end=m.contains(starts+d*length).tolist()
        blocked=sorted(set([x['ray'] for x in allhits]+[i for i,x in enumerate(inside_start) if x]+[i for i,x in enumerate(inside_end) if x]))
        rr.append({'name':name,'start_world_mm':a.tolist(),'end_world_mm':b.tolist(),'length_mm':length,'sample_ring_radius_mm':r,'sample_ray_count':9,'blocked_sample_rays':blocked,'actual_intersections':allhits,'starts_inside_material':inside_start,'ends_inside_material':inside_end,'result':'SAMPLED_STRAIGHT_PATH_CLEAR' if not blocked else 'DESIGN_ROUTE_NOT_VERIFIED_REQUIRES_LOCAL_REVIEW','cavity_access_note':note,'qualification':'Nine sampled rays only; not swept-cylinder clearance, fluid flow, blind-floor cleanliness or whole-cavity certification.'})
    item={'id':p['id'],'source':p['source'],'boundary_topology':p['source_boundary_mesh'],'topology_interpretation':'One connected watertight boundary was read; no separate sealed inner boundary was enumerated. This alone does not certify washability, drain orientation, self-intersection or print-layer cup behaviour.','probes':rr,'candidate_cleaning_protocol':['Print separately, before hardware/adhesive/paint assembly. Use only wash chemistry/time and cure schedule approved for selected resin SKU.','Orient named open mouths down in repeated drain rotations; flush small blind pockets through the same opening and inspect their floors. Air cannot be assumed to vent independently through a blind bore.','Dry fully by supplier process before post-cure/adhesive; no specified pressure/time is invented.','Mask Mic/voice/thermal passages, locating seats, nut pockets and bearing surfaces during paint.'],'drain_holes_added':False,'speaker_chamber_new_holes_forbidden':p['id'] in ['P04','E01'],'pending':['Final slicer orientation, support contacts, layer islands/cups and trapped-resin analysis.','Supplier approval of narrow through/blind features; generic hollow-part escape-hole guidance is not satisfied merely by counting fastener holes.','Physical flushing/drying inspection and acceptance under selected resin/process.']}
    write(OUT/f"{p['id']}_cleaning.json",item);results.append(item)
    print(p['id'],sum(not x['blocked_sample_rays'] for x in rr),'/',len(rr),'sampled paths clear',flush=True)
    del m;gc.collect()
write(ROOT/'cleaning-access-review.json',{'status':'SOURCE_LOCKED_LOCAL_ACCESS_PROBES_NOT_WASH_OR_SLICE_RELEASE','parts':results,'source_plan_sha256':sha(ROOT/'part-inspection-plan.json'),'new_geometry_or_drain_changes':False,'numerical_warnings':observed_warnings,'warning_interpretation':'Trimesh barycentric warnings may occur on degenerate source triangles; sampled air routes are limited observations, not robust global wash qualification.'})
