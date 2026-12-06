"""Actual editable CadQuery H2A internal structures; approved H1 remains read-only."""
from pathlib import Path
import cadquery as cq, json, math, numpy as np, hashlib
ROOT=Path(__file__).resolve().parent; OUT=ROOT/'output'; STEP=OUT/'step'; STL=OUT/'stl'; EVI=ROOT/'evidence'
for path in [OUT,STEP,STL,EVI]:path.mkdir(exist_ok=True)
P=json.loads((ROOT/'parameters.json').read_text(encoding='utf-8'))
A=math.radians(20); S=math.sin(A); C=math.cos(A)
MAIN=cq.Plane(origin=(-32.5,25,27),xDir=(1,0,0),normal=(0,-C,-S))
AUDIO=cq.Plane(origin=tuple(P['audio']['front_origin_world']),xDir=(1,0,0),normal=(0,0,1))
FRONT=cq.Plane(origin=(0,0,0),xDir=(1,0,0),normal=(0,-1,0)) # local x,z, extrusion toward front
parts=[]

def box(size,centre):return cq.Workplane('XY').box(*size).translate(centre).val()
def local_box(plane,u0,u1,v0,v1,w0,w1):
    return cq.Workplane(plane).workplane(offset=w0).center((u0+u1)/2,(v0+v1)/2).rect(u1-u0,v1-v0).extrude(w1-w0).val()
def local_cyl(plane,u,v,w0,w1,r):return cq.Workplane(plane).workplane(offset=w0).center(u,v).circle(r).extrude(w1-w0).val()
def unite(shapes):
    result=shapes[0]
    for shape in shapes[1:]:result=result.fuse(shape)
    return result.clean()
def beam(p0,p1,r):
    d=np.array(p1)-p0; length=float(np.linalg.norm(d)); n=d/length
    return cq.Workplane(cq.Plane(origin=tuple(p0),normal=tuple(n))).circle(r).extrude(length).val()
def add(name,shape,kind,colour,note=''):
    assert shape.isValid(),name+' invalid BRep'
    row={'name':name,'shape':shape,'kind':kind,'colour':colour,'note':note};parts.append(row);return shape
def octagon(width,front,rear,cut):
    h=width/2
    return [(-h+cut,front),(h-cut,front),(h,front+cut),(h,rear-cut),(h-cut,rear),(-h+cut,rear),(-h,rear-cut),(-h,front+cut)]
def section_values(z):
    low=P['chamber']['lower'];high=P['chamber']['upper'];t=(z-low['z'])/(high['z']-low['z'])
    return {k:low[k]+t*(high[k]-low[k]) for k in ['width','front_y','rear_y','corner_cut']}
def loft_poly(z0,z1,inset=0):
    wires=[]
    for z in [z0,z1]:
        q=section_values(z);points=octagon(q['width']-2*inset,q['front_y']+inset,q['rear_y']-inset,max(2,q['corner_cut']-inset*.6))
        wires.append(cq.Workplane('XY',origin=(0,0,z)).polyline(points).close().val())
    return cq.Solid.makeLoft(wires,ruled=True)
def holes(shape,plane,coords,w0,w1,r):
    for u,v in coords:shape=shape.cut(local_cyl(plane,u,v,w0,w1,r))
    return shape.clean()

