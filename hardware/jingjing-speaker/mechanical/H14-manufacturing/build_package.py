"""H14 documents and interval calculations only. Never writes H13 CAD or sources."""
from pathlib import Path
import json, hashlib, math, itertools, sys, html

ROOT = Path(__file__).resolve().parents[2]
M = ROOT / 'mechanical/H14-manufacturing'
V = ROOT / 'verification/h14/manufacturing'
R = ROOT / 'requirements'
H13_SHA = 'e85d5da113b8f2ba5ce3789a770a54304c432d4f8d0976d47448ebccc0bc60fd'

def read(p): return json.loads((ROOT / p).read_text(encoding='utf-8-sig'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rec(p):
    p = ROOT / p
    return dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(p), bytes=p.stat().st_size)
def write(p, d):
    p = ROOT / p; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False)+'\n', encoding='utf8')
def span(xs):
    xs = list(xs)
    return [min(xs), max(xs)]
def f(x): return f'{x:.6f}'.rstrip('0').rstrip('.')

def svg(name, title, elements, notes):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="850" viewBox="0 0 1200 850">',
           '<rect width="1200" height="850" fill="white"/>',
           '<style>text{font-family:Arial,sans-serif;fill:#17283c} .edge{stroke:#193f61;stroke-width:2;fill:#e7f0f7}.dim{stroke:#555;stroke-width:1;fill:none}</style>',
           f'<text x="35" y="38" font-size="23">{html.escape(title)}</text>',
           '<text x="35" y="65" font-size="14">H14 REVIEW DRAWING / mm / NOT TO SCALE / H13 saved STEP unchanged / NOT RELEASED FOR MACHINING</text>']
    out += elements
    for i, s in enumerate(notes): out.append(f'<text x="35" y="{625+i*24}" font-size="15">{html.escape(s)}</text>')
    out.append('</svg>')
    (M / 'drawings').mkdir(exist_ok=True)
    rendered = '\n'.join(out).replace('class="edge"', 'stroke="#193f61" stroke-width="2" fill="#e7f0f7"')
    rendered = rendered.replace('<text ', '<text font-family="Helvetica" fill="#17283c" ')
    (M / 'drawings' / name).write_text(rendered, encoding='utf8')

