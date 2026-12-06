"""True-size removable 6x8 microphone carrier in PCB local mm; no skin pose assumed.
One rear M2 screw plus upper tongue retain a back plate; front cradle bonds/fuses to shell.
Threads, print tolerances and elastomer preload require physical qualification.
"""
from pathlib import Path
import cadquery as cq, json, math, itertools
from mic_wire_local import mic_tails
R=Path(__file__).resolve().parent;O=R/'mic-local';O.mkdir(exist_ok=True)
parts=[]
def box(w,d,h,p):return cq.Workplane('XY').box(w,d,h).translate(p).val()
def cyl(x,y,z0,z1,r):return cq.Workplane('XY',origin=(x,y,z0)).circle(r).extrude(z1-z0).val()
def hx(x,y,z0,z1,af):return cq.Workplane('XY',origin=(x,y,z0)).polygon(6,af/math.cos(math.pi/6)).extrude(z1-z0).val()
def add(n,s,kind='polymer',role='physical',note=''):
 s=s.clean();assert s.isValid() and len(s.Solids())==1,(n,len(s.Solids()))
 cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.02,angularTolerance=.08)
 b=s.BoundingBox();c=s.Center();parts.append(dict(name=n,kind=kind,role=role,bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],volume_mm3=s.Volume(),com_mm=[c.x,c.y,c.z],note=note,shape=s))
 return s

# CNC outline allocation max6.2x8.2,1.1 thickness; .2 total pocket residual.
# Open centre leaves the entire MEMS face and B-side C0G/copper pads clear.
cradle=None
for x in [-.7,6.7]:
 rail=box(.8,10.7,3.5,(x,3.85,-1.4)) # x[-1.1,-.3]/[6.3,7.1]
 for v in [3.1,7.65]:rail=rail.fuse(box(.7,.7,.6,(.05 if x<0 else 5.95,v,.45)))
 cradle=rail if cradle is None else cradle.fuse(rail)
cradle=cradle.fuse(box(8.2,1.0,4.65,(3,8.7,-1.975)))
# Back-plate tongue enters an open-bottom slot; the screw prevents downward withdrawal.
cradle=cradle.cut(box(7.6,.8,1.3,(3,8.3,-3.8)))
cradle=cradle.fuse(box(8.2,2.2,3.5,(3,-1.8,-1.4)))
cradle=cradle.fuse(cyl(3,-3.2,-3.15,.7,2.4))
cradle=cradle.cut(cyl(3,-3.2,-3.3,.9,1.15)).cut(hx(3,-3.2,-1.2,.75,4.2))
# Side-insertion nut access is kept open; it is not a blind impossible pocket.
cradle=cradle.cut(box(4.2,4.25,1.95,(5.1,-3.2,-.225)))
cq.exporters.export(cradle,str(O/'REF_pre_groove_front_cradle.step'))
for s,r in mic_tails(diameter=.9):cradle=cradle.cut(s)
add('MIC_front_cradle',cradle,note='Fuse exterior rail faces to actual closed torso; until fused this is a separate unattached candidate. Side-insert M2 nut before shell assembly. Minimum side wall .8mm, front edge lips .6mm; lips are anti-fall keepers, backplate/pads carry clamping load. SLA tough resin candidate, material/print not qualified.')

