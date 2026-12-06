"""Read-only H11 saved-STEP interface audit; emits only H12 records/illustrations."""
from pathlib import Path
import sys,json,hashlib
sys.dont_write_bytecode=True
import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
P=Path(__file__).resolve().parents[2]
OUT=P/'verification/h12/fixtures';OUT.mkdir(parents=True,exist_ok=True)
def rec(p):
 p=Path(p);return {'path':p.relative_to(P).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def cyl(x,y,r,z0,z1):return cq.Workplane('XY').center(x,y).circle(r).extrude(z1-z0).translate((0,0,z0)).val()
def box(x0,y0,z0,x1,y1,z1):return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)).val()
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
manifest=P/'verification/h11/manufacturing/delivery-manifest.json'
assert rec(manifest)['sha256']=='dc7ad90a970ed7084a24203d1b458f23dc35103fa39c5bd910b19c5739b9fc56'
index=P/'mechanical/H11-panel-fixtures/current-index.json';idx=load(index)
cases=[];checks=[];sources=[rec(manifest),rec(index)]
def check(name,ok,**extra):checks.append({'name':name,'pass':bool(ok),**extra})
for case in idx['cases']:
 rp=P/case['report']['path'];assert rec(rp)['sha256']==case['report']['sha256'];d=load(rp)
 W,H,t=d['panel_size_mm'];key=d['panel']+'/'+d['orientation'];sources.append(rec(rp))
 actual={}
 for e in d['exports']:
  if e['name'] in ['monolithic_lower_nest','removable_upper_comb'] or e['role'] in ['locator','hardware','setup_shim']:
   f=P/e['step']['path'];assert rec(f)['sha256']==e['step']['sha256'];actual[e['name']]=cq.importers.importStep(str(f)).val();sources.append(rec(f))
 lower=actual['monolithic_lower_nest'];upper=actual['removable_upper_comb']
 mounts=[]
 for x,y in [(-6,-6),(W+6,-6),(-6,H+6),(W+6,H+6)]:
  inner=cyl(x,y,2.74,-21.8,-18.2);ring=cyl(x,y,2.77,-21.8,-18.2).cut(cyl(x,y,2.75,-22,-18))
  void=lower.intersect(inner).Volume();solid=lower.intersect(ring).Volume()
  check(key+f':machine_hole_{x}_{y}',void<1e-8 and abs(solid-ring.Volume())<1e-7,inner_probe_overlap_mm3=void,outer_annulus_material_mm3=solid)
  mounts.append({'xy_mm':[x,y],'actual_CAD_hole_diameter_mm':5.5,'base_z_mm':[-22,-18],'machine_bolt_selected':None,'machine_table_pattern_approved':None})
 fasteners=[]
 for x in [W*.2,W*.8]:
  pilot=cyl(x,-5,1.24,-15,2);ann=cyl(x,-5,1.27,-15,2).cut(cyl(x,-5,1.25,-16,3))
  vi=lower.intersect(pilot).Volume();ma=lower.intersect(ann).Volume()
  check(key+f':M3_pilot_{x}',vi<1e-8 and abs(ma-ann.Volume())<1e-7,void_mm3=vi,annulus_material_mm3=ma)
  uc=upper.intersect(cyl(x,-5,1.69,3.05,4.95)).Volume()
  shim=actual['measured_thickness_shim_'+str(x)];sc=shim.intersect(cyl(x,-5,1.69,2.51,2.99)).Volume()
  check(key+f':comb_shim_clearance_{x}',uc<1e-8 and sc<1e-8,upper_inner_probe_mm3=uc,shim_inner_probe_mm3=sc)
  bolt=actual['comb_M3_reference_'+str(x)];interference=bolt.intersect(lower).Volume();upper_interference=bolt.intersect(upper).Volume()
  check(key+f':reference_bolt_not_thread_approval_{x}',interference>1,reference_cylinder_intersects_untapped_material_mm3=interference)
  fasteners.append({'xy_mm':[x,-5],'intended_comb_and_actual_shim_clearance_diameter_mm':3.4,'upper_hole_probe_actual_overlap_mm3':uc,'upper_reference_fastener_actual_overlap_mm3':upper_interference,'pilot_nominal_diameter_mm':2.5,'pilot_CAD_z_mm':[-18,2.5],'base_clearance_diameter_mm':3.4,'reference_shaft_diameter_mm':3,'reference_shaft_z_mm':[-21,5],'reference_head_diameter_height_mm':[6,2],'reference_head_z_mm':[5,7],'reference_cylinder_intersects_untapped_pilot_mm3':interference,'status':'UPPER_CLEARANCE_PARTLY_REFILLED_AND_THREAD_INTERFACE_UNAPPROVED','thread_pitch_actual':None,'thread_class_actual':None,'effective_thread_engagement_actual_mm':None,'fastener_MPN':None,'torque_limit_Nm':None,'note':'Later comb-root fusion partly re-filled its intended clearance hole. Separately, the lower2.5mm pilot has no specified actual thread/insert. A reference cylinder is not a purchased fastener or approved threaded fit.'})
 locators=[]
 for i in [0,1]:
  pin=actual['locating_pin_'+str(i)];bb=pin.BoundingBox();x=(bb.xmin+bb.xmax)/2;y=(bb.ymin+bb.ymax)/2
  v=lower.intersect(cyl(x,y,.94,-t-2.9,-t-.1)).Volume()
  ring=cyl(x,y,.97,-t-2.9,-t-.1).cut(cyl(x,y,.95,-t-3,-t))
  material=lower.intersect(ring).Volume();down=pin.translate((0,0,-2.4)).intersect(lower).Volume()
  check(key+f':locator_seat_{i}',v<1e-8 and abs(material-ring.Volume())<1e-7,inner_void_probe_mm3=v,wall_annulus_mm3=material)
  seated_overlap=pin.intersect(lower).Volume()
  check(key+f':locator_seated_without_interference_{i}',seated_overlap<1e-8,actual_seated_intersection_mm3=seated_overlap)
  locators.append({'name':'round' if i==0 else 'relieved_diamond','xy_mm':[x,y],'pin_xy_size_mm':[bb.xlen,bb.ylen],'pin_z_mm':[bb.zmin,bb.zmax],'intended_seat_diameter_mm':1.9,'intended_seat_z_mm':[-t-3,-t],'actual_inner_probe_overlap_mm3':v,'actual_seated_pin_overlap_mm3':seated_overlap,'down2p4_probe_overlap_mm3':down,'nominal_insertion_mm':.5,'intended_unoccupied_depth_below_pin_mm':2.5,'intended_round_radial_clearance_mm':.025,'axial_retention_mode':None,'status':'SEAT_PARTLY_REFILLED_AND_AXIAL_RETENTION_UNDEFINED','required_action':'Re-cut the locator seat after all support unions; select a captured/shouldered locator or retained stop, then determine actual engagement depth and retention. Do not claim the present pin can freely drop: actual refilled seat blocks it. H12 adds no geometry.'})
 cases.append({'case_id':key,'source_report':rec(rp),'panel_size_mm':[W,H,t],'machine_mounts':mounts,'comb_fasteners':fasteners,'locators':locators,'nominal_shim_mm':.5,'thickness_only_shim_relation':'0.5 + actual_thickness - nominal_thickness; add actual coplanarity correction only after measurement; no torque flattening','contacts':d['contacts'],'cut_paths':d['tool_allocation']['nominal_cut_paths'],'tool_allocation':d['tool_allocation'],'flip_contract':d['flip_contract'],'measurements':None})