def make_inputs():
    frozen = ROOT/'verification/h13/fixtures/delivery-manifest.json'
    assert sha(frozen) == H13_SHA, 'H13 manifest anchor mismatch'
    release = read('mechanical/H13-fixtures/release-index.json')
    old = read('mechanical/H13-fixtures/custom-locator-drawing.json')
    cases = []
    for c in release['cases']:
        d = read(c['report']['path']); w,h,t = d['panel_size_mm']
        cases.append(dict(case_id=c['case_id'], panel_size_mm=[w,h,t], report=c['report'], assembly=c['assembly'],
            locators=d['locators'], comb_fastener_xy_mm=d['comb_fastener_xy_mm'],
            cover_fastener_xy_mm=d['cover_fastener_xy_mm'], machine_mount_xy_mm=d['machine_mount_xy_mm'],
            contacts=d['contacts'], flip_contract=d['flip_contract'], keepouts=d['keepouts'], tool_allocation=d['tool_allocation'],
            geometry=d['geometry_parameters'], parts=c['parts']))
    dims = {
      'status':'ENGINEERING_REVIEW_DIMENSIONS_NOT_SUPPLIER_APPROVED', 'units':'mm',
      'datums': {
        'fixture_A':'Lower nest machined bottom closure plane, nominal world Z=-22. Local retainer deviation e is signed upward from A; closure-offset term is -e.',
        'fixture_B':'Lower nest guide-bore ROUND axis, not panel artwork edge.',
        'fixture_C':'Vertical plane through both guide axes; +X follows panel X. Coordinates in case tables remain H13 panel frame.',
        'pin_Ap':'Flange bottom bearing plane; pin part length Ap to tip, not floating assembled world Z.',
        'pin_Bp':'Common turned stem/tip cylindrical axis.',
        'pin_Cp':'Midplane of keyed flange flats for relieved pin; align with relieved tip flats.',
        'keeper_Ak':'Top closure surface contacting fixture A; four feet define separate machine seating datum. Do not count the same flatness twice as closure offset and surface error.'},
      'pin': {'stem_diameter':[1.84,1.86], 'flange_diameter':[3.98,4.02], 'flange_thickness':[1.98,2.02],
              'Ap_to_tip_length':[22.33,22.37], 'relieved_tip_flat_width':[1.38,1.42],
              'key_flange_flat_width':[3.38,3.42], 'nominal_tip_z':0.4,
              'cylindrical_tip_stem_same_axis':True,
              'machining_candidates':{'axis_straightness_cylindricity_mm':0.005,'tip_to_stem_total_runout_mm':0.01,
                'flange_face_perpendicularity_to_Bp_mm':0.01,'tip_flat_parallelism_to_Cp_mm':0.01,
                'bearing_face_Ra_um':1.6,'sliding_stem_Ra_um':0.8,
                'edge_break':'Remove burrs; no specified chamfer geometry added to H13. Measure full-length minimum-diameter guiding band and effective tip length after deburr.'},
              'candidate_tolerances_status':'Engineering inspection proposals, not demonstrated process capability or supplier consent'},
      'lower': {'guide_diameter':[1.90,1.91], 'flange_pocket_diameter':[4.18,4.22],
                'pocket_depth_from_A':[2.08,2.12], 'key_pocket_flat_width':[3.58,3.62],
                'comb_clearance_diameter':[3.4,3.45], 'captured_nut_pocket_AF':[5.7,5.72],
                'nut_roof_from_A':[2.53,2.57],
                'guide_pair_axial_pitch_error_candidate_mm':0.02,
                'guide_pair_transverse_error_candidate_mm':0.02,
                'guide_axis_perpendicularity_candidate_mm_per_20mm':0.01,
                'closure_surface_flatness_candidate_mm':0.02,
                'comb_bearing_height_effective_error_candidate_mm':[-0.02,0.02],
                'unapproved':'All H14 machining limits beyond frozen nominal are proposed acceptance limits, not catalog tolerances.'},
      'keeper': {'nominal_top_z':-22,'nominal_plate_thickness':2,'plate_thickness_candidate':[1.98,2.02],
                 'nominal_foot_bottom_z':-32,'foot_height_from_Ak_candidate':[9.98,10.02],
                 'assembled_local_top_deviation_e_candidate':[-0.02,0.02],
                 'long_screw_end_hole_diameter':[3.6,3.65],
                 'local_deviation_e_scope':'Combined assembled closure fit, surface form and elastic seating effect. Separate measured terms must not be added again.'},
      'assembly_targets': {'locator_axial_float':[0.06,0.14], 'force_or_torque':None,
                'panel_NPTH_diameter_contract':None, 'panel_hole_position_contract':None,
                'panel_machine_alignment_error':None,'allowed_panel_strain':None,
                'required_usable_thread_flank_engagement':None,
                'actual_tool_socket_depth_and_HexPlus_profile':None},
      'known_H13_correction': {'old_diameter_clearance':old['guide_diameter_clearance_range_mm'],
                'correct_diameter_clearance':[0.04,0.07], 'correct_radial_clearance':[0.02,0.035],
                'old_projection_formula':'Assumed centered flange. H14 uses physical Ap-to-tip and actual lower-stop elevation.'},
      'cases':cases
    }
    write('mechanical/H14-manufacturing/dimensions.json', dims)
    bom=read('mechanical/H13-fixtures/hardware-bom.json')
    for p in bom['purchase_candidates']:
        p['quantity_six_fixtures']=6*p['quantity_per_fixture']
        p['incoming_actual_measurements']=None
        p['lot_certificate_and_stock_status']='PENDING_NO_ORDER'
    for p in bom['purchase_candidates']:
        if p['name'].endswith('screw'):
            p['official_head_height_range_mm']=[2.86,3.0]
            p['official_head_diameter_range_mm']=[5.32,5.5]
            p['thread_gauging']='M3x0.5 RH mating thread GO/NO-GO class and certificate to be agreed; no CAD-cylinder proof of thread quality.'
    bom['tools']=[{'mpn':'05027103001','manufacturer':'Wera','catalog':'950 PKL BM HexPlus 2.5, long arm112/short18, overall third dimension3',
          'actual_HexPlus_cross_section':None,'actual_socket_usable_depth':None,
          'restriction':'Long end is ball-ended. AF2.48 probe is a geometry test artifact, not this purchased tool. Full seating and safe final-torque tool selection need supplier/first-article confirmation.',
          'source':'verification/h13/fixtures/sources/Wera-05027103001.pdf'},
          {'mpn':'05028230001','manufacturer':'Wera','catalog':'395 AF5.5 nutdriver, shaft8.1x125, handle33x98',
          'actual_socket_depth':None,'source':'verification/h13/fixtures/sources/Wera-05028230001.pdf'}]
    bom['custom_parts']=[{'item':n,'quantity_six_fixtures':q,'status':'CUSTOM_DRAWING_NOT_CATALOG_SKU'} for n,q in
         [('lower_nest',6),('upper_comb',6),('retaining_plate_with_integral_feet',6),('round_locator',6),('relieved_keyed_locator',6),('measured_selected_shim',12)]]
    bom['incoming_acceptance_note']='Catalog limits and engineering acceptance ranges are separate. No purchase, stock, machining or test approval.'
    write('mechanical/H14-manufacturing/procurement.json',bom)
    return dims

