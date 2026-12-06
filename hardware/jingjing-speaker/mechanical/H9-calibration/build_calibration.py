"""Bind all twenty existing coupons to a practical, blank measurement workflow."""
from pathlib import Path
import hashlib, json
R=Path(__file__).resolve().parents[2]
O=Path(__file__).resolve().parent
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def put(name,d):
    with (O/name).open('x',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)

# Each method addresses the real feature, not just a generic caliper pass.
methods={
'C01':('C02','孔口/中段/近底两方向孔径、有效深度；用经校准针规分档给孔径上下界，小盲孔深处无法量到时记缺测，不以孔口值替代。','diameter_min_mm diameter_max_mm depth_min_mm axis_residual_mm','单销插入力、退出力、底隙；整腿/颈双定位另验'),
'C02':('C01','销根/中/端的正交外径、自由长、轴线弯曲；低接触力或光学测量，薄销不能被夹弯后读数。','diameter_min_mm diameter_max_mm length_max_mm straightness_mm','作为同工艺实际公件，禁止用名义3mm代替实测'),
'C03':('C04','Ø2.4公销对应孔径及4mm深度；仅单孔筛选，不能代替整臂9mm双销孔距与隐藏舌面。','diameter_min_mm diameter_max_mm depth_min_mm axis_residual_mm','实际双臂是公销、前躯为母孔；原位双销同时装入另验'),
'C04':('C03','测销根/中/端直径、3.7mm自由长度与直线度。','diameter_min_mm diameter_max_mm length_max_mm straightness_mm','单销筛选通过后仍需整臂双销试装'),
'C05':('M2-NUT','三对对边、袋高、穿孔与侧入口；用实际M2螺母侧入，检查承压顶面和工具路径。','pocket_AF_min_mm pocket_AF_max_mm pocket_height_min_mm through_min_mm','自由转角、指定载荷下防转、重复装拆/裂纹；大档可能整圈空转'),
'C06':('MAGNET-2/MAGNET-3','分别记录两种实际磁体外径/厚度，孔径与深度；胶种/胶层/极性/磁面间距单独记录。','diameter_min_mm diameter_max_mm depth_min_mm adhesive_gap_mm','固化后保持力、极性、循环；不拿磁吸钢标称力代替磁对磁表现'),
'C07':('M2-SCREW','分别量杆孔、圆柱头孔和沉孔深度；实际螺钉量杆径/头径/头高，不能混作同一种径向间隙。','shank_hole_min_mm head_hole_min_mm head_depth_min_mm head_proudness_mm','螺头落座、工具伸入、承压、拧紧停止条件'),
'C08':('C09','X/Y宽厚在口/中/近底分别量，槽深、角部圆角、直线度；宽与厚两方向分别选档。','width_min_mm width_max_mm thickness_min_mm thickness_max_mm depth_min_mm','插入力、摇摆、端面和底隙；不推广到整曲面盖翘曲'),
'C09':('C08','测舌X/Y最大/最小截面、自由长及弯曲。','width_min_mm width_max_mm thickness_min_mm thickness_max_mm length_max_mm','与C08同工艺和相同涂装状态试配'),
'C10':(None,'这是两面之间的总缝宽，用光学/适合量程的塞规沿缝三处记录涂装前后宽度；不除以2。','total_gap_min_mm total_gap_max_mm','闭缝、残漆、清洁和可见外观；不是运动配合或气流证明'),
'C11':(None,'三涂装区各自固定三测点，记录同一点前后厚度；背面和侧面遮蔽情况、仪器接触力与温度保持一致。','before_thickness_mm after_thickness_mm','只有单面涂装且背面不变时厚差才等于单面涂层；双面仅得总和'),
'C12':(None,'各薄壁/柱记录打印、清洗、拆支撑、后固化、涂装及轻触每阶段的裂/断/弯与照片，不做强度外推。','actual_thickness_or_diameter_mm bow_mm','阶段完整性；破坏试片不再用于尺寸确认，不能代表角色全部尖端'),
'C13':('C14','光学测双孔同一坐标系的中心与轴线，短孔4mm/长孔8mm深度；测两销同样信息，作允许的同一刚体对齐。','short_hole_min_mm short_hole_max_mm long_hole_min_mm long_hole_max_mm pitch_mm short_depth_min_mm long_depth_min_mm endface_gap_mm short_tip_gap_mm long_tip_gap_mm','5mm名义孔距、双销同时插入；实际量过的0.2mm塞片定位，不压到底'),
'C14':('C13','短4mm/长8mm销的根/中/端直径、中心和方向，整个键采用一个坐标系，不各自独立找最佳对齐。','short_pin_min_mm short_pin_max_mm long_pin_min_mm long_pin_max_mm pitch_mm short_length_max_mm long_length_max_mm','用同一刚体对齐后的残余中心/轴线偏差扣减每根销各深度间隙'),
'C15':('M2-SCREW','原Ø2.2通孔/Ø4.3头孔/2mm沉孔基线对照；记录实际螺头突出与接触状态。','shank_hole_min_mm head_hole_min_mm head_depth_min_mm head_proudness_mm','不代表原颈曲面整段工具通道；不据此放大正式孔'),
'C16':('M2P5-NUT','侧入口沿+X向−X装入；量三对AF、袋高、Ø2.8穿孔、顶盖及实际AF5/厚2螺母。','pocket_AF_min_mm pocket_AF_max_mm pocket_height_min_mm through_min_mm roof_min_mm','侧入、防转、顶盖承压与重复装拆；AF5.8作为空转风险挑战'),
'C17':('M2P5-CSK','实际90°锥形座，量Ø2.8通孔、口径、入口短圆柱和锥角/座深；用真实螺头测落座及突出。','shank_hole_min_mm mouth_min_mm mouth_max_mm mouth_cylinder_depth_mm cone_angle_deg seat_depth_mm head_proudness_mm','不能把口径差当锥面接触/承载通过；板厚仅2mm，禁止强拧纠偏'),
'C18':('M3-SCREW/WASHER/TOOL','三个孔分别代表钢根部通孔、工具/头垫片入口、垫片内孔；量实际工具外包络与真实金属尺寸。','diameter_min_mm diameter_max_mm actual_tool_max_mm','仅3mm厚非承载量规；不能替代12mm钢件、2mm盖、0.5mm垫片真实厚度通路'),
'C19':('M3-NUT','量AF5.8槽、3.4深和Ø3.4通孔，与真实AF5.5/厚2.4螺母试配。','pocket_AF_min_mm pocket_AF_max_mm pocket_depth_min_mm through_min_mm','钢件轮廓量规；树脂防转/承压结果不得当钢螺母槽资格'),
'C20':('M3-SPACER','量开口及实际钢隔套外径，检查装入与穿盖，保持钢套OD8/ID3.4/L3原传力关系。','diameter_min_mm diameter_max_mm spacer_OD_min_mm spacer_OD_max_mm','塑料盖不夹入螺钉—钢套—钢板压紧链；不得以加大开口批准载荷/稳定性'),
}
sources=['mechanical/H7-print-prep/coupon-manifest.json','mechanical/H7-print-prep/coupon-addendum-manifest.json','mechanical/H8-print-prep/coupon-manifest.json']
inventory=[]; bindings=[]
for rel in sources:
    p=R/rel; bindings.append({'path':rel,'sha256':sha(p)})
    for part in read(p)['parts']:
        cid=part['id']; mate,instruction,fields,function=methods[cid]
        files={}
        for fmt in ['step','stl']:
            fp=(p.parent/part[fmt]['path']).resolve()
            assert sha(fp)==part[fmt]['sha256']
            files[fmt]={'path':fp.relative_to(R).as_posix(),'sha256':sha(fp),'bytes':fp.stat().st_size}
        inventory.append({'coupon_id':cid,'name':part['name'],'source_manifest':rel,
          'files':files,'nominal_features':part['features'],'mate':mate,'measurement_method':instruction,
          'dimension_fields':fields.split(),'functional_review':function,
          'polymer_compensation_eligible':cid not in ['C18','C19'],
          'selection_rule':'No automatic largest-rung choice. All measured/functional constraints and same-process repeat checks required; final part assembly remains separate.'})