def build():
    # Main PCB references: true outline/holes, components remain explicit envelopes.
    board=local_box(MAIN,0,65,0,55,-1.6,0)
    board=holes(board,MAIN,P['main']['holes_uv'],-2,1,1.35)
    add('REF_main_PCB_65x55',board,'reference',(0.10,.40,.26),'Outline/holes actual; copper and components not represented')
    audio=local_box(AUDIO,0,60,0,25,-1.6,0)
    audio=holes(audio,AUDIO,P['audio']['holes_uv'],-2,1,1.35)
    add('REF_audio_PCB_60x25',audio,'reference',(.08,.38,.58),'Horizontal PCB; local holes unchanged')
    # Internal base, two main rails, serviceable through-hole standoffs, twin audio masts.
    base=cq.Workplane('XY',origin=(0,5,28)).ellipse(45,33).extrude(3).val()
    # Socket insertion/wire well: required after lowering the main board.
    mate=P['main']['j2_mating_envelope_uv'];slot=local_box(MAIN,mate[0][0]-1,mate[1][0]+1,mate[0][1]-3,mate[1][1]+1,-1,12)
    base=base.cut(slot)
    base=base.cut(local_box(MAIN,-1,66,-2,10,-2.2,.6))
    chassis=[base]
    for u in [5,60]:
        chassis.append(local_box(MAIN,u-3.25,u+3.25,0,55,6,8.4))
        for v in [5,50]: chassis.append(local_cyl(MAIN,u,v,0,6,3.25))
        world=MAIN.toWorldCoords((u,3,7))
        chassis.append(beam((world.x,world.y,29),(world.x,world.y,world.z+2),3.6))
    chassis.append(local_box(MAIN,5,60,27.5,30.5,6,8.4))
    for side in [-1,1]:
        points=[(side*37,15,29),(side*37,15,78),(side*18,10,103),(side*18,10,117)]
        for p0,p1 in zip(points,points[1:]): chassis.append(beam(p0,p1,2.5))
        for p in points[1:-1]:chassis.append(cq.Workplane('XY').sphere(2.5).translate(p).val())
    # Audio U bracket and four actual spacer posts.
    for x in [-26,26]:chassis.append(box((6.5,23.5,2.4),(x,3,117.2)))
    chassis.append(box((52,6.5,2.4),(0,11.5,117.2)))
    for u,v in P['audio']['holes_uv']:
        x=u-30;y=v-9.5;chassis.append(cq.Workplane('XY',origin=(x,y,118.4)).circle(3.25).extrude(2).val())
    chassis=unite(chassis)
    chassis=holes(chassis,MAIN,P['main']['holes_uv'],-1,10,1.4)
    for u in [5,60]:chassis=chassis.cut(local_cyl(MAIN,u,5,-9,-1.5,3.55))
    chassis=holes(chassis,AUDIO,P['audio']['holes_uv'],-12,1,1.4)
    # Chamber attaches through two dedicated vertical clearances in the base.
    for x in [-33,33]:chassis=chassis.cut(cq.Workplane('XY',origin=(x,-14,26)).circle(1.4).extrude(11).val())
    add('01_internal_load_frame',chassis.clean(),'structure',(.35,.52,.66),'One connected frame; base IDC insertion slot, main M2.5 spacers, audio U bracket, masts')
    # Wedge chamber follows shrinking skirt and frees space behind for tilted PCB.
    outer=loft_poly(32,84);inner=loft_poly(34.4,81.6,2.4)
    chamber=outer.cut(inner)
    # Annular driver seat has a measured OD envelope, provisional rim contact detail.
    seat_outer=local_cyl(FRONT,0,57,21.8,30.0,24)
    reinforcement=local_cyl(FRONT,0,57,24,30,27).intersect(box((100,100,52),(0,0,58)))
    chamber=chamber.fuse(seat_outer).fuse(reinforcement)
    chamber=chamber.cut(local_cyl(FRONT,0,57,23.7,36,20.4))
    chamber=chamber.cut(local_cyl(FRONT,0,57,18,36,19))
    chamber=chamber.cut(local_cyl(FRONT,0,57,30,38,26.4))
    # Four threaded-insert pilot lands (insert exact SKU deferred).
    speaker_bolts=[(23,57),(-23,57),(0,80),(0,34)]
    for x,z in speaker_bolts:
        land=local_cyl(FRONT,x,z,24.5,30.0,3.8).intersect(box((120,120,100),(0,0,81.2)))
        chamber=chamber.fuse(land)
        chamber=chamber.cut(local_cyl(FRONT,x,z,25,31,1.1))
    chamber=chamber.cut(local_cyl(FRONT,0,57,23.7,36,20.4)).cut(local_cyl(FRONT,0,57,18,36,19))
    for x in [-33,33]:
        lug=cq.Workplane('XY',origin=(x,-14,31)).circle(5).extrude(4).val()
        chamber=chamber.fuse(lug).cut(cq.Workplane('XY',origin=(x,-14,30)).circle(1.4).extrude(7).val())
    # Side wire feedthrough + external compression/grommet boss; not an unsealed shared electronics port.
    side_plane=cq.Plane(origin=(31,-15,56),normal=(1,0,0))
    chamber=chamber.fuse(cq.Workplane(side_plane).circle(4).extrude(7).val())
    chamber=chamber.cut(cq.Workplane(side_plane).circle(1.5).extrude(10).val())
    add('02_separate_wedge_acoustic_cup',chamber.clean(),'structure',(.24,.48,.85),'Speaker aperture plus sealed wire grommet are deliberate assembly interfaces; leak test pending')
    ring=local_cyl(FRONT,0,57,30.5,33,26).cut(local_cyl(FRONT,0,57,30,34,19))
    for x,z in speaker_bolts:ring=ring.fuse(local_cyl(FRONT,x,z,30,30.5,2.8))
    ring=holes(ring,FRONT,speaker_bolts,29,34,1.4)
    add('03_speaker_retaining_ring',ring,'structure',(.85,.86,.90),'No speaker factory screw holes assumed; 38mm clamp aperture requires safe rim measurement')
    gasket=local_cyl(FRONT,0,57,30,30.5,22).cut(local_cyl(FRONT,0,57,29,31,19))
    gasket=holes(gasket,FRONT,speaker_bolts,29,31,2.9)
    add('04_speaker_closed_cell_gasket',gasket,'seal',(.15,.18,.22),'0.8mm candidate foam compressed to0.5mm; OD44 bridges seat to flange; contact land/material unqualified')
    driver=local_cyl(FRONT,0,57,23.7,30,20)
    add('REF_speaker_C50387224',driver,'reference',(.35,.35,.38),'40mm x6.3mm drawing envelope; basket and real clamp land not reconstructed')
    # Rear inspection cover follows PCB tilt. Top corners trimmed to stay away from skirt taper.
    outline=[(1,1.5),(64,1.5),(64,50),(60.5,53.5),(4.5,53.5),(1,50)]
    cover=cq.Workplane(MAIN).workplane(offset=-10).polyline(outline).close().extrude(2).val()
    cover=holes(cover,MAIN,P['main']['holes_uv'],-11,-7,1.4)
    u,v=P['main']['j1_uv']
    hood=local_box(MAIN,u-11,u+11,v-7,v+7,-20,-8).cut(local_box(MAIN,u-9,u+9,v-5,v+5,-21,-7))
    cover=cover.fuse(hood).cut(local_box(MAIN,u-9,u+9,v-5,v+5,-21,-7))
    # A separate lower cradle transmits connector/plug force to the rear cover.
    cradle=local_box(MAIN,u-7,u+7,v-5,v-3,-14.8,-8)
    cradle=cradle.fuse(local_box(MAIN,u-8.5,u-6.5,v-5,v+4,-14.8,-8)).fuse(local_box(MAIN,u+6.5,u+8.5,v-5,v+4,-14.8,-8))
    cover=cover.fuse(cradle)
    su,sv=P['main']['sw4_uv'];cover=cover.cut(local_box(MAIN,su-4.5,su+4.5,sv-2,sv+2,-12,-7))
    add('05_rear_service_cover_USB_support',cover.clean(),'structure',(.65,.68,.74),'Tilted rear cover; 18x10 recessed plug access and switch service slot; decorative outer hatch not cut yet')
    for i,(hu,hv) in enumerate(P['main']['holes_uv']):
        spacer=local_cyl(MAIN,hu,hv,-8,-1.6,3.25).cut(local_cyl(MAIN,hu,hv,-9,0,1.4))
        add(f'06_rear_spacer_{i+1}',spacer,'structure',(.65,.68,.74),'M2.5 through spacer; screw specification pending')
    pad=local_box(MAIN,u-4.5,u+4.5,v-3,v-2,-14.3,-11)
    add('07_USB_compliant_support_pad',pad,'seal',(.12,.17,.20),'TPU/foam support pad; final connector underside measurement required')
    # Short equal inner sleeves terminate under the approved shoulder surface.
    for i,(mu,mv) in enumerate(P['audio']['mic_centres_uv']):
        side=-1 if mu<30 else 1; start=np.array([mu-30,mv+P['audio']['front_origin_world'][1]-.625,P['audio']['front_origin_world'][2]+1]); elbow=start+[0,0,1]; end=elbow+np.array([side,0,1])/math.sqrt(2)*P['audio']['mic_duct_slant_length']
        boot=box((6,6,1.2),(start[0],start[1],start[2]+.6))
        tube=unite([boot,beam(start,elbow,2.4),beam(elbow,end,2.4)])
        bore=unite([beam(start-[0,0,1],elbow+[0,0,.3],1.2),beam(elbow-.3*np.array([side,0,1]),end+.4*np.array([side,0,1]),1.2)])
        tube=tube.cut(bore).clean()
        add(f'08_mic_boot_short_duct_{i+1}',tube,'seal',(.86,.74,.28),'6x6 boot, centreline9.5mm equal inner sleeves; final short skin-port connection and acoustic sealing pending')
    # Explicit real-part and mating-envelope references.
    add('REF_J1_USB_C49261571',local_box(MAIN,u-6,u+6,v-2.5,v+2.5,-14.6,-1.6),'reference',(.55,.57,.60),'12x5 footprint bounding envelope /13mm height; final 3D shape simplification')
    for label,key,plane,section in [('J2','j2',MAIN,'main'),('J101','j101',AUDIO,'audio')]:
        spec=P[section]; lo,hi=spec[key+'_body_uv'];w0,w1=spec[key+'_height_w']
        extra=.15
        add('REF_'+label+'_C9144_body',local_box(plane,lo[0]-extra,hi[0]+extra,lo[1]-extra,hi[1]+extra,w0,w1),'reference',(.24,.25,.28),'Native nominal XY expanded0.15mm/side to drawing tolerance; height10mm including allowance; mate separately provisional')
        matekey=key+'_mating_envelope_uv' if label=='J2' else key+'_mate_uv';lo,hi=spec[matekey]
        add('CLEARANCE_'+label+'_mating',local_box(plane,lo[0],hi[0],lo[1],hi[1],w0,w1),'clearance',(.91,.47,.17),'31x10x12 Omron candidate clearance; cross-brand fit and routed ribbon not verified')
    add('REF_SW4_mute_switch',local_box(MAIN,54,62,27,31,-9.6,-1.6),'reference',(.6,.2,.2),'Switch and travel envelope provisional')
    add('RF_external_metal_cable_keepout',local_box(MAIN,8.5,56.5,34,70,-15,15),'keepout',(.85,.22,.55),'15mm external metal/cable keepout; module itself excluded; dielectric proximity not RF-qualified')
    add('CLEARANCE_right_wire_corridor',box((10,12,53),(40,-10,62.5)),'clearance',(.95,.65,.15),'Routing corridor from speaker feedthrough and IDC; final ribbon path/bend radius not locked')
    cavity_volume=inner.cut(chamber).Volume()
    max_driver=math.pi*(40.2/2)**2*6.5
    return {'loft_void_before_seat_mm3':inner.Volume(),'seat_boss_intrusion_mm3':inner.intersect(chamber).Volume(),'inner_design_void_mm3':cavity_volume,'gross_litre':cavity_volume/1e6,'conservative_driver_envelope_mm3':max_driver,'wire_allowance_mm3':1000,'estimated_net_litre_lower_bound':max(0,cavity_volume-max_driver-1000)/1e6,'note':'Gross is principal loft void after actual seat/boss intrusion, excludes small seat aperture extension. Net conservatively subtracts complete maximum driver cylinder+1mL wire allowance; not measured driver displacement or tuned acoustics'}