for c in checks:c['check_type']='POSITIVE_INTERFERENCE_OBSERVATION_NOT_APPROVAL' if ':reference_bolt_not_thread_approval_' in c['name'] else 'LIMITED_INTERFACE_GEOMETRY_REQUIREMENT'
requirements=[c for c in checks if c['check_type']=='LIMITED_INTERFACE_GEOMETRY_REQUIREMENT']
observations=[c for c in checks if c['check_type']=='POSITIVE_INTERFERENCE_OBSERVATION_NOT_APPROVAL']
write(OUT/'saved-interface-audit.json',{'status':'ACTUAL_ASSEMBLY_INTERFACE_FAILURES_PRESERVED','cases':cases,'source_bindings':sources,'checks':checks,'count':len(checks),'passed':sum(c['pass'] for c in checks),'all_checks_pass':all(c['pass'] for c in checks),'limited_interface_geometry':{'count':len(requirements),'passed':sum(c['pass'] for c in requirements),'failed':sum(not c['pass'] for c in requirements)},'interference_observations':{'count':len(observations),'observed_as_expected':sum(c['pass'] for c in observations),'not_assembly_approval':True},'build_ready':False,'hard_gates':['Locator seat was partly re-filled by support union, and there is no defined axial retainer.','Upper comb clearance was partly re-filled by root union.','M3 reference cylinders and lower tap pilots do not establish thread/insert, purchased fastener, preload or locking compatibility.'],'correction_to_initial_inference':'The initial statement that a loose pin could drop2.5mm was rejected by saved STEP intersection. Retention is still unspecified, but the current pin additionally collides with the refilled seat. Initial48/84 record and source retained in history.'})
# Dimensioned schematic based on the STEP probes above; not a revised CAD drawing.
fig,axes=plt.subplots(1,2,figsize=(11,5))
ax=axes[0];ax.add_patch(Rectangle((-2.5,-4.6),5,3,fc='#999'));ax.add_patch(Rectangle((-.95,-4.6),.95,3,fc='white'));ax.add_patch(Rectangle((-.925,-2.1),1.85,2.5,fc='#dd9a45',alpha=.7));ax.add_patch(Rectangle((0,-2.1),.925,.5,fc='red',alpha=.65));ax.annotate('Support union filled half-seat\nPresent pin intersects material',(.45,-1.8),(1.8,-3.6),arrowprops={'arrowstyle':'->'},fontsize=9);ax.set(xlim=(-3,6),ylim=(-5,.8),aspect='equal',title='A-up 1.6mm case: actual locator obstruction',xlabel='X relative pin axis mm',ylabel='Fixture Z mm')
ax=axes[1];ax.add_patch(Rectangle((-3,3),6,2,fc='#999'));ax.add_patch(Rectangle((-1.7,3),2.7,2,fc='white'));ax.add_patch(Rectangle((-1.5,3),3,2,fc='#dd9a45',alpha=.6));ax.add_patch(Rectangle((1,3),.5,2,fc='red',alpha=.65));ax.annotate('Comb root re-filled north cap\nDo not force the reference bolt',(1.25,3.5),(3,5.8),arrowprops={'arrowstyle':'->'},fontsize=9);ax.set(xlim=(-3.5,8),ylim=(2,8),aspect='equal',title='Upper comb: intended Ø3.4 hole is obstructed',xlabel='Y relative fastener axis mm',ylabel='Fixture Z mm')
fig.suptitle('H12 interface audit: actual CAD gaps, not a manufacturing instruction');fig.tight_layout();fig.savefig(P/'mechanical/H12-fixture-assembly/interface-gates.png',dpi=160);fig.savefig(P/'mechanical/H12-fixture-assembly/interface-gates.svg');plt.close(fig)
print(json.dumps({'cases':len(cases),'checks':len(checks),'passed':sum(c['pass'] for c in checks),'build_ready':False}))