inventory.sort(key=lambda p:p['coupon_id'])
assert [p['coupon_id'] for p in inventory]==[f'C{i:02}' for i in range(1,21)]
assert sum(len(p['nominal_features']) for p in inventory)==88
stages=['post_cure_conditioned','post_cure_24h','post_cure_72h','post_cure_168h','immediately_before_coating','after_full_coating_cure']
plan={'revision':'H9-20-coupon-calibration-01','status':'WORKFLOW_READY_NO_MEASUREMENTS',
 'source_bindings':bindings,'coupon_count':20,'feature_groups':88,'coupons':inventory,
 'repeat_strategy':{'planned_copies_per_coupon':3,'specimen_count':60,
 'rule':'R1 screening, R2/R3 repeat checks under same recipe and recorded platform positions. Three observations are an engineering screen, not process capability/statistical certification. Destroyed/worn/glued specimens require newly identified replacements, not reuse as untouched repeats.',
 'orientation_rule':'Match critical feature direction to intended part relative to build axis. If one coupon stands for multiple orientations/materials, create separate recipe and specimens; compensation cannot cross those recipes.'},
 'stage_order':stages,'stage_rule':'Record actual cure-end and measurement times, temperature, humidity, coating state and conditioning. 24/72/168h are observation targets, not universal resin-cure instructions. Before/after-coating pairs may fall outside these times; do not relabel them as same age.',
 'limitations':['C18/C19 are gauges only, not metal load-path replacements.','No global scale or role exterior change from this workflow.','No numerical operating clearance/force/torque limits are approved by a CAD rung.','Final supports, material SKU and supplier process approval remain prerequisites.']}
