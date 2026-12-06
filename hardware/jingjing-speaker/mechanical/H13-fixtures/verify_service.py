"""Saved-STEP H13 author interface/service checks; not a material/preload approval."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import json,math,hashlib
import cadquery as cq
import numpy as np
from build_fixtures import P,ROOT,rec,read,write,box,cyl,hexagon,ring,screw,bounds,ov,output
V=P/'verification/h13/fixtures';V.mkdir(parents=True,exist_ok=True)
checks=[];cases=[];sources=[]
def ck(case,n,ok,**kw):checks.append(dict(case=case,name=n,pass_=bool(ok),**kw))
def overlap(a,b):
 ba,bb=bounds(a),bounds(b)
 if any(min(ba[i+3],bb[i+3])-max(ba[i],bb[i])<=1e-9 for i in range(3)):return 0.
 return ov(a,b)
def vertical_envelope(shape,z0,z1):
 b=bounds(shape);return box(b[0],b[1],z0,b[3],b[4],z1)
for source in read(ROOT/'runs/candidate01/build-index.json')['cases']:
 rp=P/source['path'];assert rec(rp)['sha256']==source['sha256'];d=read(rp);sources.append(rec(rp))
 key=d['panel']+'/'+d['orientation'];out=rp.parent/'service';out.mkdir(exist_ok=True)
 W,H,t=d['panel_size_mm'];parts={};refs={}
 for e in d['exports']:
  p=P/e['step']['path'];assert rec(p)['sha256']==e['step']['sha256'];sources.append(rec(p));parts[e['name']]=cq.importers.importStep(str(p)).val()
 for n,e in d['references'].items():
  p=P/e['path'];assert rec(p)['sha256']==e['sha256'];sources.append(rec(p));refs[n]=cq.importers.importStep(str(p)).val()
 old=read(P/d['source_bindings'][0]['path']);lower=parts['monolithic_lower_nest'];upper=parts['removable_upper_comb'];plate=parts['bottom_retaining_plate_with_feet']
 local=[]
 # Every hardware solid is checked against fixtures, components, full real router allocation.
 for n,s in parts.items():
  if n in ['monolithic_lower_nest','removable_upper_comb','bottom_retaining_plate_with_feet']:continue
  for on,ob in [('lower',lower),('upper',upper),('plate',plate),('PCB',refs['H10_panel_reference']),('components',refs['assembled_component_clearance_envelopes']),('router',refs['continuous_tool_sweeps'])]:
   v=overlap(s,ob);ck(key,'static:'+n+':'+on,v<1e-8,overlap_mm3=v)
 # Hardware/hardware contacts; only actual standardized mating thread envelopes excluded.
 for i,(n,s) in enumerate(parts.items()):
  for nn,ss in list(parts.items())[i+1:]:
   if n in ['monolithic_lower_nest','removable_upper_comb','bottom_retaining_plate_with_feet'] or nn in ['monolithic_lower_nest','removable_upper_comb','bottom_retaining_plate_with_feet']:continue
   thread=(n.startswith('comb_screw') and nn=='captured_nut_'+n.rsplit('_',1)[1]) or (nn.startswith('comb_screw') and n=='captured_nut_'+nn.rsplit('_',1)[1]) or (n.startswith('cover_screw') and nn=='cover_nut_'+n.rsplit('_',1)[1]) or (nn.startswith('cover_screw') and n=='cover_nut_'+nn.rsplit('_',1)[1])
   v=overlap(s,ss)
   if thread:local.append(dict(kind='intentional_simplified_thread_envelope_overlap',parts=[n,nn],mm3=v,thread_model_not_a_collision_qualification=True));continue
   ck(key,'pair:'+n+':'+nn,v<1e-8,overlap_mm3=v)
 # Same original 36 failing requirements, strict thresholds unchanged.
 for j,(x,y) in enumerate(d['comb_fastener_xy_mm']):
  v=ov(upper,cyl(x,y,1.69,3.05,4.95));ck(key,'IF01-original-upper-probe-'+str(j),v<1e-8,overlap_mm3=v)
  nut=parts['captured_nut_'+str(j)]
  sweep=hexagon(x,y,5.5,-35,-19.45).cut(cyl(x,y,1.25,-36,-18))
  v=ov(sweep,lower);ck(key,'nut_bottom_insertion_before_plate-'+str(j),v<1e-8,overlap_mm3=v)
  # Worst undersize nut still blocked before 30deg rotation by its real hex pocket.
  small=hexagon(x,y,5.32,-21.60,-19.45).cut(cyl(x,y,1.25,-22,-19))
  v=ov(small.rotate((x,y,0),(x,y,1),30),lower);ck(key,'nut_antirotation_min_AF-'+str(j),v>1e-5,positive_stop_overlap_mm3=v)
  # Closed plate retains the nut downward; roof stops upward.
  for dz,ob,label in [(-.16,plate,'down'),(.01,lower,'up')]:
   v=ov(nut.translate((0,0,dz)),ob);ck(key,'nut_retention_'+label+'-'+str(j),v>1e-6,stop_overlap_mm3=v)
 for l in d['locators']:
  i=l['index'];x,y=l['xy_mm'];pin=parts['locating_pin_'+str(i)]
  v=ov(lower,cyl(x,y,.94,-t-2.9,-t-.1));ck(key,'IF02-original-seat-probe-'+str(i),v<1e-8,overlap_mm3=v)
  v=ov(pin,lower);ck(key,'IF03-original-seated-pin-'+str(i),v<1e-8,overlap_mm3=v)
  # Exact prismatic vertical union for long stem + shaped flange and relieved tip.
  flange=cyl(x,y,2,-41.95,-19.95)
  if i:flange=flange.intersect(box(x-1.7,y-3,-43,x+1.7,y+3,-19))
  insertion=flange.fuse(cyl(x,y,.925,-40,-t))
  tip=cyl(x,y,.925,-t-.01,.4)
  if i:tip=tip.intersect(box(x-.7,y-2,-t-1,x+.7,y+2,1))
  insertion=insertion.fuse(tip)
  v=ov(insertion,lower);ck(key,'locator_bottom_insertion_before_plate-'+str(i),v<1e-8,overlap_mm3=v,continuous_translation_mm=20)
  for dz,ob,label in [(.06,lower,'up'),(-.06,plate,'down')]:
   v=ov(pin.translate((0,0,dz)),ob);ck(key,'locator_positive_stop_'+label+'-'+str(i),v>1e-6,stop_overlap_mm3=v)
  if i:
   v=ov(pin.rotate((x,y,0),(x,y,1),90),lower);ck(key,'diamond_key_antirotation',v>1e-4,stop_overlap_mm3=v)
  # Full guided length, not original .5mm tip insertion.
  guide=-t-(-19.9);ck(key,'guide_length-'+str(i),guide>=18,mm=guide)
 # Cover service: unscrew 4 cover bolts OFF MACHINE, plate moves straight downward 20mm.
 # Plate is wholly at/below-22; lower is at/above-22 and pins stop above-21.95.
 # Its full XY envelope is conservative; feet below never introduce upward-facing undercuts.
 pb=bounds(plate);ck(key,'plate_offmachine_vertical_release_halfspace',pb[5]<=-22+1e-7 and bounds(lower)[2]>=-22-1e-7,plate_zmax=pb[5],lower_zmin=bounds(lower)[2],travel_mm=20)
 # Washer/head/full-length at shim extremes and published washer limits; length inspection allocations explicit.
 thread_ranges=[]
 delta=[a-.5 for a in d['geometry_parameters']['shim_range_mm']]
 for j,(x,y) in enumerate(d['comb_fastener_xy_mm']):
  for dz in delta:
   for wt in [.45,.55]:
    for L in [29.7,30.3]:
     u=upper.translate((0,0,dz));under=7+dz+wt;s=screw(x,y,L,under);w=ring(x,y,7,3.2,7+dz,under)
     obstacles=[lower,plate,u,refs['assembled_component_clearance_envelopes']]
     v=max(overlap(s,o) for o in obstacles);wv=max(overlap(w,o) for o in obstacles)
     ck(key,f'comb_extreme_{j}_{dz}_{wt}_{L}',v<1e-8 and wv<1e-8,bolt_overlap=v,washer_overlap=wv)
     tip=under-L;ntop=-19.45
     for nh in [2.15,2.4]:
      nbot=ntop-nh;over=max(0,min(under,ntop)-max(tip,nbot));thread_ranges.append(dict(j=j,shim_delta=dz,washer=wt,bolt_length=L,nut_height=nh,axial_thread_overlap=over,protrusion_below_nut=nbot-tip,tip_z=tip))
      ck(key,f'full_nut_axial_thread_overlap_{j}_{dz}_{wt}_{L}_{nh}',abs(over-nh)<1e-9 and tip<nbot,overlap_mm=over,turns_geometric=over/.5,nut_chamfer_effective_flank_length_not_confirmed=True)
 # Full tool outside envelope from vendor length/diameters; drive shape matched by AF, not full Hex-Plus CAD.
 tool_exports=[]
 for j,(x,y) in enumerate(d['comb_fastener_xy_mm']):
  # union over all shim/washer states, above screw head. Rounded Hex-Plus tip internals not asserted.
  zhead=10+.5+min(delta)-.05
  allen=cyl(x,y,1.5,zhead,zhead+112.42).fuse(cyl(x,y,19.5,zhead+109,zhead+113.5))
  # .42 vertical includes max-min stack; 19.5 radius covers 18mm short arm and rod halfwidth.
  v=max(overlap(allen,o) for o in [lower,upper,plate,refs['assembled_component_clearance_envelopes'],refs['H10_panel_reference']]);ck(key,'full_L_key_swing-'+str(j),v<1e-8,overlap_mm3=v)
  tool_exports.append(output(allen,out/f'comb_L_key_full_swing_{j}.step',f'comb_L_key_full_swing_{j}','engineering_tool_envelope','Wera05027103001 overall112x18x3. Full rotational allocation; tip/HexPlus not copied; hand and torque unknown.'))
 # Cover bolts from top and nuts with Wera395 axial nutdriver from below, off machine.
 for j,(x,y) in enumerate(d['cover_fastener_xy_mm']):
  insertion=cyl(x,y,1.5,-27.5,20).fuse(cyl(x,y,2.75,-17.5,23))
  v=max(overlap(insertion,o) for o in [lower,plate,upper,refs['assembled_component_clearance_envelopes']]);ck(key,'cover_bolt_vertical_insert-'+str(j),v<1e-8,overlap_mm3=v)
  # entire OD8.1 shaft from below to underside washer (nut cavity omitted from interference; AF specified)
  nd=cyl(x,y,4.05,-149.5,-24.5).cut(hexagon(x,y,5.5,-28,-24.4)).fuse(cyl(x,y,16.5,-247.5,-149.5))
  v=max(overlap(nd,o) for o in [lower,plate,upper]);ck(key,'full_nutdriver_off_machine-'+str(j),v<1e-8,overlap_mm3=v)
  tool_exports.append(output(nd,out/f'cover_nutdriver_{j}.step',f'cover_nutdriver_{j}','engineering_tool_envelope','Wera05028230001 OD8.1x125 and handle98x33. Nominal5.5 socket; depth not published, must confirm bolt protrusion clearance. Off-machine only.'))
  topkey=cyl(x,y,1.5,-14.5,98).fuse(cyl(x,y,19.5,95.5,100))
  v=max(overlap(topkey,o) for o in [lower,plate,upper,refs['assembled_component_clearance_envelopes']]);ck(key,'cover_top_key-'+str(j),v<1e-8,overlap_mm3=v)
  # whole min/max cover bolt stack retains full min/max nut; ends clear table.
  for L in [9.8,10.2]:
   for wa in [.45,.55]:
    for wb in [.45,.55]:
     for nh in [2.15,2.4]:
      tip=-18+wa-L;nb=-24-wb-nh
      ck(key,f'cover_thread_range{j}_{L}_{wa}_{wb}_{nh}',tip<nb and tip>-32,tip_z_mm=tip,nut_bottom_z_mm=nb,table_clearance_mm=tip+32,geometric_thread_overlap_mm=nh,usable_flank_length_unknown=True)
 # Contact sections preserved exactly from immutable source patches (0.01mm interior material slabs).
 for j,c in enumerate(d['contacts']):
  x0,y0,x1,y1=c['patch_panel_xy_mm'];lo=box(x0,y0,-t-.02,x1,y1,-t-.01);up=box(x0,y0,.01,x1,y1,.02)
  lv=ov(lower,lo);uv=ov(upper,up);ck(key,'contact_'+str(j),abs(lv-lo.Volume())<1e-7 and abs(uv-up.Volume())<1e-7,lower_actual_mm3=lv,upper_actual_mm3=uv,area_mm2=c['area_mm2'],board=c['board'])
 # Same H11 component vertical-load / comb-release continuous clearance boxes, after changes.
 for c in old['component_envelopes']:
  b=c['bbox_mm'];load=box(b[0],b[1],b[2],b[3],b[4],b[5]+25);inv=box(b[0],b[1],b[2]-25,b[3],b[4],b[5])
  v=ov(lower,load);vv=ov(upper,inv)
  ck(key,'component_load_and_comb_lift:'+c['ref'],v<1e-8 and vv<1e-8,lower_loading_overlap=v,comb_lift_overlap=vv,continuous_travel_mm=25)
 for n in ['monolithic_lower_nest','removable_upper_comb','bottom_retaining_plate_with_feet']:
  for c in d['keepouts']:
   v=ov(parts[n],box(*c['bbox_mm']));ck(key,'keepout:'+n+':'+c['name'],v<1e-8,overlap_mm3=v)
 cr=[c for c in checks if c['case']==key]
 result=dict(case=key,source_report=rec(rp),checks=cr,check_count=len(cr),passed=sum(c['pass_'] for c in cr),all_pass=all(c['pass_'] for c in cr),thread_stack_ranges=thread_ranges,intentional_thread_envelope_overlaps=local,tool_exports=tool_exports,limits=['Standardized thread procurement, flank engagement/gauging and preload not established by nominal overlapping envelopes.','L-key and nutdriver external allocation uses primary manufacturer sizes; drive detail, socket depth, hand access and torque need actual setup confirmation.','Retainer/locator installation is off-machine before mounting; no underside access is claimed on installed table.','Main transient router RF exception inherited; no powering during process.'])
 write(out/'saved-service-report.json',result);cases.append(rec(out/'saved-service-report.json'));print(key,result['passed'],result['check_count'],flush=True)
write(V/'saved-service-verification.json',dict(cases=cases,source_bindings=sources,checks=checks,count=len(checks),passed=sum(c['pass_'] for c in checks),all_pass=all(c['pass_'] for c in checks),not_manufacturing_approval=True))