def calculations(d):
    p=d['pin']; l=d['lower']; k=d['keeper']; out={}
    out['guide']={'diametral_clearance':span(b-s for b,s in itertools.product(l['guide_diameter'],p['stem_diameter'])),
        'radial_clearance':span((b-s)/2 for b,s in itertools.product(l['guide_diameter'],p['stem_diameter'])),
        'status':'H13_REPORTED_RANGE_CORRECTED_NOT_A_CAD_CHANGE'}
    ax=[(depth,thick,e,depth-thick-e) for depth,thick,e in itertools.product(l['pocket_depth_from_A'],p['flange_thickness'],k['assembled_local_top_deviation_e_candidate'])]
    out['axial_float']={'formula':'pocket_depth - flange_thickness - e (e positive upward)',
        'without_keeper_deviation':span(x-y for x,y in itertools.product(l['pocket_depth_from_A'],p['flange_thickness'])),
        'with_keeper_deviation':span(r[3] for r in ax),'all_endpoint_cases':ax,'target':[0.06,0.14],
        'status':'FAIL_TO_GUARANTEE_PROPOSED_INDEPENDENT_TOLERANCES',
        'selection':'Measure pocket, flange and assembled local keeper position; accept measured float only within0.06..0.14. Select/lap within separately approved process; do not force bolts to distort keeper.'}
    relief=lambda D,r,a: math.sqrt((D/2)**2-r*r+a*a)-a
    # Actual section is a disk clipped by X flats; corners limit X translation in a round hole.
    keyangles=[math.acos(a/r)-math.acos(b/r) for r,a,b in itertools.product([1.99,2.01],[1.69,1.71],[1.79,1.81])]
    theta=max(keyangles)
    rmax=.93; amax=.71; support=amax*math.cos(theta)+math.sqrt(rmax*rmax-amax*amax)*math.sin(theta)
    scenarios=[]
    for D in [2.0,1.95,1.92]:
        roundrel=D/2-rmax
        rel=relief(D,rmax,amax)
        rot=relief(D,rmax,support)
        # An explicit conservative sensitivity, not actual hole contract or 2D fit certificate.
        uncertain=0.15+0.02+2*(.035+2.16*.07/18.3)
        scenarios.append({'panel_hole_diameter':D,'round_center_relief':roundrel,'diamond_X_relief_no_rotation':rel,
            'diamond_X_relief_with_key_freeplay_bound':rot,'pair_X_relief_sum':roundrel+rot,
            'relative_pitch_error_sensitivity_bound':uncertain,'remaining_margin':roundrel+rot-uncertain,
            'status':'FAIL_TO_GUARANTEE_SENSITIVITY_NOT_ACTUAL_FIT_FAILURE'})
    out['pair_fit']={'formula':'s=sqrt(R_hole^2-r_tip^2+a_tip^2)-a_tip; rotated flat uses X support a*cos(theta)+sqrt(r^2-a^2)*sin(theta)',
        'nominal_centered_diamond_relief':relief(2,.925,.7),'incorrect_rectangle_relief_not_used':.3,
        'key_free_rotation_deg_nominal':math.degrees(math.acos(1.7/2)-math.acos(1.8/2)),
        'key_free_rotation_deg_endpoint_bound':math.degrees(theta),
        'scenarios':scenarios,
        'assumptions':'PARTIAL 1D X aligned-center sensitivity, no panel rotation and no elastic forcing. 0.15 is two opposite0.075 position shifts; vendor page does not define datum/correlation or confirm these NPTHs. Includes guide radial play and ideal clearance-induced tilt only. Does NOT include separately proposed axis perpendicularity, straightness, runout, flat parallelism, transverse errors or actual thermal/elastic effects. Therefore not a total GD&T worst-case bound. All tolerance quantities are assumptions until accepted/measured.',
        'actual_panel_NPTH_min_and_position_contract':None,
        'acceptance':'Actual two-hole pattern, keyed tip positions at both axial stops, side-stop clearances and panel seating must be measured/gauged. A single-hole GO test is insufficient. Measure transverse error and angular clocking; do not add theoretical free panel translation if side stops forbid it.'}
    out['fastener_cases']=[]
    for c in d['cases']:
        t=c['panel_size_mm'][2]; delta=.10 if t==1 else .16
        rows=[]
        for ds,es,w,H,L,roof,nh in itertools.product([-delta,delta],[-.02,.02],[.45,.55],[2.86,3],[29.7,30.3],[-19.47,-19.43],[2.15,2.4]):
            u=7+ds+es+w; tip=u-L; nb=roof-nh
            rows.append(dict(shim_delta=ds,bearing_error=es,washer=w,head_height=H,length=L,nut_roof=roof,nut_height=nh,
                             underhead=u,tip=tip,head_top=u+H,nut_bottom=nb,protrusion=nb-tip,geometric_nut_overlap=max(0,min(u,roof)-max(tip,nb))))
        projection=span(e+Lpin-22-(dt+dlower) for e,Lpin,dt,dlower in itertools.product([-.02,.02],[22.33,22.37],[-delta,delta],[-.02,.02]))
        # Both geometry and complete usable thread flank length must be distinguished.
        out['fastener_cases'].append({'case_id':c['case_id'],'correlated_endpoint_rows':rows,'state_count':len(rows),
          'underhead_range':span(x['underhead'] for x in rows),'head_top_range':span(x['head_top'] for x in rows),
          'tip_range':span(x['tip'] for x in rows),'tip_exposure_below_nut_range':span(x['protrusion'] for x in rows),
          'geometric_nut_overlap_range':span(x['geometric_nut_overlap'] for x in rows),
          'usable_full_thread_flank_engagement':None,
          'H13_tool_sweep_inheritance':'NOT a full-tolerance approval: H14 Main/Audio head top10.13..10.73 extends outside H13 geometry allocation10.29..10.71. Real tool must be checked at correlated measured stack; no H13 CAD/tool swept volume modified.',
          'locator_projection_when_at_lower_stop':projection,
          'projection_formula':'(keeper e -22 + pin Ap-to-tip) - (panel thickness delta + lower-contact height error); uses physical lower-stop state, not centered flange.',
          'shim_required_for_zero_nominal_compression':[.5-delta-.04,.5+delta+.04],
          'shim_available_H13':c['geometry']['shim_range_mm'],
          'shim_status':'FAIL_TO_GUARANTEE_CONTACT_PLANE_ERRORS_WITH_STOCK_RANGE',
          'contact_height_error_scope':'±.02 each lower and upper contact plane; extrema can require another.04 shim travel. Engineering sensitivity; actual contact map and preload must be measured.'})
    cover=[]
    for base,plate,e,wtop,wbot,L,H,nh,foot in itertools.product([3.98,4.02],[1.98,2.02],[-.02,.02],[.45,.55],[.45,.55],[9.8,10.2],[2.86,3],[2.15,2.4],[9.98,10.02]):
        u=-22+base+wtop; tip=u-L; nb=-22+e-plate-wbot-nh; ground=-22+e-foot
        cover.append([tip,nb,nb-tip,tip-ground,u+H])
    out['cover_fasteners']={'state_count':len(cover),'tip_range':span(x[0] for x in cover),'nut_bottom_range':span(x[1] for x in cover),
        'protrusion_range':span(x[2] for x in cover),'tip_to_machine_plane_range':span(x[3] for x in cover),
        'head_top_range':span(x[4] for x in cover),'actual_socket_depth':None,
        'note':'Base thickness4±.02, keeper2±.02, e±.02, Ak-to-foot height10±.02 are explicit independent engineering assumptions; e in this cover calculation is keeper closure-plane translation, not added again as foot height. Install underside nuts/locators and keeper OFF MACHINE.'}
    out['captured_nut']={'AF_clearance':span(a-b for a,b in itertools.product([5.7,5.72],[5.32,5.5])),
        'ideal_hex_free_rotation_max_deg':math.degrees(math.pi/6-math.acos(5.72*math.sqrt(3)/(2*5.32))),
        'axial_pocket_gap':span(depth-e-h for depth,e,h in itertools.product([2.53,2.57],[-.02,.02],[2.15,2.4])),
        'actual_antirotation_or_bearing_load_approval':None,
        'note':'Ideal regular hex only; DIN934 family data for corners/washer face is a separate vendor reference, not a certificate for Accu HPN lots. Test actual corner/chamfer contact and nut insertion/retention.'}
    out['physical_acceptance']='NOT_PERFORMED; mathematical/document checks are not machining, clamping, strain, dust or load approval'
    write('verification/h14/manufacturing/tolerance-stack-results.json',out)
    return out