put('calibration-plan.json',plan)
specimens=[]
for p in inventory:
 for repeat in range(1,4):
    specimens.append({'specimen_id':f"{p['coupon_id']}-R{repeat}",'coupon_id':p['coupon_id'],'state':'PLANNED_NOT_PRINTED',
       'recipe_id':None,'platform_position_mm':None,'orientation_matrix':None,'source_STL_sha256':p['files']['stl']['sha256'],
       'print_job_id':None,'cure_end_timestamp':None,'destructive_or_glued_history':[]})
templates=[]
for p in inventory:
 for feature in p['nominal_features']:
    templates.append({'coupon_id':p['coupon_id'],'feature_id':feature['id'],'specimen_id':None,'stage':None,'timestamp':None,
      'instrument_id':None,'calibration_record':None,'uncertainty_mm':None,'temperature_C':None,'humidity_percent':None,
      'measured_dimensions':{k:None for k in p['dimension_fields']},'depth_direction_samples':[],
      'functional_observations':[],'photo_paths':[],'operator':None,'source_kind':None,'disposition':None})
put('measurement-template.json',{'status':'EMPTY_PHYSICAL_RECORD_TEMPLATE','batch':{
 'recipe_id':None,'supplier':None,'machine':None,'resin_full_SKU':None,'resin_lot':None,'layer_mm':None,
 'slicer_version':None,'support_file_sha256':None,'wash_recipe':None,'dry_recipe':None,'cure_recipe':None,
 'paint_stack':None,'adhesive':None,'manufacturer_process_document':None},
 'specimens':specimens,'record_templates':templates,'actual_observations':[]})
