"""Headless, editable H3I mechanical candidates. Units mm. No manufacturing claim."""
from pathlib import Path
import cadquery as cq, numpy as np, json, math, hashlib
R=Path(__file__).resolve().parent; O=R/'output'; O.mkdir(exist_ok=True)
for d in ['step','stl']: (O/d).mkdir(exist_ok=True)
P=json.loads((R/'parameters.json').read_text()); parts=[]; checks=[]
def box(x,y,z,c): return cq.Workplane('XY').box(x,y,z).translate(c).val()
def cyl(x,y,z,r,h): return cq.Workplane('XY',origin=(x,y,z)).circle(r).extrude(h).val()
def yc(x,z,y0,y1,r):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(y1-y0).val()
def hx(x,z,y0,y1,af):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(y1-y0).val()
def rr(w,d,h,z,cy,r):return cq.Workplane('XY').box(w,d,h).edges('|Z').fillet(r).translate((0,cy,z+h/2)).val()
def fuse(ss):
 s=ss[0]
 for a in ss[1:]:s=s.fuse(a)
 return s.clean()
def add(name,s,kind,color,rho=1.15,note=''):
 s=s.clean();assert s.isValid() and len(s.Solids())==1,(name,len(s.Solids()))
 b=s.BoundingBox();c=s.Center();v=s.Volume()
 cq.exporters.export(s,str(O/'step'/f'{name}.step'));cq.exporters.export(s,str(O/'stl'/f'{name}.stl'),tolerance=.06,angularTolerance=.1)
 q=cq.importers.importStep(str(O/'step'/f'{name}.step')).val();assert q.isValid() and len(q.Solids())==1 and abs(q.Volume()-v)<max(.01,v*5e-5),(name,v,q.Volume())
 row={'name':name,'shape':s,'kind':kind,'color':color,'density_g_cm3':rho,'volume_mm3':v,'mass_estimate_g':v*rho/1000 if rho else None,'com_mm':[c.x,c.y,c.z],'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'note':note};parts.append(row);return s
def local(name):
 q=P[name];return cq.Plane(origin=tuple(q['origin']),xDir=tuple(q['u']),normal=tuple(q['w']))
M=local('main');A=local('audio')
def lb(pl,u0,u1,v0,v1,w0,w1):return cq.Workplane(pl).workplane(offset=w0).center((u0+u1)/2,(v0+v1)/2).rect(u1-u0,v1-v0).extrude(w1-w0).val()
def lc(pl,u,v,w0,w1,r):return cq.Workplane(pl).workplane(offset=w0).center(u,v).circle(r).extrude(w1-w0).val()
def drillboard(s,pl,key):
 for u,v in P[key]['holes']:s=s.cut(lc(pl,u,v,-2,1,1.35))
 return s
blue=(.012,.025,.075); steel=(.30,.34,.40); polymer=(.018,.035,.085)
# The lower load frame leaves underside components accessible; rails are outside the board.
frame=[box(73,4,3,(0,39,84.5)),box(73,4,3,(0,-12,84.5))]
for x in [-36,36]:frame.append(box(3,55,3,(x,13.5,84.5)))
for u,v in P['main']['holes']:
 p=M.toWorldCoords((u,v,0));frame.append(cyl(p.x,p.y,85.9,3.2,2.5))
 # short lateral bridge lies beneath PCB; no full tray below USB.
 side=-1 if p.x<0 else 1;frame.append(box(9,6.4,3,(side*31.75,p.y,84.5)))
for x in [-35.5,35.5]:
 frame.append(box(3,6,28,(x,23,100)))
 frame.append(box(12,6,3,(x/abs(x)*29,23,112.5)))
 # Audio mounting side rails beneath its four mounting holes.
 frame.append(box(6.4,23,2.4,(x/abs(x)*26,4.5,112.8)))
 frame.append(box(6.4,7,3,(x/abs(x)*26,18.5,112.5)))
for u,v in P['audio']['holes']:
 p=A.toWorldCoords((u,v,0));frame.append(cyl(p.x,p.y,114,3.2,.4))
# Rear shoulders transmit load to a central M3 captive-nut block, independent of decorative skin.
frame += [box(73,7,5,(0,36.5,108)),box(3,17,26,(-36,31.5,98)),box(3,17,26,(36,31.5,98)),box(18,6,28,(0,45,100)),box(18,9,6,(0,40.5,108))]
for x,zz in P['support_interface']['centres_xz']:frame.append(yc(x,zz,42,48,4.5))
frame=fuse(frame)
for u,v in P['main']['holes']:frame=frame.cut(lc(M,u,v,-8,0,1.4))
for u,v in P['audio']['holes']:frame=frame.cut(lc(A,u,v,-6,1,1.4))
for x,z in P['support_interface']['centres_xz']:
 frame=frame.cut(yc(x,z,40,50,1.7)).cut(hx(x,z,41.9,44.6,5.8))
# Load-bearing acoustic-cup mounting rails and pilot bosses are a separate removable upper frame.
frame=add('01_internal_load_frame',frame,'structure',polymer,note='One connected frame; main and audio M2.5 clearances; support bolts load captive nuts, not skirt. Thread retention/print orientation untested.')
for i,(x,z) in enumerate(P['support_interface']['centres_xz'],1):
 add(f'02_M3_interface_spacer_{i}',yc(x,z,48,50,4.5).cut(yc(x,z,47,51,1.7)),'structure',steel,2.7,'Unscaled 2mm aluminum spacer; bridges frame to spine.')
 add(f'03_M3_captive_nut_{i}',hx(x,z,42.2,44.6,5.5).cut(yc(x,z,42,45,1.5)),'fastener',steel,7.9,'M3 reference, nominal thread major bore for interference screening; no helical thread. AF5.5x2.4; thread engagement nominal2.4mm.')
 bolt=yc(x,z,41,53,1.5).fuse(yc(x,z,53,56,2.75));bolt=bolt.cut(hx(x,z,54.5,56.1,2.5))
 add(f'04_M3x12_interface_screw_{i}',bolt,'fastener',steel,7.9,'Nominal M3x12 socket head; pitch, preload and procurement not qualified.')
 add(f'CLEAR_tool_M3_{i}',yc(x,z,56,106,3.5),'clearance',(.95,.6,.15),0,'Rear straight driver path. Must detach any decorative occluders; no full service approval.')
# Real PCB outlines plus explicit mating envelopes; no pretense of completed placement.
add('REF_main_PCB',drillboard(lb(M,0,65,0,55,-1.6,0),M,'main'),'reference',(.1,.42,.27),0,'Current H1 board geometry;139 non-key parts remain staged across two boards.')
add('REF_audio_PCB',drillboard(lb(A,0,60,0,25,-1.6,0),A,'audio'),'reference',(.1,.42,.27),0)
for label,pl,body,mate in [('J2',M,[22.34,55.66,12.527,21.627],[23.35,54.65,.527,12.527]),('J101',A,[13.34,46.66,12.85,21.95],[14.35,45.65,21.95,33.95])]:
 add(f'REF_{label}_header',lb(pl,*body,0,10),'reference',(.16,.17,.2),0,'C9144 tolerance envelope, not detailed body.')
 add(f'REF_{label}_female_mate',lb(pl,*mate,0,10),'reference',(.3,.3,.32),0,'C2803444 full31.3x12x10 conservative envelope, no insertion-overlap credit.')
add('REF_main_USB_current',lb(M,9,21,12.5,17.5,-14.9,-1.6),'reference',steel,0,'Current J1 remains manufacturing blocked;13.3mm height upper bound. Port axis down.')
add('REF_main_mute_switch',lb(M,54,62,27,31,-9.6,-1.6),'reference',(.6,.2,.15),0)
add('REF_main_J3_mate',lb(M,14.8,21.2,3.5,8.6,0,8.5),'reference',(.85,.85,.8),0,'JST PH official nominal5.9x4.5 body/8mm mating height plus design allowance; not vendor worst-case tolerance. Lead bend separate and pending.')
add('REF_main_module',lb(M,23.4,41.6,29.5,55,0,3.25),'reference',(.50,.5,.52),0,'ESP32 module max-height body including antenna; detailed shield/RF split in requirements.')
add('KEEP_RF_external_metal_cable',lb(M,8.5,56.5,34,70,-15,15),'keepout',(.95,.25,.6),0,'External conductive objects keepout only; PCB/module itself excluded. Nearby plastics still need RF test.')
add('RESERVE_main_unplaced_top',lb(M,0,65,0,55,0,3),'reservation',(.9,.65,.25),0,'Full-area3mm future placement ceiling; not actual component geometry. Taller key envelopes separately drawn. Screw/post exclusions must be respected in layout.')
add('RESERVE_audio_unplaced_top',lb(A,0,60,0,25,0,3),'reservation',(.9,.65,.25),0,'Full-area3mm future placement ceiling; not actual component geometry.')
add('RESERVE_audio_bottom',lb(A,0,60,0,25,-4.6,-1.6),'reservation',(.9,.65,.25),0,'3mm underside reserve except explicit mounting keepouts; layout/through-hole tails unfinished.')
# Speaker cup: sealed rear volume faces inward, front output faces rear (+Y).
sp=P['speaker'];z=150
outer=yc(0,z,0,34,22);void=yc(0,z,2.4,35,20.4)
cup=outer.cut(void)
# Three external clamp screws avoid a false claim that speaker itself has factory screw holes.
mounts=[(-24,150),(24,150),(0,174)]
for x,zz in mounts:cup=cup.fuse(yc(x,zz,28,34,3.8)).cut(yc(x,zz,27,35,1.4)).cut(hx(x,zz,27.9,30.3,5.2))
cup=cup.cut(yc(0,z,2.4,35,20.4))
# Side sealed wire interface; metal-free path is above the RF zone.
wire_plane=cq.Plane(origin=(-24,10,150),normal=(1,0,0))
cup=cup.fuse(cq.Workplane(wire_plane).circle(3.5).extrude(5).val()).cut(cq.Workplane(wire_plane).circle(1.5).extrude(8).val())
add('10_sealed_acoustic_cup',cup,'structure',(.17,.32,.57),note='Rear volume sealed except driver seat and wire gland. Candidate ~33mL lower-bound cavity; actual volume is computed below. Gland and clamp/rim require sample confirmation.')
add('REF_speaker_max_envelope',yc(0,z,27.5,34,20.1),'reference',(.28,.29,.31),0,'Maximum40.2x6.5mm complete cylinder; not measured basket displacement.')
gland=cq.Workplane(wire_plane).circle(1.5).extrude(5).val()
for off in [-.65,.65]:
 gland=gland.cut(cq.Workplane(cq.Plane(origin=(-25,10+off,150),normal=(1,0,0))).circle(.55).extrude(7).val())
add('19_speaker_wire_gland',gland,'seal',(.16,.17,.19),1.15,'Two1.1mm lead bores are candidate only; final AWG24 insulation OD/compression/air leak still unverified. No wire is falsely modeled as installed.')
gasket=yc(0,z,34,34.5,22).cut(yc(0,z,33,35,19))
add('11_speaker_face_gasket',gasket,'seal',(.18,.18,.20),.15,'0.8mm closed-cell foam proposed compressed to0.5; clamp land unknown, not released.')
ring=yc(0,z,34.5,37,23).cut(yc(0,z,34,38,19))
for x,zz in mounts:ring=ring.fuse(yc(x,zz,34.5,37,3.5)).cut(yc(x,zz,34,38,1.4))
add('12_speaker_clamp_ring',ring,'structure',(.14,.22,.34),note='Separate M2.5 clamp-ring concept; actual driver rim and M2.5 insert/fastener still pending.')
for i,(x,zz) in enumerate(mounts,1):
 add(f'20_speaker_M2p5_nut_{i}',hx(x,zz,28.3,30.3,5).cut(yc(x,zz,28,31,1.25)),'fastener',steel,7.9,'AF5x2 nominal captive nut, thread not modeled.')
 add(f'21_speaker_M2p5x10_{i}',yc(x,zz,27,37,1.25).fuse(yc(x,zz,37,39.5,2.25)),'fastener',steel,7.9,'Nominal2mm nut engagement and1.3mm tip protrusion; actual driver rim still must be measured.')
# Annular front duct separates speaker front output from electronics ventilation.
duct=yc(0,z,37.5,41.7,21.5).cut(yc(0,z,37,43,19))
add('13_front_acoustic_duct',duct,'structure',blue,note='4.2mm straight duct with gaskets on both ends; intended isolation from electronics, leakage untested.')
add('14_duct_seal',yc(0,z,37,37.5,21.5).cut(yc(0,z,36,38,19)),'seal',(.15,.15,.18),.15)
add('22_duct_to_cover_seal',yc(0,z,41.7,42.2,21.5).cut(yc(0,z,41,43,19)),'seal',(.15,.15,.18),.15,'0.5mm compressed foam candidate; cover preload and leak test pending.')
# Dedicated service bezel with a large opening; screws do not carry character support load.
profile=[(-38,82),(38,82),(38,128),(28,140),(28,182),(-28,182),(-28,140),(-38,128)]
rearplane=cq.Plane(origin=(0,42.2,0),xDir=(1,0,0),normal=(0,1,0))
# Y-plane v is -Z, so profile z coordinates are negated for real world.
poly=[(x,-zz) for x,zz in profile]
cover=cq.Workplane(rearplane).polyline(poly).close().extrude(1.8).edges('|Y').fillet(3).val()
holes=[];pitch=3.2
for row in range(-6,7):
 zz=row*pitch*math.sqrt(3)/2
 for col in range(-6,7):
  xx=(col+(row%2)*.5)*pitch
  if xx*xx+zz*zz<=(18.8-1.2)**2:
   cover=cover.cut(yc(xx,z+zz,42,45,1.2));holes.append([xx,z+zz])
vent=[]
def slot_y(x,zz,w,h):
 # union rectangular web and round ends, exact through slot
 return box(max(.01,w-h),4,h,(x,43,zz)).fuse(yc(x-(w-h)/2,zz,41,45,h/2)).fuse(yc(x+(w-h)/2,zz,41,45,h/2))
for x in [-26,-18,18,26]:
 for zz in [91,99,107,115]:
  cover=cover.cut(slot_y(x,zz,5,2.4));vent.append({'x':x,'z':zz,'width':5,'height':2.4,'zone':'inlet'})
for x in [-18,-9,0,9,18]:
 for zz in [174,178]:
  # avoid central speaker clamp at174; exhaust remains around it.
  if x==0 and zz==174:continue
  cover=cover.cut(slot_y(x,zz,6,2.4));vent.append({'x':x,'z':zz,'width':6,'height':2.4,'zone':'outlet'})
cover=cover.cut(box(20,4,30,(0,43,100)))
for x,zz in P['rear_cover']['fasteners_xz']:cover=cover.cut(yc(x,zz,41,45,1.4))
add('15_rear_perforated_service_cover',cover,'structure',blue,note='Actual through sound perforations and independent electronics inlet/outlet slots; support bosses pass without loading this cover.')
# Edge bezel, hollow and connected; back edge below the removable cover.
bezel_outer=cq.Workplane(cq.Plane(origin=(0,28,0),xDir=(1,0,0),normal=(0,1,0))).polyline(poly).close().extrude(14.2).edges('|Y').fillet(3).val()
inner_profile=[(-35,85),(35,85),(35,127),(25,139),(25,179),(-25,179),(-25,139),(-35,127)]
bezel_inner=cq.Workplane(cq.Plane(origin=(0,27,0),xDir=(1,0,0),normal=(0,1,0))).polyline([(x,-zz) for x,zz in inner_profile]).close().extrude(16).val()
bezel=bezel_outer.cut(bezel_inner)
for x,zz in P['rear_cover']['fasteners_xz']:
 bezel=bezel.fuse(yc(x,zz,36,42.2,3.3)).cut(yc(x,zz,35,43,1.4)).cut(hx(x,zz,35.9,38.3,5.2))
for x,zz in mounts:bezel=bezel.cut(yc(x,zz,34.2,37.3,3.7)).cut(yc(x,zz,37,43,2.6))
add('16_rear_service_bezel',bezel,'structure',blue,note='Rear extension candidate; surface transition to irregular original skin is a separate unfinished cosmetic interface. M2.5 nut references/pockets are not thread-qualified.')
for i,(x,zz) in enumerate(P['rear_cover']['fasteners_xz'],1):
 add(f'17_cover_nut_{i}',hx(x,zz,36.3,38.3,5).cut(yc(x,zz,36,39,1.25)),'fastener',steel,7.9,'Nominal thread-major bore reference, no helical thread.')
 bolt=yc(x,zz,36,44,1.25).fuse(yc(x,zz,44,46.5,2.25));add(f'18_cover_M2p5x8_{i}',bolt,'fastener',steel,7.9,'M2.5 reference, nominal2.0mm thread engagement plus0.3mm tip protrusion; thread geometry omitted.')
# S3 support preserves footprint but increases low steel ballast from3.2 to5mm.
S=P['stand'];feet=S['feet_xy'];fix=[(-58,10),(58,10),(0,-43),(0,63)];rootfix=[(-5,28),(5,28),(-5,40),(5,40)]
upper=rr(130,120,10,-10,10,12).cut(rr(120,110,8,-10,10,8))
for x,y in feet:
 upper=upper.fuse(cyl(x,y,-10,4.5,8));upper=upper.cut(cq.Workplane('XY',origin=(x,y,-10.1)).polygon(6,5.8/math.cos(math.pi/6)).extrude(4).val()).cut(cyl(x,y,-10.2,1.7,8.7))
for x,y in fix:upper=upper.fuse(cyl(x,y,-10,3.4,8)).cut(cyl(x,y,-10.1,1.05,8.5))
upper=upper.cut(box(22,34,12,(0,37,-4)))
bridge=box(14,5,5,(23,52,2.5)).cut(box(8,7,2.4,(23,52,2.4)));upper=upper.fuse(bridge)
add('S3_01_base_upper',upper,'stand',blue,note='Cable tie bridge now integrated into top shell; footprint unchanged; independently retained cover.')
cover=rr(130,120,2,-12,10,12)
for x,y in feet:cover=cover.cut(cyl(x,y,-12.1,1.8,3))
for x,y in fix:cover=cover.cut(cyl(x,y,-12.1,1.4,3))
for x in [-48,48]:
 for y in [-25,45]:cover=cover.fuse(box(8,8,1,(x,y,-9.5)))
for x,y in rootfix:cover=cover.cut(cyl(x,y,-12.1,3.2,3.1))
add('S3_02_bottom_cover',cover,'stand',blue)
ballast=rr(106,86,5,-9,10,4)
for x,y in rootfix:ballast=ballast.cut(cyl(x,y,-10,1.7,7))
add('S3_03_steel_ballast',ballast,'stand',steel,7.9,'5mm steel replaces3.2mm for larger character; density assumption7.9g/cm3.')
angle=box(20,30,4,(0,37,-2)).fuse(box(20,4,26,(0,48,9)))
for x,y in rootfix:angle=angle.cut(cyl(x,y,-5,1.25,6))
for zz in [7,18]:angle=angle.cut(yc(0,zz,45,51,1.25))
add('S3_04_aluminium_angle',angle,'stand',steel,2.7,'M3 tapping pilot references. Root bolts/thread preload omitted from CAD and load test pending.')
spine=box(16,3,114,(0,51.5,57))
for zz in [7,18,94,106]:spine=spine.cut(yc(0,zz,49,54,1.7))
add('S3_05_steel_spine',spine,'stand',steel,7.9,'Upper holes share exact x/z with character frame, spacer and screws.')
for i,(x,y) in enumerate(feet,1):
 add(f'S3_06_pad_{i}',cyl(x,y,-15,5,2),'stand',(.1,.11,.13),1.15)
 add(f'S3_07_level_stud_{i}',cyl(x,y,-13,4,1).fuse(cyl(x,y,-12,1.5,8)),'stand',steel,7.9,'Nominal M3 threaded leveling reference; +/-0.5mm adjustment, contact not measured.')
 nut=cq.Workplane('XY',origin=(x,y,-8.5)).polygon(6,5.5/math.cos(math.pi/6)).extrude(2.4).val().cut(cyl(x,y,-8.6,1.6,2.6));add(f'S3_08_level_nut_{i}',nut,'stand',steel,7.9)
# Integrate the overlapping structural features into one real connected carrier.
# The cup walls remain sealed; shared mounting bosses make a load path through the bezel.
carrier=fuse([frame,cup,bezel])
for x,zz in mounts:carrier=carrier.cut(yc(x,zz,27,35,1.4)).cut(hx(x,zz,27.9,30.3,5.2))
for x,zz in P['rear_cover']['fasteners_xz']:
 carrier=carrier.cut(yc(x,zz,35,43,1.4)).cut(hx(x,zz,35.9,38.3,5.2))
# Real nut assembly entry slots, not sealed cavities containing impossible pre-installed nuts.
for x,zz in P['support_interface']['centres_xz']:carrier=carrier.cut(box(10.1,2.8,6,(5,43.4,zz)))
for x,zz in P['rear_cover']['fasteners_xz']:
 inward=-1 if x>0 else 1
 carrier=carrier.cut(box(6.2,2.6,5.6,(x+inward*3,37.3,zz)))
for x,zz in mounts:
 if x:
  carrier=carrier.cut(box(7.2,2.6,5.6,(x+(3.5 if x>0 else -3.5),29.3,zz)))
 else:carrier=carrier.cut(box(6,2.6,9.2,(0,29.3,178.5)))
# Remove component construction features from final assembly; their raw exports remain evidence only.
construction=['01_internal_load_frame','10_sealed_acoustic_cup','16_rear_service_bezel']
parts=[p for p in parts if p['name'] not in construction]
add('00_integrated_load_carrier',carrier,'structure',polymer,note='One connected load carrier: board rails, captive-nut back bosses, acoustic cup, service bezel. Separate construction exports are not additional assembly parts.')
# Export assembly and genuine solid intersections. Reservations are never silently counted as actual parts.
assembly=cq.Assembly(name='H3I_I1_engineering_candidate')
for p in parts:
 if p['kind'] not in ['keepout','reservation','clearance']:assembly.add(p['shape'],name=p['name'],color=cq.Color(*p['color']))
assembly.save(str(O/'H3I_engineering_assembly.step'))
physical=[p for p in parts if p['kind'] not in ['keepout','reservation','clearance']]
overlaps=[]
for i,a in enumerate(physical):
 for b in physical[i+1:]:
  aa=np.array(a['bounds_mm']);bb=np.array(b['bounds_mm'])
  if np.any(np.minimum(aa[1],bb[1])-np.maximum(aa[0],bb[0])<1e-5):continue
  v=a['shape'].intersect(b['shape']).Volume()
  if v>.01:overlaps.append({'a':a['name'],'b':b['name'],'volume_mm3':v})
by={p['name']:p for p in parts}
rf=by['KEEP_RF_external_metal_cable']['shape'];rfchecks=[]
for p in parts:
 if p['kind'] in ['fastener','stand'] and (p['density_g_cm3'] or 0)>2:
  v=rf.intersect(p['shape']).Volume();rfchecks.append({'name':p['name'],'overlap_mm3':v})
def area(w,h):return (w-h)*h+math.pi*h*h/4
acoustic={'outer_cup_mm3':outer.Volume(),'main_inner_void_mm3':math.pi*20.4**2*(34-2.4),'complete_driver_subtraction_mm3':math.pi*20.1**2*6.5,'wire_allowance_mm3':1000,'net_lower_bound_ml':(math.pi*20.4**2*31.6-math.pi*20.1**2*6.5-1000)/1000,'grille_holes':len(holes),'grille_open_area_mm2':len(holes)*math.pi*1.2**2,'relative_to_38mm_outlet_percent':100*len(holes)*1.2**2/19**2,'grille_hole_centres_xz':holes,'vents':vent,'inlet_area_mm2':sum(area(t['width'],t['height']) for t in vent if t['zone']=='inlet'),'outlet_area_mm2':sum(area(t['width'],t['height']) for t in vent if t['zone']=='outlet'),'warning':'Calculated ideal geometry only; mesh/screens, obstruction, leak, bass, port noise and thermal convection untested.'}
stand=[p for p in parts if p['kind']=='stand'];mass=sum(p['mass_estimate_g'] for p in stand);com=[sum(p['mass_estimate_g']*p['com_mm'][i] for p in stand)/mass for i in range(3)]
report={'revision':P['revision'],'status':'VALID_SOLIDS_CANDIDATE_CHECK_COLLISIONS_AND_MISSING_LAYOUT','parameter_sha256':hashlib.sha256((R/'parameters.json').read_bytes()).hexdigest(),'parts':[{k:v for k,v in p.items() if k!='shape'} for p in parts],'all_single_solids_valid_and_STEP_reimported':True,'physical_overlap_pairs':overlaps,'external_RF_metal_checks':rfchecks,'acoustic_geometry':acoustic,'stand_mass_estimate_g':mass,'stand_COM_mm':com,'stand_ground_z':-15,'stand_foot_centres_xy':feet,'limits':P['limits']}
(R/'cad-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'parts':len(parts),'overlaps':overlaps,'stand_g':mass,'stand_COM':com,'acoustic':{k:v for k,v in acoustic.items() if k not in ['grille_hole_centres_xz','vents']}}),flush=True)