def drawings(d, o):
    el=['<rect class="edge" x="130" y="520" width="240" height="48"/>','<rect class="edge" x="194" y="160" width="112" height="360"/>',
      '<text x="400" y="185" font-size="18">Flange OD 4.00 +/-0.02; thickness 2.00 +/-0.02</text>',
      '<text x="400" y="225" font-size="18">Ap = flange lower bearing face</text>',
      '<text x="400" y="270" font-size="18">Ap to tip 22.35 +/-0.02; stem/tip 1.85 +/-0.01</text>',
      '<text x="400" y="315" font-size="18">Bp = shared stem/tip axis; custom machined part</text>',
      '<circle class="edge" cx="570" cy="470" r="74"/>',
      '<path class="edge" d="M 805 421.6 A 74 74 0 0 1 917 421.6 L917 518.4 A74 74 0 0 1 805 518.4 Z"/>',
      '<text x="480" y="580" font-size="17">ROUND tip</text>', '<text x="775" y="580" font-size="17">RELIEVED disk; X flats 1.40 +/-0.02</text>']
    # Draw relieved tip with exact scaled clipped-circle geometry, not a rectangular proxy.
    a=.7*80; yy=math.sqrt(.925**2-.7**2)*80
    el[-3]=f'<path class="edge" d="M {860-a} {470-yy} A74 74 0 0 1 {860+a} {470-yy} L{860+a} {470+yy} A74 74 0 0 1 {860-a} {470+yy} Z"/>'
    svg('01-custom-locators.svg','H14-01 / ROUND and RELIEVED locating pins',el,[
       'Relieved flange: OD4.00 with X flats3.40 +/-0.02; tip flats share datum Cp. No catalog SKU.',
       'Guide bore1.90 +0.01/-0; diametral clearance0.04..0.07 (radial0.020..0.035).',
       'Pocket OD4.20 +/-0.02, depth2.10 +/-0.02 from A; key pocket flats3.60 +/-0.02.',
       'Actual guide/flat clocking, surface finish and functional two-hole gauge acceptance required.',
       'Nominal diamond X relief in a diameter2 hole:0.096477, NOT0.30 mm.'])
    svg('02-axial-fastener-stacks.svg','H14-02 / Assembled closure and fastener sections',[
       '<rect class="edge" x="95" y="220" width="340" height="110"/><rect class="edge" x="95" y="340" width="340" height="60"/>',
       '<rect x="215" y="274" width="100" height="66" fill="white" stroke="#254f6c"/><rect class="edge" x="226" y="280" width="78" height="52"/>',
       '<rect class="edge" x="247" y="130" width="36" height="150"/><text x="95" y="112" font-size="18">Locator pocket / A at Z=-22</text>',
       '<text x="95" y="437" font-size="17">float = depth - flange - e</text>',
       '<rect class="edge" x="660" y="180" width="200" height="35"/><rect class="edge" x="713" y="145" width="94" height="35"/>',
       '<rect class="edge" x="742" y="215" width="35" height="265"/><rect class="edge" x="711" y="405" width="98" height="45"/>',
       '<rect class="edge" x="650" y="450" width="220" height="40"/><rect x="731" y="450" width="57" height="40" fill="white"/>',
       '<text x="900" y="180" font-size="16">M3x30 + washer</text><text x="900" y="425" font-size="16">Captive DIN934 nut</text>',
       '<text x="650" y="535" font-size="17">End clearance diameter3.6 through keeper</text>'],[
       'Local keeper top e is positive UP; target float0.06..0.14 requires measured selection.',
       'Independent depth/flange +/-0.02 plus e +/-0.02 gives0.04..0.16: NOT tolerance-guaranteed.',
       'Long M3x30 length29.7..30.3 is engineering incoming range, NOT a catalog tolerance claim.',
       'Compute head/washer/shim and tool for the SAME state; full nut axial overlap is not usable thread proof.',
       'Bottom nutdriver socket depth and real HexPlus tip seating remain unqualified.'])
    for c in d['cases']:
        w,h,t=c['panel_size_mm']; s=4.2; x0=130;y0=160
        elements=[f'<rect class="edge" x="{x0-12*s}" y="{y0-12*s}" width="{(w+24)*s}" height="{(h+24)*s}"/>',
          f'<rect x="{x0}" y="{y0}" width="{w*s}" height="{h*s}" stroke="#777" fill="none" stroke-dasharray="6,4"/>']
        groups=[('G', [p['xy_mm'] for p in c['locators']],1.9),('C',c['comb_fastener_xy_mm'],3.4),('K',c['cover_fastener_xy_mm'],3.4),('M',c['machine_mount_xy_mm'],5.5)]
        for prefix,pts,diam in groups:
            for i,(x,y) in enumerate(pts):
                elements += [f'<circle cx="{x0+x*s}" cy="{y0+y*s}" r="{diam*s/2}" stroke="#a03c32" fill="white"/>',
                  f'<text x="{x0+x*s+9}" y="{y0+y*s-9}" font-size="13">{prefix}{i+1} ({f(x)},{f(y)})</text>']
        svg('holes-'+c['case_id'].replace('/','-')+'.svg','H14 / '+c['case_id']+' / Coordinate drilling review',elements,[
          'Panel frame unchanged; dashed rectangle is panel, outer rectangle is lower/keeper footprint.',
          'G: guide1.90; final pocket from underside, no backfill after union. Case JSON identifies round/keyed.',
          'C: comb through3.40; bottom captive AF5.70 pocket; keeper end-clearance3.60.',
          'K: retainer M3 clearance3.40; M: existing machine mounting5.50; machine bolts/pattern pending.',
          'Do not fabricate from the sketch alone: use bound H13 STEP and dimensions.json; no CAD modified.'])