def save(volume):
    assembly=cq.Assembly(name='MECH_H2A_internal_engineering')
    rows=[]
    clip=box((100,300,300),(50,0,150))
    for row in parts:
        name=row['name'];shape=row['shape'];cq.exporters.export(shape,str(STEP/(name+'.step')))
        cq.exporters.export(shape,str(STL/(name+'.stl')),tolerance=.12,angularTolerance=.2)
        if row['kind'] in ['structure','seal','reference']:
            cut=shape.intersect(clip)
            if cut.Volume()>1e-5:cq.exporters.export(cut,str(STL/(name+'__section_X0.stl')),tolerance=.12,angularTolerance=.2)
        assembly.add(shape,name=name,color=cq.Color(*row['colour']))
        bb=shape.BoundingBox();rows.append({'name':name,'kind':row['kind'],'colour':row['colour'],'note':row['note'],'volume_mm3':shape.Volume(),'solids':len(shape.Solids()),'valid':shape.isValid(),'bounds_mm':{'min':[bb.xmin,bb.ymin,bb.zmin],'max':[bb.xmax,bb.ymax,bb.zmax]},'step':'step/'+name+'.step','stl':'stl/'+name+'.stl'})
    assembly.save(str(OUT/'H2A_internal_engineering_assembly.step'))
    byname={r['name']:r['shape'] for r in parts}
    checks=[]
    pairs=[('01_internal_load_frame','REF_main_PCB_65x55'),('01_internal_load_frame','REF_audio_PCB_60x25'),('01_internal_load_frame','02_separate_wedge_acoustic_cup'),('02_separate_wedge_acoustic_cup','REF_main_PCB_65x55'),('02_separate_wedge_acoustic_cup','REF_J2_C9144_body'),('05_rear_service_cover_USB_support','REF_J1_USB_C49261571'),('01_internal_load_frame','CLEARANCE_J2_mating'),('01_internal_load_frame','CLEARANCE_J101_mating'),('02_separate_wedge_acoustic_cup','RF_external_metal_cable_keepout')]
    for a,b in pairs:
        overlap=byname[a].intersect(byname[b]).Volume();checks.append({'a':a,'b':b,'overlap_mm3':round(overlap,6),'interpretation':'Diagnostic only; dielectric RF intersection is not metal interference. Nonzero structural overlap must be reviewed.'})
    frozen=ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend'
    assert hashlib.sha256(frozen.read_bytes()).hexdigest()==P['approved_h1_sha256']
    report={'revision':P['revision'],'status':'CAD_GENERATED_VALIDATION_AND_FIT_REVIEW_PENDING','parts':rows,'acoustic_volume':volume,'pairwise_diagnostics':checks,'approved_H1_unchanged':True,'local_to_world':{'main':P['main']['local_to_world'],'audio':P['audio']['local_to_world']},'mic_duct_centreline_mm':[9.5,9.5],'skin_status':'Approved H1 unchanged; open decorative meshes not hollowed, split, thickened or port-cut'}
    (EVI/'structure-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'parts':len(rows),'volume':volume,'checks':checks},ensure_ascii=False))

if __name__=='__main__': save(build())