put('metal-and-instrument-checklist.json',{
 'status':'PROCUREMENT_DRAWINGS_AND_ACTUAL_MEASUREMENTS_PENDING',
 'metal_items':[
  {'id':'M2-NUT','used_by':['C05'],'nominal_AF_mm':4,'nominal_thickness_mm':1.6},
  {'id':'M2-SCREW','used_by':['C07','C15'],'nominal_shank_mm':2,'nominal_head_OD_mm':3.8,'nominal_head_height_mm':2},
  {'id':'MAGNET-2','used_by':['C06'],'nominal_OD_mm':2,'nominal_thickness_mm':1,'reference_SKU':'S-02-01-N'},
  {'id':'MAGNET-3','used_by':['C06'],'nominal_OD_mm':3,'nominal_thickness_mm':1,'reference_SKU':'S-03-01-N'},
  {'id':'M2P5-NUT','used_by':['C16'],'nominal_AF_mm':5,'nominal_thickness_mm':2},
  {'id':'M2P5-CSK','used_by':['C17'],'nominal_shank_mm':2.5,'nominal_head_OD_mm':5,'nominal_cone_angle_deg':90},
  {'id':'M3-SCREW','used_by':['C18'],'nominal_shank_mm':3,'nominal_head_OD_mm':5.5},
  {'id':'M3-WASHER','used_by':['C18'],'nominal_ID_mm':3.2,'nominal_OD_mm':6,'nominal_thickness_mm':0.5},
  {'id':'M3-NUT','used_by':['C19'],'nominal_AF_mm':5.5,'nominal_thickness_mm':2.4},
  {'id':'M3-SPACER','used_by':['C20'],'nominal_OD_mm':8,'nominal_ID_mm':3.4,'nominal_length_mm':3}],
 'nominal_warning':'These are current CAD mate dimensions, not a claim that every ISO/commercial fastener has those dimensions. Record actual supplier drawings/lot/threads/head/drive and measure before use.',
 'metal_sampling':'Record at least three uniquely identified actual pieces per purchased variant as a screening set; use actual min/max plus measurement uncertainty, not nominal dimensions. Not statistical lot certification.',
 'instruments':['Calibrated pin gauges for small holes (record passing/failing brackets and depth reached).','Optical metrology for centres, axes, small slots and cones; no unvalidated phone-image scale.','Low-force outside measurement and depth instrument with recorded uncertainty.','Force/torque instrument and supporting fixture, only after allowable loading and stop criteria are approved.','Measured 0.2mm feeler/foil for C13/C14 shoulder spacing; flat datum stage and non-distorting supports.'],
 'fixture_boundary':'No new printed fixture is required for the initial workflow. Existing trial shoulders plus a measured independent shim define spacing. Arbitrary hand alignment cannot certify dual-pin residual errors; if metrology cannot observe them, hold selection pending a fixture design.'})
put('decision-input-template.json',{'source_kind':None,'coupon_id':'C13','feature_id':'C13-F01',
 'recipe_id':None,'specimen_ids':[],'condition_id':None,'measurement_evidence':[],
 'limits':{'approval_id':None,'condition_id':None,'required_min_gap_mm':None,'allowed_max_gap_mm':None},
 'dimensions_include_coating':None,'additional_coating_allowance_mm':None,
 'paired_pins':True,'common_rigid_alignment_record':None,'engagement_depth_mm':{'short':None,'long':None},
 'measurements':[{'pin_id':pin,'depth_id':depth,'depth_mm':None,'observed_specimen_ids':[],'female_min_mm':None,'female_max_mm':None,'male_min_mm':None,'male_max_mm':None,
   'residual_offset_mm':None,'unmodeled_allowance_mm':None,'combined_radial_uncertainty_mm':None} for pin in ['short','long'] for depth in ['mouth','engaged_end']],
 'functional_tests':[{'name':name,'required':True,'approved_criterion':None,'evidence':None,'passed':None} for name in ['simultaneous_insertion','endface_and_tip_gaps','assembly_force','adhesive_or_retention','no_cracks']],
 'proposed_CAD_variant_mm':None,'note':'CAD variant is traceability only, never reused as measured/operating minimum. Evaluator is a conservative radial-gap screen, not universal coupon release.'})
print(json.dumps({'coupons':20,'features':88,'planned_specimens':60,'physical_observations':0}))