def first_article(d):
    items=[
      ('lot_material','Certificates, grade/laminate batch, blank thickness; finish/ESD verification','PENDING_SUPPLIER'),
      ('guide_bore','Measure both guide diameters at mouth and engagement end; cylindricity and axis','ENGINEERING_CANDIDATE'),
      ('pin_diameter','Stem/tip minimum/maximum along actual guiding length','1.84..1.86'),
      ('pin_Ap_tip','Flange bottom to tip after deburring','22.33..22.37'),
      ('flange','OD/thickness/key flats; corner and face condition','dimensions.json'),
      ('pocket','Depth/OD/key flats at both stations','dimensions.json'),
      ('local_e','Assembled keeper surface at each locator relative A; do not duplicate flatness term','-0.02..0.02 sensitivity, not accepted capability'),
      ('axial_float','Measure pin travel at each locator after keeper fully seated','0.06..0.14'),
      ('guide_pitch','Axis pitch, transverse mismatch, perpendicularity to A','candidate +/-0.02 pitch/transverse; measured actual fit controls'),
      ('panel_holes','Both actual NPTH diameter/form/centers; no single-hole substitution','vendor limits unresolved'),
      ('tip_pair','Actual keyed tip pattern at both axial stops, biased toward fit extremes','functional paired GO/NO-GO plan pending gauge design'),
      ('key_clocking','Measure free rotation and tip flat direction vs Cp','actual fit; ideal maximum is not certificate'),
      ('panel_seat','Both locators engage; all side stops and lower contact patches clear, no force','zero-force seating by approved method; force threshold null'),
      ('shim','Select actual two shims from panel/contact maps; do not use only nominal panel thickness','zero nominal compression formula; preload target null'),
      ('washer','ID/OD/thickness per actual lot','DIN125 actual official ranges'),
      ('long_screw','Underhead length/head/socket depth; complete threaded region/chamfer','29.7..30.3 incoming engineering limit'),
      ('short_screw','Underhead length/head/socket depth; complete threaded region','9.8..10.2 incoming engineering limit'),
      ('nut','AF/across-corners/height/washer face/entry chamfer; seating/no-spin','catalog plus physical capture check'),
      ('thread_gauge','Confirm RH M3x0.5 class and calibrated GO/NO-GO pairing','supplier agreement pending'),
      ('thread_engagement','Usable full-flank overlap excluding screw/nut chamfers; actual tip exposure','required minimum not yet load-qualified'),
      ('real_tool','Purchased HexPlus/ball-end and nutdriver seating, depth and actual same-stack access','AF2.48 probe cannot certify AF2.5 purchased tool'),
      ('machine_mount','Pattern/fasteners/flat feet/table gap and screw ends','selected hardware null'),
      ('preload','Clamping force/torque, strain at Mic MLCC, repeated-cycle wear','null until approved experiment'),
      ('routing','Cutter runout/feed/rpm/flute/shank/collet/extraction vs actual fixture','nominal H13 only'),
      ('dust','Protect Mic top ports, extraction, cleaning and electrical/voice recheck','unqualified; no compressed-air recipe invented'),
      ('depanel','Cut sequence0,2,1,3; every freed board and frame retained and lifted','Mic no hand snapping; A-up only cutting candidate'),
      ('RF_power','Main unpowered during cutter transient RF keepout entry','mandatory process exception, not RF operation approval'),
      ('CPL_orientation','A/B physical flip and board identity/zero angle against assembly machine','not approved by drawings')]
    forms={'status':'BLANK_NOT_MEASURED','cases':[]}
    for c in d['cases']:
        forms['cases'].append({'case_id':c['case_id'],'operator':None,'date':None,'machine':None,'instrument_calibration':None,
          'rows':[dict(id=i,instruction=instruction,acceptance_basis=basis,actual=None,unit=None,uncertainty=None,result='NOT_MEASURED',evidence=None) for i,instruction,basis in items]})
    write('mechanical/H14-manufacturing/first-article-blank.json',forms)
    (M/'first-article-blank.md').write_text('# H14 首件空表\n\n每套分别填写 JSON；当前六套所有 actual 均为 null。不得用 H13 名义几何通过填作实测通过。\n\n'+
       '\n'.join(f'- **{i}**：{instruction}；依据 {basis}；实测 ______；不确定度 ______；结果 ______。' for i,instruction,basis in items),encoding='utf8')

