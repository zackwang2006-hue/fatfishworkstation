"""H13 only: derive complete retained fastener interfaces from frozen H11 STEP.
Nominal solid screw/nut models are envelope/minor-bore representations, not helical
thread engagement proofs. Purchased M3x0.5 pair is specified separately.
"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import json,hashlib,math,argparse
import cadquery as cq
import trimesh
P=Path(__file__).resolve().parents[2]
ROOT=Path(__file__).resolve().parent
def rec(p):
 p=Path(p);return dict(path=p.relative_to(P).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf-8')
def box(x0,y0,z0,x1,y1,z1):return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)).val()
def cyl(x,y,r,z0,z1):return cq.Workplane('XY').center(x,y).circle(r).extrude(z1-z0).translate((0,0,z0)).val()
def hexagon(x,y,af,z0,z1):return cq.Workplane('XY').center(x,y).polygon(6,af/math.cos(math.pi/6)).extrude(z1-z0).translate((0,0,z0)).val()
def ring(x,y,od,id,z0,z1):return cyl(x,y,od/2,z0,z1).cut(cyl(x,y,id/2,z0-1,z1+1))
def screw(x,y,L,under):
 return cyl(x,y,1.5,under-L,under).fuse(cyl(x,y,2.75,under,under+3)).cut(hexagon(x,y,2.5,under+1.7,under+4)).clean()
def nut(x,y,z0):return hexagon(x,y,5.5,z0,z0+2.4).cut(cyl(x,y,1.25,z0-1,z0+4))
def bounds(s):
 b=s.BoundingBox();return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def ov(a,b):return max(0,a.intersect(b).Volume())
def output(s,path,name,role,notes=''):
 cq.exporters.export(s,str(path));cq.exporters.export(s,str(path.with_suffix('.stl')),tolerance=.015,angularTolerance=.08)
 back=cq.importers.importStep(str(path)).val();m=trimesh.load_mesh(str(path.with_suffix('.stl')),process=True)
 return dict(name=name,role=role,note=notes,step=rec(path),stl=rec(path.with_suffix('.stl')),valid=back.isValid(),solids=len(back.Solids()),STL_is_volume=bool(m.is_volume),STL_components=len(m.split(only_watertight=False)),volume_mm3=back.Volume(),bbox_mm=bounds(back))
def main(case,run):
 source=P/case['report']['path'];assert rec(source)['sha256']==case['report']['sha256'];d=read(source)
 W,H,t=d['panel_size_mm'];out=ROOT/'runs'/run/d['panel']/d['orientation'];out.mkdir(parents=True,exist_ok=True)
 if (out/'fixture-report.json').exists():raise RuntimeError('Refuse overwrite an existing candidate: '+str(out))
 parts={};roles={};sources=[rec(source)];refs={}
 for q in d['exports']:
  n=q['name'];f=P/q['step']['path'];assert rec(f)['sha256']==q['step']['sha256']
  if n in ['monolithic_lower_nest','removable_upper_comb','locating_pin_0','locating_pin_1','H10_panel_reference','assembled_component_clearance_envelopes','continuous_tool_sweeps'] or q['role']=='setup_shim':
   refs[n]=cq.importers.importStep(str(f)).val();sources.append(rec(f))
 lower=refs['monolithic_lower_nest'];upper=refs['removable_upper_comb']
 # Added bosses precede every clearance cut: no later union can refill a hole.
 for x in [W*.2,W*.8]:upper=upper.fuse(box(x-4,-9,3,x+4,-1,7))
 # Bottom service plate: four integrated feet leave external nuts above table Z=-32.
 plate=box(-12,-12,-24,W+12,H+12,-22)
 machine=[[-6,-6],[W+6,-6],[-6,H+6],[W+6,H+6]]
 for x,y in machine:plate=plate.fuse(box(x-5,y-5,-32,x+5,y+5,-23))
 coverxy=[[x,y] for x in [-6,W+6] for y in [H*.25,H*.75]]
 longxy=[[W*.2,-5],[W*.8,-5]]
 for x,y in longxy:
  upper=upper.cut(cyl(x,y,1.7,-30,12))
  lower=lower.cut(cyl(x,y,1.7,-24,5)).cut(hexagon(x,y,5.7,-23,-19.45))
  plate=plate.cut(cyl(x,y,1.8,-33,-21))
 for x,y in machine:plate=plate.cut(cyl(x,y,2.75,-33,-21))
 for x,y in coverxy:
  lower=lower.cut(cyl(x,y,1.7,-25,-16));plate=plate.cut(cyl(x,y,1.7,-33,-21))
 loc=[]
 for i in [0,1]:
  b=bounds(refs['locating_pin_'+str(i)]);x=(b[0]+b[3])/2;y=(b[1]+b[4])/2
  # Custom turned locator with milled double-D flange for antirotation of diamond.
  flange=cyl(x,y,2,-21.95,-19.95)
  pocket=cyl(x,y,2.1,-23,-19.9)
  if i==1:
   flange=flange.intersect(box(x-1.7,y-3,-22,x+1.7,y+3,-19))
   pocket=pocket.intersect(box(x-1.8,y-3,-24,x+1.8,y+3,-19))
  pin=flange.fuse(cyl(x,y,.925,-20,-t))
  tip=cyl(x,y,.925,-t-.01,.4)
  if i==1:tip=tip.intersect(box(x-.7,y-2,-t-1,x+.7,y+2,1))
  pin=pin.fuse(tip).clean()
  lower=lower.cut(cyl(x,y,.95,-23,-t+.01)).cut(pocket)
  parts['locating_pin_'+str(i)]=pin;roles['locating_pin_'+str(i)]='custom_drawing_part'
  loc.append(dict(index=i,xy_mm=[x,y],type='round' if i==0 else 'relieved_diamond_keyed',guide_diameter_mm=1.85,guide_bore_mm=1.9,guide_z_mm=[-19.9,-t],flange_diameter_mm=4,flange_z_mm=[-21.95,-19.95],pocket_z_mm=[-22,-19.9],axial_float_nominal_mm=.1,flange_width_flat_mm=None if i==0 else 3.4,pocket_flat_mm=None if i==0 else 3.6,procurement='CUSTOM MACHINED DRAWING PART, no SKU',material='Stainless steel candidate; grade/hardness/surface qualification pending'))
 parts['monolithic_lower_nest']=lower.clean();roles['monolithic_lower_nest']='fixture'
 parts['removable_upper_comb']=upper.clean();roles['removable_upper_comb']='fixture'
 parts['bottom_retaining_plate_with_feet']=plate.clean();roles['bottom_retaining_plate_with_feet']='fixture'
 for n,s in refs.items():
  if n.startswith('measured_thickness_shim'):parts[n]=s;roles[n]='setup_shim'
 for j,(x,y) in enumerate(longxy):
  for n,s in [('comb_screw_'+str(j),screw(x,y,30,7.5)),('comb_washer_'+str(j),ring(x,y,7,3.2,7,7.5)),('captured_nut_'+str(j),nut(x,y,-21.85))]:parts[n]=s;roles[n]='purchased_hardware_envelope'
 for j,(x,y) in enumerate(coverxy):
  for n,s in [('cover_screw_'+str(j),screw(x,y,10,-17.5)),('cover_top_washer_'+str(j),ring(x,y,7,3.2,-18,-17.5)),('cover_bottom_washer_'+str(j),ring(x,y,7,3.2,-24.5,-24)),('cover_nut_'+str(j),nut(x,y,-26.9))]:parts[n]=s;roles[n]='purchased_hardware_envelope'
 exports=[]
 for n,s in parts.items():
  exports.append(output(s,out/(n+'.step'),n,roles[n], 'M3x0.5 standards define thread; cylindrical major/minor envelopes intentionally overlap mating nut. Not CAD thread qualification.' if ('screw' in n or 'nut' in n) else ''))
 # Keep inherited geometry as immutable source records; do not duplicate CAM or PCB.
 references={n:rec(P/next(q['step']['path'] for q in d['exports'] if q['name']==n)) for n in ['H10_panel_reference','assembled_component_clearance_envelopes','continuous_tool_sweeps']}
 assembly=cq.Assembly()
 for n,s in parts.items():assembly.add(s,name=n,color=cq.Color(.65,.65,.68) if roles[n].startswith('purchased') else cq.Color(.25,.5,.65))
 assembly.add(refs['H10_panel_reference'],name='frozen_H10_panel',color=cq.Color(.2,.65,.35))
 assembly.add(refs['assembled_component_clearance_envelopes'],name='component_allocations',color=cq.Color(.9,.5,.2,.5))
 assembly.save(str(out/'fixture-assembly.step'))
 checks=[]
 def ck(n,ok,**kw):checks.append(dict(name=n,pass_=bool(ok),**kw))
 for e in exports:ck('readback:'+e['name'],e['valid'] and e['solids']==1 and e['STL_is_volume'] and e['STL_components']==1)
 for x,y in longxy:
  ck('IF01_full_upper_clearance:'+str(x),ov(upper,cyl(x,y,1.69,3.05,6.95))<1e-8)
  ck('new_lower_through_clearance:'+str(x),ov(lower,cyl(x,y,1.69,-19.44,2.5))<1e-8)
 for l in loc:
  x,y=l['xy_mm'];pin=parts['locating_pin_'+str(l['index'])]
  ck('IF02_seat:'+str(l['index']),ov(lower,cyl(x,y,.94,-t-2.9,-t-.1))<1e-8)
  ck('IF03_pin_seated:'+str(l['index']),ov(lower,pin)<1e-8 and ov(plate,pin)<1e-8,lower_overlap_mm3=ov(lower,pin),plate_overlap_mm3=ov(plate,pin))
 for n in ['monolithic_lower_nest','removable_upper_comb','bottom_retaining_plate_with_feet']:
  for r in ['assembled_component_clearance_envelopes','continuous_tool_sweeps']:
   v=ov(parts[n],refs[r]);ck(n+':'+r,v<1e-8,overlap_mm3=v)
 report=dict(status='AUTHOR_CANDIDATE_PENDING_FULL_SERVICE_AND_INDEPENDENT_REVIEW',panel=d['panel'],orientation=d['orientation'],panel_size_mm=d['panel_size_mm'],source_bindings=sources,references=references,exports=exports,assembly=rec(out/'fixture-assembly.step'),locators=loc,comb_fastener_xy_mm=longxy,cover_fastener_xy_mm=coverxy,machine_mount_xy_mm=machine,contacts=d['contacts'],keepouts=d['keepouts'],tool_allocation=d['tool_allocation'],flip_contract=d['flip_contract'],checks=checks,passed=sum(c['pass_'] for c in checks),count=len(checks),all_checks_pass=all(c['pass_'] for c in checks),thread_model={'type':'nominal bolt major cylinder and nut minor bore, intentionally overlapping thread zone','pair':'Accu SSCF-M3-30-A2 / SSCF-M3-10-A2 with HPN-M3-A2, M3x0.5 right hand','CAD_helical_threads':False,'physical_thread_gauge_and_preload':None},geometry_parameters={'upper_bearing_z_mm':7,'comb_underhead_nominal_z_mm':7.5,'nut_roof_z_mm':-19.45,'nut_height_nominal_mm':2.4,'bottom_plate_z_mm':[-24,-22],'feet_bottom_z_mm':-32,'upper_clearance_mm':3.4,'nut_pocket_AF_mm':5.7,'long_bolt_end_plate_clearance_mm':3.6,'cover_fastener_length_mm':10,'shim_range_mm':[.4,.6] if t==1 else [.34,.66]},limitations=['Machine mount bolt and table pattern unselected; old four Ø5.5 hole axes retained and feet added below.','No preload, strain, dust, dynamic stiffness, thread gauging or material qualification.','All source electrical/role geometry frozen.'])
 write(out/'fixture-report.json',report);print(d['panel'],d['orientation'],report['passed'],report['count'],flush=True)
 return rec(out/'fixture-report.json')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--run',default='candidate01');a.add_argument('--case');a.add_argument('--remaining',action='store_true');q=a.parse_args()
 idx=read(P/'mechanical/H11-panel-fixtures/current-index.json');result=[]
 for c in idx['cases']:
  if q.case and q.case!=c['panel']+'/'+c['orientation']:continue
  existing=ROOT/'runs'/q.run/c['panel']/c['orientation']/'fixture-report.json'
  if q.remaining and existing.exists():result.append(rec(existing));continue
  result.append(main(c,q.run))
 write(ROOT/'runs'/q.run/('build-index'+('-'+q.case.replace('/','_') if q.case else '')+'.json'),dict(cases=result))
