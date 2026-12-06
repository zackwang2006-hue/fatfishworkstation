"""Conservative measured radial-fit screen; never edits CAD or releases production.

Diameter-derived values must be envelope bounds across recorded specimens/depths.
The residual offset follows ONE allowed rigid alignment of the complete pin pair.
This tool does not solve that metrology/alignment problem or assess strength.
"""
import argparse, json, math
from pathlib import Path

def evaluate(d, simulation=False):
    missing=[]; invalid=[]
    def required(obj,key,label):
        v=obj.get(key)
        if v is None or v=='' or v==[]: missing.append(label)
        return v
    def number(obj,key,label,nonnegative=True):
        v=required(obj,key,label)
        if v is None: return None
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or (nonnegative and v<0):
            invalid.append(label); return None
        return float(v)
    mode='SIMULATION' if simulation else 'PHYSICAL_RECORD_SCREEN'
    required(d,'recipe_id','recipe_id'); required(d,'condition_id','condition_id')
    required(d,'measurement_evidence','measurement_evidence')
    ids=required(d,'specimen_ids','specimen_ids')
    if ids and (not isinstance(ids,list) or len(ids)<3 or len(set(ids))!=len(ids)):
        invalid.append('three_or_more_unique_specimen_ids_required')
    if not simulation and d.get('source_kind')!='physical_measured':
        missing.append('physical_measured_source_required')
    if simulation and d.get('source_kind')!='synthetic': invalid.append('simulation_requires_explicit_synthetic_source')
    limits=d.get('limits') or {}
    required(limits,'approval_id','approved_operating_limits')
    required(limits,'condition_id','limits_condition_id')
    lo=number(limits,'required_min_gap_mm','operating_min')
    hi=number(limits,'allowed_max_gap_mm','operating_max')
    if lo is not None and hi is not None and hi<lo: invalid.append('reversed_operating_limits')
    if d.get('condition_id') and limits.get('condition_id') and d['condition_id']!=limits['condition_id']:
        invalid.append('condition_mismatch')
    coated=d.get('dimensions_include_coating')
    if not isinstance(coated,bool): missing.append('dimensions_include_coating')
    coat=number(d,'additional_coating_allowance_mm','additional_coating_allowance')
    if coated is True and coat is not None and coat!=0: invalid.append('coating_double_count')
    paired=d.get('paired_pins')
    if not isinstance(paired,bool): missing.append('paired_pins')
    if paired: required(d,'common_rigid_alignment_record','common_rigid_alignment_record')
    rows=d.get('measurements') or []
    if not rows: missing.append('measurements')
    results=[]; pins={}; keys=set()
    for i,row in enumerate(rows):
        label=f'measurements[{i}]'
        pin=required(row,'pin_id',label+'.pin_id'); depth=number(row,'depth_mm',label+'.depth_mm')
        if pin and depth is not None:
            key=(pin,depth)
            if key in keys: invalid.append(label+'.duplicate_pin_depth')
            keys.add(key); pins.setdefault(pin,set()).add(depth)
        observed=required(row,'observed_specimen_ids',label+'.observed_specimen_ids')
        if observed and ids and set(observed)!=set(ids): invalid.append(label+'.incomplete_repeat_coverage')
        names=['female_min_mm','female_max_mm','male_min_mm','male_max_mm','residual_offset_mm','unmodeled_allowance_mm','combined_radial_uncertainty_mm']
        values={k:number(row,k,label+'.'+k) for k in names}
        if any(v is None for v in values.values()) or coat is None: continue
        f0,f1,m0,m1=(values[k] for k in names[:4])
        if min(f0,f1,m0,m1)<=0 or f0>f1 or m0>m1:
            invalid.append(label+'.diameter_bounds'); continue
        err=values['residual_offset_mm']+values['unmodeled_allowance_mm']+values['combined_radial_uncertainty_mm']
        gmin=(f0-m1)/2-err-coat
        gmax=(f1-m0)/2+err
        results.append({'pin_id':pin,'depth_mm':depth,'measured_radial_min_mm':(f0-m1)/2,
                        'effective_min_mm':gmin,'effective_max_mm':gmax})
    if paired is True and len(pins)!=2:
        missing.append('two_pins_required')
    if paired is False and len(pins)!=1:
        invalid.append('single_pin_mode_requires_one_pin')
    if not pins or any(len(z)<2 or min(z)!=0 or max(z)<=0 for z in pins.values()):
        missing.append('every_pin_mouth_and_engaged_depth_required')
    if pins:
        engaged=d.get('engagement_depth_mm') or {}
        for pin,z in pins.items():
            e=number(engaged,pin,'engagement_depth_mm.'+pin)
            if e is not None and (e<=0 or (len(z)>=2 and abs(max(z)-e)>1e-9)): invalid.append('engagement_depth_not_observed.'+pin)
    tests=d.get('functional_tests') or []
    mandatory={'endface_and_tip_gaps','assembly_force','adhesive_or_retention','no_cracks'}
    if paired: mandatory.add('simultaneous_insertion')
    if not mandatory.issubset({t.get('name') for t in tests}): missing.append('mandatory_functional_tests')
    if len({t.get('name') for t in tests})!=len(tests): invalid.append('duplicate_functional_test')
    failed_tests=[]
    for t in tests:
        name=t.get('name')
        if name in mandatory or t.get('required'):
            required(t,'approved_criterion','criterion.'+str(name))
            required(t,'evidence','evidence.'+str(name))
            if not isinstance(t.get('passed'),bool): missing.append('result.'+str(name))
            elif t['passed'] is False: failed_tests.append(name)
    if invalid: status='INVALID_INPUT'
    elif missing: status='BLOCKED_MISSING_EVIDENCE'
    elif failed_tests: status='REJECT_FUNCTIONAL'
    elif any(x['effective_min_mm']<lo or x['effective_max_mm']>hi for x in results): status='REJECT_GAP_BOUNDS'
    else: status='MEETS_ENTERED_LIMITS_REQUIRES_ENGINEERING_REVIEW'
    return {'mode':mode,'status':status,'missing':sorted(set(missing)),'invalid':sorted(set(invalid)),
      'failed_functional_tests':failed_tests,'radial_envelopes':results,
      'manufacturing_release':False,'geometry_modified':False,
      'limits':['Cylindrical radial gap only. Not hex antirotation, countersink contact, seal, load/stability or global printing qualification.',
                'No inference of actual physical truth from a filled record. Evidence and operator approval must be reviewed.',
                'Selected CAD rung is not a measured minimum. No largest-rung auto-selection.']}

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input'); ap.add_argument('--output',required=True); ap.add_argument('--simulate',action='store_true')
    a=ap.parse_args()
    d=json.loads(Path(a.input).read_text(encoding='utf-8-sig'))
    result=evaluate(d,a.simulate)
    with Path(a.output).open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({'status':result['status'],'mode':result['mode']}))