def verify(d,o):
    checks=[]
    def ck(name,ok,**detail):checks.append(dict(id=name,pass_check=bool(ok),**detail))
    man=read('verification/h13/fixtures/delivery-manifest.json'); seen={}
    for a in man['files']+man['source_bindings']:
        if a['path'] in seen: assert seen[a['path']]==a['sha256']
        seen[a['path']]=a['sha256']
    for path,h in seen.items():ck('source:'+path, (ROOT/path).is_file() and sha(ROOT/path)==h)
    ck('H13_manifest_anchor',sha(ROOT/'verification/h13/fixtures/delivery-manifest.json')==H13_SHA)
    ck('six_case_ids',len(d['cases'])==6 and len({c['case_id'] for c in d['cases']})==6)
    for c in d['cases']:
        ck('nominal_contacts:'+c['case_id'],len(c['contacts'])>=4 and all(p['paired_support'] for p in c['contacts']))
        ck('source_report:'+c['case_id'],sha(ROOT/c['report']['path'])==c['report']['sha256'])
        ck('pin_length:'+c['case_id'],all(abs(p['bbox_mm'][5]-p['bbox_mm'][2]-22.35)<1e-7 for p in c['parts'] if p['name'].startswith('locating_pin_')))
        ck('true_hole_pitch:'+c['case_id'],abs(abs(c['locators'][0]['xy_mm'][0]-c['locators'][1]['xy_mm'][0])-(c['panel_size_mm'][0]-20))<1e-9)
        ck('each_29_parts:'+c['case_id'],len(c['parts'])==29)
    ck('correct_clearance',all(abs(a-b)<1e-12 for a,b in zip(o['guide']['diametral_clearance'],[.04,.07])))
    ck('axial_failure_not_hidden',o['axial_float']['status'].startswith('FAIL') and abs(o['axial_float']['with_keeper_deviation'][0]-.04)<1e-9 and abs(o['axial_float']['with_keeper_deviation'][1]-.16)<1e-9)
    ck('clipped_disk_nominal_relief',abs(o['pair_fit']['nominal_centered_diamond_relief']-.096476616)<1e-8)
    ck('all_sensitivity_margin_failures_visible',all(x['remaining_margin']<0 for x in o['pair_fit']['scenarios']))
    for c in o['fastener_cases']:
        ck('correlated_state_extrema:'+c['case_id'],c['state_count']==128 and all(abs(r['underhead']+r['head_height']-r['head_top'])<1e-9 for r in c['correlated_endpoint_rows']))
        ck('geometric_nut_overlap:'+c['case_id'],all(abs(r['geometric_nut_overlap']-r['nut_height'])<1e-8 for r in c['correlated_endpoint_rows']))
        ck('usable_thread_not_invented:'+c['case_id'],c['usable_full_thread_flank_engagement'] is None)
    forms=read('mechanical/H14-manufacturing/first-article-blank.json')
    ck('all_168_measurements_blank',sum(len(c['rows']) for c in forms['cases'])==168 and all(r['actual'] is None and r['result']=='NOT_MEASURED' for c in forms['cases'] for r in c['rows']))
    ck('8_review_SVGs',len(list((M/'drawings').glob('*.svg')))==8)
    report={'status':'DOCUMENT_AND_ARITHMETIC_CHECK_ONLY','checks':checks,'passed':sum(x['pass_check'] for x in checks),'count':len(checks),
       'all_pass':all(x['pass_check'] for x in checks),'unique_frozen_sources_verified':len(seen),
       'physical_manufacturing_pass':False,'conditional_engineering_gates':[
        {'id':'AXIAL_FLOAT','status':'FAIL_TO_GUARANTEE'}, {'id':'TWO_PIN_PATTERN','status':'FAIL_TO_GUARANTEE_SENSITIVITY_CONTRACT_UNKNOWN'},
        {'id':'SHIM_CONTACT_HEIGHT','status':'FAIL_TO_GUARANTEE_STOCK_RANGE'}, {'id':'THREAD_TOOL_MATERIAL_PRELOAD','status':'PENDING_MEASUREMENT_AND_SUPPLIER'}]}
    write('verification/h14/manufacturing/document-consistency.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='checks'}))
    if not report['all_pass']:raise SystemExit('DOCUMENT CHECK FAILURE (retained in report)')

if __name__=='__main__':
    d=make_inputs();o=calculations(d);drawings(d,o);first_article(d);verify(d,o)
