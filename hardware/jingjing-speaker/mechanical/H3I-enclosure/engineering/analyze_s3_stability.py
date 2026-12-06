"""S3 integrated rigid-body interval study; writes only this engineering directory.

Does not modify S2 history, native EDA, CAD, or claim tested mechanics.
The original interval solver is imported read-only, with all heights explicitly
converted from world Z to the actual S3 ground plane.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
OLD = PROJECT / 'mechanical/H3S-stability'
sys.path.insert(0, str(OLD))
from analyze_stability import study, hull, G, BUDGET

SOURCE = HERE.parent / 'cad-report.json'
VARIATIONS = [
    ('nominal', dict(polymer=0, steel=0, aluminium=0, elastomer=0)),
    ('mixed', dict(polymer=.20, steel=.05, aluminium=.05, elastomer=.20)),
    ('all20', dict(polymer=.20, steel=.20, aluminium=.20, elastomer=.20)),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def material(p):
    if 'pad_' in p['name'] or p['kind'] == 'seal': return 'elastomer'
    density = p['density_g_cm3']
    return {1.15: 'polymer', 7.9: 'steel', 2.7: 'aluminium'}[density]


def remaining_budget():
    # Same-thickness area scaling is an engineering hypothesis, not a physical
    # bound. Do not volume-integrate the unclosed character mesh.
    out = []
    for old in BUDGET[:4]:
        b = copy.deepcopy(old)
        b['id'] = 'S3_unbuilt_' + old['id']
        b['mass_g'] = [v * 1.20**2 for v in old['mass_g']]
        b['com_mm'] = [[v * 1.20 for v in a] for a in old['com_mm']]
        b['basis'] = 'Unbuilt300mm outer shell/decoration scenario: old250mm mass allocation x1.44 assuming same wall thickness; coordinates x1.20. Not a measured or guaranteed bound. Body allocation excludes the separately counted CAD service cover/carrier; openings have no mass credit.'
        out.append(b)
    out.extend([
        {'id':'S3_loaded_PCBs', 'category':'unweighed_hardware', 'mass_g':[30,60],
         'com_mm':[[-12,12],[0,23],[89,122]],
         'basis':'Both unchanged board outlines and assembled parts incl board headers; mass not weighed; no artificial scaling of electronics.'},
        {'id':'S3_speaker', 'category':'unweighed_hardware', 'mass_g':[15,30],
         'com_mm':[[-1,1],[27.5,34],[148,152]],
         'basis':'40.2x6.5 driver at rear-facing CAD position; gasket/clamp are separately counted fromCAD.'},
        {'id':'S3_harness_and_unmodelled_fixings', 'category':'unweighed_hardware', 'mass_g':[8,20],
         'com_mm':[[-15,15],[0,38],[80,150]],
         'basis':'Ribbon and two female connectors, speaker lead, adhesives/remaining small mountings; excludes every fastener already represented bypositive CAD mass.'},
    ])
    return out


def cad_groups(parts, variation):
    out = []
    # Separate low stand and upper carrier material multipliers: a conservative
    # sensitivity to differing printed fill/real densities, not shared error.
    for region in ['stand', 'upper']:
        for mat in ['polymer', 'steel', 'aluminium', 'elastomer']:
            selected = [p for p in parts if ('stand' if p['kind']=='stand' else 'upper') == region and material(p)==mat]
            if not selected: continue
            mass = sum(p['mass_estimate_g'] for p in selected)
            xyz = sum(p['mass_estimate_g'] * np.array(p['com_mm']) for p in selected) / mass
            v = variation[mat]
            out.append({'id':f'S3_CAD_{region}_{mat}', 'category':f'actual_CAD_{region}',
                        'mass_g':[mass*(1-v), mass*(1+v)], 'com_mm':[[float(x),float(x)] for x in xyz],
                        'basis':f'ActualCADvolume*density; {100*v:g}% sensitivity, not manufacturing/material tolerance; separate region multiplier.',
                        'parts':[p['name'] for p in selected]})
    return out


def polygon(centers, radius):
    if radius==0: return hull(centers)
    a = np.arange(64)*2*np.pi/64
    return hull(np.concatenate([c+radius*np.column_stack([np.cos(a),np.sin(a)]) for c in centers]))


def main():
    source_bytes = SOURCE.read_bytes()
    srcsha = hashlib.sha256(source_bytes).hexdigest()
    data = json.loads(source_bytes)
    parts = [p for p in data['parts'] if p['density_g_cm3']>0 and p['mass_estimate_g'] is not None]
    stand = [p for p in parts if p['kind']=='stand']
    upper = [p for p in parts if p['kind']!='stand']
    mstand = sum(p['mass_estimate_g'] for p in stand)
    assert abs(mstand-data['stand_mass_estimate_g'])<1e-8
    xyz = sum(p['mass_estimate_g']*np.array(p['com_mm']) for p in stand)/mstand
    assert np.max(np.abs(xyz-np.array(data['stand_COM_mm'])))<1e-8
    for p in parts:
        assert abs(p['mass_estimate_g']-p['volume_mm3']/1000*p['density_g_cm3'])<1e-8
    ground = data['stand_ground_z']; centers=np.array(data['stand_foot_centres_xy'],float)
    force_world_heights = [100,200,250,300]
    force_heights = [int(z-ground) for z in force_world_heights]
    target = int(200-ground)
    rows=[];three=[]; budgets={}
    remaining = remaining_budget()
    for label,var in VARIATIONS:
        world_budget=remaining+cad_groups(parts,var)
        budget=copy.deepcopy(world_budget)
        for b in budget:
            b['com_mm'][2]=[z-ground for z in b['com_mm'][2]]
        budgets[label]={'world_budget':world_budget,'above_ground_budget':budget}
        for radius in [0,4]:
            poly=polygon(centers,radius)
            r=study(poly,budget,0,force_heights,target)
            r.update(density_case=label,effective_contact_radius_mm=radius,
                     support_hull_xy_mm=poly.tolist(),mass_budget=budget,
                     force_height_above_ground_mm=target,force_world_z_mm=200,
                     ground_world_z_mm=ground,minimum_mu_for_1N=1/(r['mass_g_range'][0]/1000*G),
                     minimum_mu_for_10deg=math.tan(math.radians(10)))
            r['sliding_force_at_minimum_mass_N']={str(mu):mu*r['mass_g_range'][0]/1000*G for mu in [.1,.2,.3,.5]}
            rows.append(r)
        for missing in range(4):
            for radius in [0,4]:
                active=np.delete(centers,missing,axis=0)
                poly=polygon(active,radius)
                r=study(poly,budget,0,force_heights,target)
                r.update(density_case=label,effective_contact_radius_mm=radius,
                         missing_pad_index=missing,missing_pad_center_xy_mm=centers[missing].tolist(),
                         support_hull_xy_mm=poly.tolist(),force_height_above_ground_mm=target,
                         ground_world_z_mm=ground,warning='One unloaded pad at unchanged attitude; rocking/recontact not solved.')
                three.append(r)
    # Coarse spine calculation, actual nominal section16x3 and upper fixingz106.
    # The reference base bracket is treated as a perfect clamp atz0 solely for
    # this screen; bolts, print strength, contact and preload remain open.
    upper_budget=[b for b in budgets['all20']['world_budget'] if b['category']!='actual_CAD_stand']
    axis_y=51.5
    gravity_moments=[]
    for side in [-1,1]:
        total=0
        for b in upper_budget:
            y=b['com_mm'][1][0 if side<0 else 1]
            signed=(y-axis_y)*side
            m=b['mass_g'][1 if signed>=0 else 0]
            total += m*G/1000*signed
        gravity_moments.append(total)
    gravity_abs=max(gravity_moments)
    b,t,L,E=16,3,106,200000
    I=b*t**3/12; Inet=(b-3.4)*t**3/12
    beam=[]
    for height in [200,300]:
        F=1.0;Mgravity=gravity_abs;Mtip=F*(height-L)+Mgravity;Mbase=F*height+Mgravity
        delta=F*L**3/(3*E*I)+Mtip*L**2/(2*E*I)
        theta=F*L**2/(2*E*I)+Mtip*L/(E*I)
        beam.append({'force_N':F,'force_world_z_mm':height,'base_moment_Nmm_conservative_gravity_addition':Mbase,
                     'nominal_gross_bending_stress_MPa':Mbase/(I/(t/2)),
                     'nominal_net_section_stress_at_3p4mm_hole_MPa':Mbase/(Inet/(t/2)),
                     'upper_attachment_deflection_mm_gross_perfect_clamp':delta,
                     'upper_attachment_rotation_rad_gross_perfect_clamp':theta,
                     'loadpoint_displacement_mm_rigid_extension_estimate':delta+theta*(height-L),
                     'additional_joint_couple_force_N_at12mm_hole_spacing':Mbase/12,
                     'note':'Stress concentration, local bearing/bolt bending, bracket slip, print anisotropy, buckling/torsion, preload and thread retention are excluded. Couple uses base moment as conservative joint screen; not a bolt stress analysis.'})
    snapshot=HERE/'input-snapshots';snapshot.mkdir(exist_ok=True)
    (snapshot/(srcsha+'.json')).write_bytes(source_bytes)
    assert digest(SOURCE)==srcsha,'CAD changed while calculation running; rerun'
    report={
        'revision':'H3I-I1-S3','status':'RIGID_BODY_INTERVAL_AND_BEAM_SCREEN_NOT_PHYSICAL_VALIDATION',
        'source_cad_report_sha256':srcsha,'source_cad_report':'mechanical/H3I-enclosure/cad-report.json',
        'script_sha256':digest(Path(__file__)),'interval_solver_sha256':digest(OLD/'analyze_stability.py'),
        'CAD_physical_mass_part_count':len(parts),'CAD_stand_part_count':len(stand),
        'stand_mass_nominal_g':mstand,'stand_COM_world_mm':xyz.tolist(),
        'upper_CAD_mass_nominal_g':sum(p['mass_estimate_g'] for p in upper),
        'unbuilt_or_unweighed_mass_range_g':[sum(b['mass_g'][i] for b in remaining) for i in [0,1]],
        'mass_budget_warning':'All unbuilt ranges are engineering scenarios, not guaranteed bounds. Same-thickness area scaling of four outer-geometry groups is not a print mass estimate. No open-mesh volume integration; CADcarrier/cover/seals/fasteners replace old internalframe allowance without duplicate counting.',
        'ground_world_z_mm':ground,'pad_centers_xy_mm':centers.tolist(),'physical_pad_radius_mm':5,
        'force_world_heights_mm':force_world_heights,'force_heights_above_ground_mm':force_heights,
        'goals':'Independent self-set10deg incline and1N horizontal atworldZ200=215mm aboveground. PrimaryR0 polygon uses only loaded padcenters; R4 sensitivity assumes load spreads over4mmradius. Not an external standard or simultaneous combined test.',
        'footprint_cases':rows,'three_pad_sensitivity':three,'budget_definitions':budgets,
        'spine_screen':{'section_mm':[16,3],'actual_CAD_spine_world_z_extent_mm':[0,114],
                        'effective_load_attachment_height_mm':L,'gross_Iweak_mm4':I,
                        'nominal_net_Iweak_at3p4mm_hole_mm4':Inet,'E_MPa_assumption':E,
                        'reference':'Outokumpu Core304 official datasheet table7 p10 E200GPa; CAD material/dimensions still reference assumptions, no purchasedmaterial certificate.',
                        'reference_url':'https://www.outokumpu.com/-/media/files/products/core/outokumpu-core-range-datasheet.pdf',
                        'max_upper_gravity_offset_moment_Nmm_all20':gravity_abs,'load_cases':beam,
                        'passed_strength_or_joint_test':False},
        'unverified':['Allfourpads loaded/coplanar and mu are unmeasured','Realprinted shelling/mass/COM unknown','Rigid character-to-carrier path not fully realized in the skin','Rootbracket bolts omittedfromCAD; preload and strength pending','Actual ribbon/microutes and complete160-feature PCB placement not solved','No tip/slide/impact/pull/thermal/acoustic physicaltest'],
    }
    save(HERE/'s3-stability.json',report)
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout='constrained')
    for label,_ in VARIATIONS:
        r=next(r for r in rows if r['density_case']==label and r['effective_contact_radius_mm']==0)
        axs[0].plot(force_world_heights,[r['worst_horizontal_force_N_by_height_mm'][str(h)] for h in force_heights],marker='o',label=label)
    axs[0].axhline(1,color='red',ls='--',label='1N target at worldZ200')
    axs[0].set(xlabel='Force application world Z / mm',ylabel='Worst-budget tipping force / N',title='S3: four pad centers (R0)')
    axs[0].legend();axs[0].grid()
    p=polygon(centers,0);axs[1].fill(*p.T,alpha=.15,label='Four loaded centers')
    r=next(r for r in rows if r['density_case']=='all20' and r['effective_contact_radius_mm']==0)
    box=np.array(r['com_axis_bounds_mm']);axs[1].add_patch(plt.Rectangle(box[:2,0],*(box[:2,1]-box[:2,0]),alpha=.4,color='red',label='COM axis bounds'))
    for c in centers:axs[1].add_patch(plt.Circle(c,5,fill=False))
    worst=min((r for r in three if r['density_case']=='all20' and r['effective_contact_radius_mm']==0),key=lambda r:r['minimum_signed_margin_mm'])
    p=np.array(worst['support_hull_xy_mm']);axs[1].plot(*np.vstack([p,p[0]]).T,color='purple',label='Worst three-center case')
    axs[1].axis('equal');axs[1].grid();axs[1].legend(fontsize=8)
    axs[1].set(xlabel='X / mm',ylabel='Y rearward / mm',title='Contact and rigid link not physically proven')
    fig.savefig(HERE/'s3-stability-overview.png',dpi=180);plt.close(fig)
    for r in rows: print(r['density_case'],'R'+str(r['effective_contact_radius_mm']),'mass',r['mass_g_range'],'F215',r['worst_horizontal_force_N_by_height_mm']['215'],'F315',r['worst_horizontal_force_N_by_height_mm']['315'],'tilt',r['critical_tilt_min_deg'],'mu',r['minimum_mu_for_1N'])
    print('WORST_THREE_PAD_MARGIN',min(r['minimum_signed_margin_mm'] for r in three))
    print('SOURCE',srcsha,'RESULT',digest(HERE/'s3-stability.json'))


if __name__=='__main__': main()