plate=box(7.2,9.8,1,(3,3.6,-3.8)).fuse(cyl(3,-3.2,-4.3,-3.3,2.4)).fuse(box(7.2,3.0,1,(3,-.8,-3.8)))
plate=plate.cut(cyl(3,-3.2,-4.4,-3.2,1.15))
# Two rear supports touch only PCB edges; 0.15mm gap to worst-case board bottom.
for x in [.025,5.975]:plate=plate.fuse(box(.65,4.9,2.05,(x,5.25,-2.275)))
add('MIC_rear_pressure_plate',plate,note='Rear underside -4.3; C0G max -3.05 leaves .25 to plate top -3.3. Edge supports end at -1.25. Upper tongue slides under cradle slot; lower single screw locks the tongue. Motion and retained tolerance require physical fit check.')
nut=hx(3,-3.2,-1.1,.5,4).cut(cyl(3,-3.2,-1.2,.6,1))
add('MIC_M2_nut',nut,'steel',note='AF4x1.6 allocation, exact purchased nut/grade not frozen; no modelled thread.')
screw=cyl(3,-3.2,-4.3,.7,1).fuse(cyl(3,-3.2,-6.3,-4.3,1.9)).cut(hx(3,-3.2,-6.4,-5.1,1.5))
add('MIC_M2x5_rear_screw',screw,'steel',note='M2x5 screw shaft, allocated3.8x2 socket head; full1.6mm nominal nut engagement, tip+.7, no modelled threads. Driver inserted from negative local w after torso separation.')
# Compressible edge pads compensate board thickness; not a proven clamping force.
for x in [.025,5.975]:
 add('MIC_edge_pad_'+('L' if x<3 else 'R'),box(.65,4.9,.15,(x,5.25,-1.175)),'silicone',note='Allocated compressed .15 edge pad ends at worst-case1.1mm PCB bottom; final pad thickness/preload depends on supplied board thickness.')
# Worst-case dimensions are envelopes, not duplicate mass-bearing BOM parts.
pcb=box(6.2,8.2,1.1,(3,4,-.55))
for x in [1.095,2.365,3.635,4.905]:pcb=pcb.cut(cyl(x,1.25,-1.2,.1,.25))
add('CHECK_PCB_6x8_max',pcb,'FR4','allocated_envelope','Worst-case centred outline+0.2mm overall, thickness1.1mm. This check proxy is not fabrication geometry.')
add('CHECK_MIC_body',box(1.95,2.85,1.25,(3,5.75,.625)),'proxy','allocated_envelope')
add('CHECK_C0G_body',box(3.4,1.8,1.95,(3,5.5,-2.075)),'proxy','allocated_envelope')
for i,x in enumerate([1.095,2.365,3.635,4.905],1):
 # Separate limits; solder is not presumed to fill the entire through-hole.
 add(f'CHECK_solder_A_{i}',cyl(x,1.25,0,1.5,.55),'proxy','allocated_envelope','1.5mm A-side solder/stripped-wire work envelope; manual process unqualified.')
 add(f'CHECK_solder_B_{i}',cyl(x,1.25,-2.6,-1.1,.55),'proxy','allocated_envelope','1.5mm B-side solder/stripped-wire work envelope; manual process unqualified.')
hits=[]
for a,b in itertools.combinations(parts,2):
 if a['role']=='allocated_envelope' and b['role']=='allocated_envelope':continue
 ba,bb=a['bounds_mm'],b['bounds_mm']
 if any(min(ba[1][k],bb[1][k])-max(ba[0][k],bb[0][k])<1e-7 for k in range(3)):continue
 v=a['shape'].intersect(b['shape']).Volume()
 if v>0.001:hits.append(dict(a=a['name'],b=b['name'],volume_mm3=v))
report=dict(status='LOCAL_GEOMETRY_CANDIDATE_NOT_SKIN_ATTACHED',board_mm=[6,8,1],actual_parts=[p['name'] for p in parts if p['role']=='physical'],parts=[{k:v for k,v in p.items() if k!='shape'} for p in parts],unexpected_intersections=hits,limits=['Shell attachment and final source-skin pose are separate gates.','Single screw and tongue need assembly-motion and printed retention testing.','Four B-face wire tails pass through0.9mm swept cradle grooves for0.7mm max wire; print/process/strain relief remain qualified separately.','Exact nut/screw specification, torque and polymer strength not qualified.'])
(R/'mic-local-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps({'parts':len(parts),'intersections':hits}))

