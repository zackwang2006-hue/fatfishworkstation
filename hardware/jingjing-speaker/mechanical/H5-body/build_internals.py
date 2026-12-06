"""H5 slim mechanical candidate; true-size CAD plus placed ECAD body envelopes.
No routed-board, tolerance, acoustic, thermal or manufacturing release is implied.
"""
from pathlib import Path
import cadquery as cq, numpy as np, json, hashlib, math,sys
BASE=Path(__file__).resolve().parent;H=BASE.parents[1]
R=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else BASE;R.mkdir(exist_ok=True,parents=True);O=R/'internals';O.mkdir(exist_ok=True)
I=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else H/'requirements/h1d-mechanical-interface.json';E=json.loads(I.read_text(encoding='utf-8-sig'))
main_dz=E['boards']['MainPower']['world_from_board'][2][3]-85
audio_dz=E['boards']['AudioFrontEnd']['world_from_board'][2][3]-104.5
parts=[]; checks=[]
def box(w,d,h,p):return cq.Workplane('XY').box(float(w),float(d),float(h)).translate(tuple(float(v) for v in p)).val()
def bb(lo,hi):return box(*(np.array(hi)-lo),(np.array(hi)+lo)/2)
def yc(x,z,a,b,r):return cq.Workplane(cq.Plane(origin=(x,a,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(b-a).val()
def zc(x,y,a,b,r):return cq.Workplane('XY',origin=(x,y,a)).circle(r).extrude(b-a).val()
def xc(y,z,a,b,r):return cq.Workplane(cq.Plane(origin=(a,y,z),xDir=(0,1,0),normal=(1,0,0))).circle(r).extrude(b-a).val()
def hx(x,z,a,b,af):return cq.Workplane(cq.Plane(origin=(x,a,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(b-a).val()
def hz(x,y,a,b,af):return cq.Workplane('XY',origin=(x,y,a)).polygon(6,af/math.cos(math.pi/6)).extrude(b-a).val()
def add(n,s,kind='polymer',rho=1.15,color=(.025,.055,.11),role='physical',note=''):
 s=s.clean(); assert s.isValid() and len(s.Solids())==1,(n,len(s.Solids()))
 cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.05,angularTolerance=.1)
 q=cq.importers.importStep(str(O/(n+'.step'))).val();assert q.isValid() and len(q.Solids())==1
 c=s.Center();b=s.BoundingBox();parts.append(dict(name=n,shape=s,kind=kind,role=role,density=rho,volume_mm3=s.Volume(),mass_g=s.Volume()*rho/1000,com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],color=color,note=note));return s

# Real, placed board solids. Bodies are conservative package XY boxes extruded by
# the individually sourced/allocated heights, not photorealistic device models.
for name,b in E['boards'].items():
 if name not in ['MainPower','AudioFrontEnd']:continue # Mic rigid shapes live inbuild_harness, never duplicate as rotated AABBs.
 if b['world_from_board'] is None:continue
 T=np.array(b['world_from_board']);t=b['thickness'];w,d=b['size']
 def world(v):return (T@np.r_[v,1])[:3]
 outline=b.get('outline_local_mm',[[0,0],[w,0],[w,d],[0,d]])
 pl=cq.Plane(origin=tuple(world([0,0,-t])),xDir=tuple(T[:3,0]),normal=tuple(T[:3,2]))
 s=cq.Workplane(pl).polyline(outline).close().extrude(t).val()
 for x,y in b['holes']:
  p=world([x,y,0]);s=s.cut(zc(p[0],p[1],p[2]-t-.1,p[2]+.1,b['hole_diameter']/2))
 add('PCB_'+name,s,'FR4',1.85,(.025,.22,.12),note='Native revision'+E['revision']+'; real outline/holes; copper and routing not represented.')
 for c in b['components']:
  if c['dnp']:continue
  x0,y0,x1,y1=c['body_xy_mm'];z0,z1=c['allocated_body_z_mm']
  if z1<=z0:continue # Copper testpoints have no raised body; retain native records.
  p=np.array([world([x,y,z]) for x in [x0,x1] for y in [y0,y1] for z in [z0,z1]])
  add('ENV_'+name+'_'+c['ref'],bb(p.min(0),p.max(0)),'component_proxy',1.9,(.12,.14,.18),'allocated_component_envelope',f"{c['code']}; exact native placement; box footprint + individual allocated height. Not a certified vendor3D model.")

# Fixed side rails lie outside the50mm Main outline and the54mm service corridor.
frame=None
for sg in [-1,1]:
 rail=box(3,6,35,(sg*28,9,97.5))
 # Main-board pillars and side-entered nylon nuts; all material in RF area is polymer.
 for y in [-11,21]:
  post=zc(sg*21,y,78+main_dz,83.4+main_dz,3.2)
  bridge=box(8,6.4,2.5,(sg*25.5,y,81.75+main_dz))
  # A narrow side rail links both feet without crossing under the USB or module.
  link=box(3,35.2,2.5,(sg*28,5,81.75+main_dz))
  rail=rail.fuse(post).fuse(bridge).fuse(link)
  rail=rail.cut(zc(sg*21,y,77.8+main_dz,83.6+main_dz,1.4)).cut(hz(sg*21,y,79+main_dz,81.2+main_dz,5.2))
  rail=rail.cut(box(8,5.5,2.2,(sg*24,y,80.1+main_dz)))
 # Rear cradle attachments stay outside the board; removable ears leave this gap free.
 for z in [91,107]:
  rail=rail.fuse(yc(sg*28,z,6,12,3))
  rail=rail.cut(yc(sg*28,z,5.5,12.2,1.2)).cut(hx(sg*28,z,8,10,4.2))
  rail=rail.cut(box(7,2,4.9,(sg*30.5,9,z)))
 # Lower cover bosses;R3 allows theM2 nut while preserving a54mm centre opening.
 rail=rail.fuse(yc(sg*30,97,6,27.5,3)).fuse(box(4,6,6,(sg*29,9,97)))
 rail=rail.cut(yc(sg*30,97,5.9,27.7,1.2)).cut(hx(sg*30,97,23.7,25.5,4.2))
 rail=rail.cut(box(6,1.8,4.9,(sg*32,24.6,97)))
 # Upper tapered side ribs to the cup; reserve the rear side for the cover duct.
 # Ribs touch the cup sides atY-8..-3, not the driver grille or front sound path.
 pl=cq.Plane(origin=(0,-8,0),xDir=(1,0,0),normal=(0,1,0))
 poly=[(sg*26.5,110),(sg*29.5,110),(sg*24,140),(sg*19.5,140),(sg*23.5,113)]
 rib=cq.Workplane(pl).polyline([(x,-z) for x,z in poly]).close().extrude(5).val()
 rail=rail.fuse(box(3,17,4,(sg*28,0.5,112))).fuse(rib)
 frame=rail if frame is None else frame.fuse(rail)

# Acoustic cup shares a front cross member with the rails. Driver rear cavity
# remains separate from the electronics vents; actual rim/terminal dimensions TBD.
cup=yc(0,131,-14,8.5,22)
cup=cup.cut(yc(0,131,-12,4.5,19.6)).cut(yc(0,131,4.5,8.7,20.5))
# Gland route in front lower quadrant: prototype seal is a separate required part.
cup=cup.cut(xc(2,125,18,23,1.9))
frame=frame.fuse(cup)
for x in [-8,8]:
 # Top cover nuts are carried by this transverse polymer rib, not decorative cloth.
 frame=frame.fuse(box(20,4,5,(0,-6,154))).fuse(yc(x,158,-8,6,3)).fuse(box(6,4,6,(x,-6,155)))
 frame=frame.cut(yc(x,158,-8.2,6.2,1.2)).cut(hx(x,158,2.2,4,4.2))
 frame=frame.cut(box(6,1.8,4.9,(x+(3 if x>0 else -3),3.1,158)))
 # Actual torso load path: posts rise above old cover axes, M2 tips stopZ162.
 frame=frame.fuse(zc(x,-6,160,166,3.5))
 frame=frame.cut(zc(x,-6,161.8,166.2,1.2)).cut(hz(x,-6,162,164,4.2))
 frame=frame.cut(box(4.9,5,2,(x,-3.5,163)))
add('H4_01_fixed_inner_carrier_cup',frame,note='Load path: stand -> removable rear cradle -> fourM2 -> side rails -> board/cup/cover. Requires source skin-to-fixed-lip joining. Acoustic cup terminal gland and driver rim seals conditional.')

# Removable rear cradle carries both M3 stand ears and the Audio tray. Remove it
# as one unit BEFORE lifting Main, eliminating the old obstruction atX+/-21.
cradle=box(34.8,27,1.5,(0,.5,99.75+audio_dz))
for sg in [-1,1]:
 ear=box(9,6,22,(sg*21,15,99))
 ear=ear.fuse(box(7,6,22,(sg*28,15,99))).fuse(box(3,31,3,(sg*18,2.5,100.5+audio_dz)))
 for z in [94,104]:
  ear=ear.cut(yc(sg*21,z,11.9,18.2,1.7)).cut(hx(sg*21,z,12.1,15,5.8))
  ear=ear.cut(box(7,2.9,6.8,(sg*24.2,13.55,z)))
 for z in [91,107]:ear=ear.cut(yc(sg*28,z,11.8,18.2,1.2))
 ear=ear.cut(yc(sg*30,97,11.8,18.2,3.3)) # fixed cover post passes through with0.3mm radial gap
 cradle=cradle.fuse(ear)
for x in [-13,13]:
 for y in [-9,10]:
  cradle=cradle.fuse(zc(x,y,99+audio_dz,102.9+audio_dz,2.5)).cut(zc(x,y,98.8+audio_dz,103.1+audio_dz,1.1))
  cradle=cradle.cut(hz(x,y,99.1+audio_dz,100.9+audio_dz,4.2)).cut(box(6,4.9,1.8,(x+(2.5 if x>0 else -2.5),y,100+audio_dz)))
# Retain thePAMSO8 body clearance afterMain is raised; do not move the load-bearingM3axes.
for ref in ['U5','C23']:
 pa=next(p for p in parts if p['name']=='ENV_MainPower_'+ref);lo=np.array(pa['bounds_mm'][0])-.3;hi=np.array(pa['bounds_mm'][1])+.3
 assert hi[2]<90,'Lowpart relief would approach thelowestM3bore; redesign is required'
 lo[1]=min(lo[1],-20.) # Rearward extraction: fixed low parts travel toward -Y in tray coordinates.
 cradle=cradle.cut(bb(lo,hi))
# Continue the two Main rear head clearances through the tray's withdrawal path.
# These narrow x strips do not weaken the M2 attachment bores at x+/-28.
for x in [-21,21]:
 cradle=cradle.cut(bb([x-2.55,-20,84+main_dz],[x+2.55,23.55,86.6+main_dz+.3]))
add('H4_02_removable_audio_stand_cradle',cradle,note='Detach stand and fourM2 cradle screws; withdraw this entire Audio tray/ear unit rearward. Continuous underside tracks clear Main rear nylon heads and U5/C23 during withdrawal, not only at installed position. Main cannot lift with this installed. Local material/thread preload and strength remain unqualified.')

metal=(.42,.45,.50);nylon=(.72,.74,.76)
for x in [-8,8]:
 add(f'H5_16_torso_M2nut_{x}',hz(x,-6,162.2,163.8,4).cut(zc(x,-6,162.1,163.9,1)),'steel',7.9,metal,note='AF4x1.6 capturednut inserted fromrear+Y beforefronttorso tab seating; exactgrade/stock pending.')
 screw=zc(x,-6,162,168,1).fuse(zc(x,-6,168,170,1.9)).cut(hz(x,-6,168.8,170.1,1.5))
 add(f'H5_17_torso_M2x6_{x}',screw,'steel',7.9,metal,note='Torso tab166..168 seats onpost166. M2x6 tip162 gives full1.6mm nut engagement, clear of oldcoverYaxis158. Preplacehead beforetorso closure;3.2mm uppertoolpass permits1.5mm hexrod but NOT3.8mm screwhead. Removehead via separated rear torso; physical torque/strength unknown.')
for sg in [-1,1]:
 for y in [-11,21]:
  add(f'H4_10_main_nylon_nut_{sg}_{y}',hz(sg*21,y,79.1+main_dz,81.1+main_dz,5).cut(zc(sg*21,y,78.9+main_dz,81.3+main_dz,1.25)),'nylon',1.15,nylon,note='M2.5 nylon nut allocation; material/grade unqualified.')
  screw=zc(sg*21,y,77+main_dz,85+main_dz,1.25).fuse(zc(sg*21,y,85+main_dz,86.6+main_dz,2.25)).cut(box(5,.7,.9,(sg*21,y,86.25+main_dz)))
  add(f'H4_11_main_nylon_screw_{sg}_{y}',screw,'nylon',1.15,nylon,note='M2.5x8 nylon; named AccuSFP-M2.5-8-V2-N head4.5x1.6 slot0.7x0.8 reference. Nominal nut overlap2mm, actual threaded length/grade and stock not confirmed. Offset slotted tool required at front pair.')
 for z in [91,107]:
  add(f'H4_12_cradle_nut_{sg}_{z}',hx(sg*28,z,8.1,9.7,4).cut(yc(sg*28,z,8,9.8,1)),'steel',7.9,metal)
  add(f'H4_13_cradle_M2x10_{sg}_{z}',yc(sg*28,z,8,18,1).fuse(yc(sg*28,z,18,20,1.9)),'steel',7.9,metal,note='Allocated socket screw head3.8x2, exact SKU not purchased.')
for x in [-13,13]:
 for y in [-9,10]:
  add(f'H4_14_audio_nut_{x}_{y}',hz(x,y,99.2+audio_dz,100.8+audio_dz,4).cut(zc(x,y,99.1+audio_dz,100.9+audio_dz,1)),'nylon',1.15,nylon,note='Nonmetallic allocation to avoid nearby antenna. Exact item and retention strength unqualified.')
  add(f'H4_15_audio_M2x6_{x}_{y}',zc(x,y,98.5+audio_dz,104.5+audio_dz,1).fuse(zc(x,y,104.5+audio_dz,106.5+audio_dz,1.9)),'nylon',1.15,nylon,note='M2x6 nylon allocated geometry; actual head,drive,thread length andgrade not frozen.')

driver=yc(0,131,4.5,11,20.1)
add('REF_H4_speaker_max_envelope',driver,'driver_proxy',1.5,(.18,.18,.19),'allocated_driver_envelope','Maximum40.2x6.5; actual basket, contact rim, terminal bend andT/S unknown. Use as collision envelope, not validated mount.')
add('H4_30_driver_front_gasket',yc(0,131,11,11.4,19.8).cut(yc(0,131,10.9,11.5,18.6)),'silicone',1.15,(.12,.12,.14),note='Compressed0.4mm face seal; safe rim contact conditional on actual driver.')
add('H4_32_driver_radial_sleeve',yc(0,131,4.5,8.5,20.5).cut(yc(0,131,4.4,8.6,20.1)),'silicone',1.15,(.12,.12,.14),note='0.4mm radial sleeve; cup minimum side wall1.5mm. Actual driver frame geometry/seal retention remains unverified.')
gland=xc(2,125,18.3,22.4,1.9)
for z in [124.3,125.7]:gland=gland.cut(xc(2,z,18.2,22.5,.5))
add('H5_31_speaker_two_wire_gland',gland,'silicone',1.15,(.1,.1,.1),note='H5 side-entry cup glandOD3.8,axis+X,centreY2/Z125,two1.0mm bores1.4mm apart;matchesAWG28 maxOD1.0 pair. Frontcupwall restored. Silicone web0.4mm and exact compression/material/airtightness require prototype;not an acoustic seal pass.')

# Exact-volume mechanical checks and conservative component box interference.
allp=parts.copy()
for p in json.loads((BASE/'support/cad-report.json').read_text())['parts']:
 p=dict(p);p['shape']=cq.importers.importStep(str(BASE/'support/output'/(p['name']+'.step'))).val();p['role']='physical';allp.append(p)
collisions=[]
for i,a in enumerate(allp):
 for b in allp[i+1:]:
  # Body vs same PCB contacts are mounting intent; PCB solids have real holes.
  if a['name'].startswith('ENV_') and b['name'].startswith('ENV_'):continue
  ba=np.array(a['bounds_mm']);bc=np.array(b['bounds_mm'])
  if np.any(np.minimum(ba[1],bc[1])-np.maximum(ba[0],bc[0])<1e-5):continue
  v=a['shape'].intersect(b['shape']).Volume()
  if v>.01:collisions.append({'a':a['name'],'b':b['name'],'volume_mm3':v,'envelope_screen':a['role']!='physical' or b['role']!='physical'})
assy=cq.Assembly(name='H5_compact_internal_candidate')
for p in parts:assy.add(p['shape'],name=p['name'],color=cq.Color(*p['color']))
assy.save(str(O/'H5_internal_assembly.step'))
rep=dict(revision='H5-P0',native_source=str(I.relative_to(H)),native_source_sha256=hashlib.sha256(I.read_bytes()).hexdigest(),parts=[{k:v for k,v in p.items() if k!='shape'} for p in parts],nominal_intersections=collisions,status='CANDIDATE_NOT_FAB_RELEASE',limits=['RetainedH4 partIDs preserve mechanical identity;H5 carrier has new side-entry2-wire gland and2verticaltorso fixingposts.','Component envelopes include individually stated allocations; not certified vendor solids.','Source character skin and microphone mounts validated separately.','No physical acoustic/thermal/RF/strength or tolerance approval.','Removable rear cradle must come out before Main service.'])
(R/'internals-report.json').write_text(json.dumps(rep,indent=2),encoding='utf-8')
print(json.dumps({'parts':len(parts),'intersections':collisions}),flush=True)
