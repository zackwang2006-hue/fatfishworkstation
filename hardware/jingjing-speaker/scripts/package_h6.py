"""Prepare/verify an H6 + H1E review archive without touching frozen projects.

Default is a read-only plan. Root may run --execute --all-frozen only after the
model, mechanical interfaces, independent reports and README have frozen.
The script neither runs CAD/Blender nor starts any UI. Standard library only.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MECH = ROOT / 'mechanical/H6-body'
SKIN = MECH / 'skin'
H1E = ROOT / 'verification/h1e/H1E-delivery-manifest.json'
H1E_SHA = '47e3c5b94fc5ab0241b8da1d9430b497182110533e164a71676b595060b5ce01'
MFG = ROOT / 'verification/h6/manufacturing/final-review-manifest.json'
MFG_SHA = 'c8f2c370665e7685cc771240638898af6989e995454746fa1d0b4ce96dceedf3'
H5_MANIFEST_SHA = '708d99f85979ef52bf09dacfa8d8fa25efc4b1fcaa53c24510438af4240bd3ec'
H4_MANIFEST_SHA = '8cd0f945caa6aa4e9c9388357a17f6a514198121a2adfabf8b9b8c4cef6f1ff1'
OUT = ROOT / 'deliverables/Jingjing-H6-H1E-Integrated-Review-20261206.zip'
REPORT = ROOT / 'verification/H6-delivery.json'
CHUNK = 1024 * 1024
# This failed, non-current whole-arm sampled union is over 600 MB. Its original
# stays untouched in the workspace; the archive records its exact hash/size and
# retains the associated scripts, local intersection meshes and failure reports.
HISTORY_HASH_ONLY = {
    'mechanical/H6-body/joints/construction/H6_Left_arm_exit_sampled_cutter.stl'
}

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(CHUNK), b''):
            h.update(chunk)
    return h.hexdigest()

def safe_path(base: Path, relative: str) -> Path:
    """Manifest paths must be relative and stay in both their base and workspace."""
    raw = Path(relative)
    if raw.is_absolute() or raw.drive or '..' in raw.parts:
        raise ValueError(f'Unsafe manifest path: {relative}')
    path = (base / raw).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_relative_to(ROOT.resolve()):
        raise ValueError(f'Manifest path escapes allowed root: {relative}')
    return path

def rel(path: Path) -> str:
    path = path.resolve()
    if not path.is_relative_to(ROOT.resolve()):
        raise ValueError(f'File outside workspace package root: {path}')
    return path.relative_to(ROOT.resolve()).as_posix()

def read_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f'Required frozen input is missing: {rel(path)}')
    return json.loads(path.read_text(encoding='utf-8-sig'))

def verify_rows(base: Path, rows: list[dict], label: str) -> set[Path]:
    if not rows:
        raise ValueError(f'{label}: empty file list is not a freeze')
    paths = set()
    for row in rows:
        p = safe_path(base, row['path'])
        expected = row.get('sha256', '')
        if len(expected) != 64 or not p.is_file() or digest(p) != expected:
            raise ValueError(f'{label} freeze mismatch: {row["path"]}')
        if p in paths:
            raise ValueError(f'{label} duplicate member: {row["path"]}')
        paths.add(p)
    return paths

def excluded(p: Path) -> bool:
    parts = {v.lower() for v in p.parts}
    if '__pycache__' in parts or p.suffix.lower() in {'.pyc', '.pyo', '.blend1', '.blend2', '.tmp', '.lock'}:
        return True
    cache = ROOT / 'verification/h6/manufacturing/cache'
    if p.resolve().is_relative_to(cache.resolve()) and p.suffix.lower() in {'.pickle', '.pkl'}:
        return True
    return False

def collect():
    # These two hardware-side freezes have already been handed to root.
    if digest(H1E) != H1E_SHA:
        raise ValueError('Frozen H1E manifest changed; do not silently package a different revision')
    native = read_json(H1E)
    if len(native['files']) != 290 or native['native_files'] != 40:
        raise ValueError('Unexpected H1E inventory; expected the handed-off 290-file / 40-native freeze')
    required = verify_rows(ROOT, native['files'], 'H1E') | {H1E.resolve()}
    if digest(MFG) != MFG_SHA:
        raise ValueError('Frozen independent manufacturing manifest changed')
    manufacturing = read_json(MFG)
    required |= verify_rows(ROOT, manufacturing['sources'], 'Independent manufacturing') | {MFG.resolve()}

    skin_path = SKIN / 'delivery-manifest.json'
    skin_manifest = read_json(skin_path)
    current_skin = verify_rows(SKIN, skin_manifest['current_files'], 'H6 skin')
    # Current editable/display assemblies come from the manifest, not a glob of trials.
    for extension in ['.blend', '.glb']:
        current = [p for p in current_skin if p.suffix.lower() == extension]
        if len(current) != 1:
            raise ValueError(f'H6 skin must identify exactly one current {extension}: {current}')
    required |= current_skin | {skin_path.resolve()}

    # Exact readonly geometry/art inputs used by the H6 generation scripts.
    old = ROOT / 'mechanical/H5-body'
    readonly = [old/'support/cad-report.json', old/'artifact-manifest.json',
        old/'internals-report.json',
        old/'harness-report.json', old/'wire_geometry.py',
        ROOT/'requirements/h1d-mechanical-interface.json',
        ROOT/'requirements/h5-wire-mechanical-spec.json',
        ROOT/'requirements/acceptance-matrix.json',
        ROOT/'requirements/h5-acceptance-matrix.json',
        old/'internals/H4_01_fixed_inner_carrier_cup.step',
        old/'internals/H4_01_fixed_inner_carrier_cup.stl',
        old/'skin/delivery-manifest.json',
        old/'skin/evidence/final_H5_source_meshes_mm.npz',
        old/'skin/evidence/final-H5-readback.json',
        old/'skin/evidence/grille-layout-proposal.json',
        old/'skin/evidence/finished-cover-parts-report.json',
        old/'skin/evidence/H5-microphone-interface-tight.json',
        ROOT/'mechanical/H4-slim/skin/evidence/curved-cover-closed-blank.npz',
        ROOT/'verification/h5/h5-current-stability-independent.json',
        old/'skin/output/Jingjing_H5_closed_body_review_candidate.blend']
    readonly += sorted((old/'support/output').glob('*.step'))
    readonly += [old/'skin/output'/(name+'.stl') for name in [
        'H5_torso_front_integrated_clearance', 'H5_torso_rear_clearance',
        'H5_skirt_shell_clearance', 'H5_curved_perforated_cover_with_duct',
        'H5_removable_curved_bezel', 'H5_torso_outer_solid_construction',
        'H5_skirt_outer_solid_construction']]
    # Anchor the immutable H5 manifest itself, not only the data it describes.
    # Expected SHA comes from the H6 input-baseline frozen_files snapshot.
    if digest(old/'artifact-manifest.json') != H5_MANIFEST_SHA:
        raise ValueError('Frozen H5 artifact manifest changed')
    h5 = read_json(old/'artifact-manifest.json')
    h5_index = {r['path']:r['sha256'] for r in h5['files']}
    h5_verified = []
    for p in readonly:
        if not p.is_file():
            raise FileNotFoundError(f'Missing H5 reproduction input: {rel(p)}')
        key = rel(p)
        # The old artifact manifest cannot hash itself; all other selected old
        # inputs must match the previously frozen package snapshot.
        if p != old/'artifact-manifest.json':
            if key not in h5_index or digest(p) != h5_index[key]:
                raise ValueError(f'Frozen readonly H5 input changed: {key}')
        h5_verified.append({'path':key,'sha256':digest(p),'bytes':p.stat().st_size})
    required |= {p.resolve() for p in readonly}
    h4_manifest = ROOT/'mechanical/H4-slim/artifact-manifest.json'
    if digest(h4_manifest) != H4_MANIFEST_SHA:
        raise ValueError('Frozen H4 artifact manifest changed')
    h4_index = {r['path']:r['sha256'] for r in read_json(h4_manifest)['files']}
    h4_blank = ROOT/'mechanical/H4-slim/skin/output/SKIN_H4_curved_cover_closed_blank.stl'
    if digest(h4_blank) != h4_index[rel(h4_blank)]:
        raise ValueError('Frozen curved-cover blank changed')
    required |= {h4_manifest.resolve(), h4_blank.resolve()}

    for name in ['PROVENANCE.md','tegnike-LICENSE-CC-BY-NC-SA-4.0.txt',
                 'tegnike-README.zh-CN.md','download-manifest.json']:
        required.add((ROOT/'mechanical/source'/name).resolve())
    required |= {Path(__file__).resolve(), (ROOT/'README.md').resolve(),
                 (MECH/'README.md').resolve(), (ROOT/'verification/h6/README.md').resolve(),
                 (ROOT/'requirements/h6-acceptance-matrix.json').resolve()}

    candidates = set(required)
    for folder in [MECH,ROOT/'ecad/Jingjing-Speaker-H1E',ROOT/'verification/h1e',
                   ROOT/'verification/h6',ROOT/'sources']:
        if not folder.is_dir():
            raise FileNotFoundError(f'Required scope folder missing: {rel(folder)}')
        candidates.update(p.resolve() for p in folder.rglob('*') if p.is_file())
    for pattern in ['h1e-*','h6-*']:
        candidates.update(p.resolve() for p in (ROOT/'requirements').glob(pattern) if p.is_file())

    files=[];history=[]
    for p in sorted(candidates):
        rel(p) # Reject symlink/junction escapes before reading any bytes.
        if not p.is_file():
            raise FileNotFoundError(f'Required package input missing: {rel(p)}')
        if p == MECH/'artifact-manifest.json':
            # Package metadata is generated inside the ZIP, never into the live CAD tree.
            continue
        if excluded(p):
            if p in required:
                raise ValueError(f'Frozen manifest unexpectedly requires an excluded cache/temp: {rel(p)}')
            continue
        if rel(p) in HISTORY_HASH_ONLY:
            if p in required:
                raise ValueError(f'Cannot omit a current/frozen required input: {rel(p)}')
            history.append({'path':rel(p),'bytes':p.stat().st_size,'sha256':digest(p),
                'status':'Failed non-current whole-arm sampled cutter retained unchanged in workspace; hash, scripts, local failure intersections and reports retained in archive.'})
            continue
        if p.suffix.lower() in {'.blend','.glb'} and p not in required:
            history.append({'path':rel(p),'bytes':p.stat().st_size,'sha256':digest(p),
                'status':'Non-current heavy model retained in workspace; compact reports/source/construction included, binary not duplicated.'})
            continue
        files.append(p)
    return files, history, current_skin, {
        'H1E':{'path':rel(H1E),'sha256':H1E_SHA,'verified_files':290},
        'manufacturing':{'path':rel(MFG),'sha256':MFG_SHA},
        'skin':{'path':rel(skin_path),'sha256':digest(skin_path),'verified_current_files':len(current_skin)},
        'H5_artifact_manifest':{'path':rel(old/'artifact-manifest.json'),'sha256':H5_MANIFEST_SHA},
        'readonly_H5_inputs':h5_verified,
        'readonly_H4_airpath_inputs':[
            {'path':rel(p),'sha256':digest(p),'bytes':p.stat().st_size}
            for p in [h4_manifest,h4_blank]],
        'physical_print_parts_as_declared_by_models':skin_manifest.get('physical_print_parts'),
        'skin_scope_limits':skin_manifest.get('limits'),
    }

START = '''鲸鲸 H6 + H1E 整合审阅候选 2026-12-06

先读 README.md、mechanical/H6-body/README.md、verification/h6/README.md、requirements/h6-acceptance-matrix.json。
PCB 当前入口为 requirements/h1e-current-review.md 和 verification/h1e/H1E-delivery-manifest.json。

ecad/Jingjing-Speaker-H1E 是可编辑原生四板。CAM 的 native-final-v4 是原始导出；normalized-final-v4 是有逐行白名单证据的规范化候选，两者不能混称。
工艺叠层、阻抗测试券、填盖孔、钢网厚度、双面贴装角度、拼板及实物验收仍按当前制造审核中的待验清单执行。

机械当前打印件只以 mechanical/H6-body/skin/delivery-manifest.json 的 physical_print_parts 和当前覆盖/接口清单为准。
不要把 construction、history、trial、CHECK、ENV 或未列为当前的 output 文件当作可直接打印/采购的零件。
current_files 确认的一份当前 blend/glb 和实际 STL、机构 STEP、源脚本都保留。构造参考/器件包络不能重复计重量。
完整连通体、壁厚、安装路径、承载和稳定性的实际检查范围及未通过项以本版报告为准；没有实物测试就不标实物通过。

少量 H5 文件按原路径保留为只读复现输入，含源角色约66MB blend、源网格、旧壳和原声腔/支架。当前设计目录为 H6 和 H1E。
非当前重型 blend/glb，以及明确失败的约625MB全臂采样并集负模，在 MANIFEST.sha256.json 中保留路径/大小/哈希，原文件仍在工作区，不重复塞入本包；失败报告、脚本和局部干涉构造证据保留。
角色来源、署名和 CC BY-NC-SA4.0 见 mechanical/source；本包不授予额外商业许可。
生成源仍需相应 CAD/Blender/Python 环境，包内不附安装程序，也不会自动启动任何应用。
'''

def write_archive(files, history, current_skin, freezes):
    partial = OUT.with_suffix('.partial.zip')
    report_partial = REPORT.with_suffix('.partial.json')
    for p in [OUT,partial,REPORT,report_partial]:
        if p.exists():
            raise FileExistsError(f'Refuse to overwrite existing release or preserved partial: {rel(p)}')
    OUT.parent.mkdir(exist_ok=True)
    rows=[]
    for p in files:
        rows.append({'path':rel(p),'bytes':p.stat().st_size,'sha256':digest(p),
            'role':'models_manifest_current' if p in current_skin else 'engineering_source_or_retained_evidence'})
    start=START.encode('utf-8')
    package_manifest={'status':'REVIEW_CANDIDATE_NOT_FACTORY_OR_PHYSICAL_RELEASE',
        'scope':'H6 actual current mechanical/print parts plus H1E native/CAM, independent checks and retained failure evidence.',
        'freeze_sources':freezes,'files':rows,'file_count':len(rows),'total_source_bytes':sum(r['bytes'] for r in rows),
        'generated_payloads':[{'path':'START_HERE.txt','bytes':len(start),'sha256':hashlib.sha256(start).hexdigest()}],
        'historical_binaries_preserved_in_workspace':history,
        'self_hash_note':'This manifest cannot contain its own hash. External verification/H6-delivery.json verifies every ZIP member including this manifest.',
        'do_not_print_globbed_output':True}
    manifest_bytes=(json.dumps(package_manifest,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    expected={r['path']:(r['bytes'],r['sha256']) for r in rows}
    expected['START_HERE.txt']=(len(start),hashlib.sha256(start).hexdigest())
    expected['MANIFEST.sha256.json']=(len(manifest_bytes),hashlib.sha256(manifest_bytes).hexdigest())
    with zipfile.ZipFile(partial,'x',zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        z.writestr('START_HERE.txt',start)
        z.writestr('MANIFEST.sha256.json',manifest_bytes)
        for p,row in zip(files,rows):
            h=hashlib.sha256();n=0
            with p.open('rb') as src,z.open(row['path'],'w',force_zip64=True) as dst:
                for block in iter(lambda:src.read(CHUNK),b''):
                    dst.write(block);h.update(block);n+=len(block)
            if n!=row['bytes'] or h.hexdigest()!=row['sha256']:
                raise ValueError(f'Source changed during ZIP write: {row["path"]}')
    member_checks=[]
    with zipfile.ZipFile(partial) as z:
        if len(z.namelist())!=len(set(z.namelist())) or set(z.namelist())!=set(expected):
            raise ValueError('Unexpected/missing/duplicate ZIP member')
        bad=z.testzip()
        if bad is not None:
            raise ValueError(f'ZIP CRC failure: {bad}')
        for name,(size,expected_sha) in expected.items():
            h=hashlib.sha256();n=0
            with z.open(name) as src:
                for block in iter(lambda:src.read(CHUNK),b''):
                    h.update(block);n+=len(block)
            if n!=size or h.hexdigest()!=expected_sha:
                raise ValueError(f'ZIP member SHA mismatch: {name}')
            member_checks.append({'path':name,'bytes':n,'sha256':h.hexdigest()})
    # Detect both content edits and newly appearing current/evidence files while packing.
    files2,history2,_,freezes2=collect()
    if files2!=files or history2!=history or freezes2!=freezes:
        raise ValueError('Input inventory/freeze changed during packaging; keep partial for review')
    for p,row in zip(files,rows):
        if digest(p)!=row['sha256']:
            raise ValueError(f'Input changed after ZIP write: {row["path"]}')
    result={'status':'ZIP_CRC_AND_EVERY_MEMBER_SHA_VERIFIED','archive':rel(OUT),
        'bytes':partial.stat().st_size,'sha256':digest(partial),'verified_source_files':len(rows),
        'verified_archive_members':len(member_checks),'source_hash_snapshot':rows,'member_hash_verification':member_checks,
        'freeze_sources':freezes,'manufacturing_release':False,'physical_prototype_tested':False,
        'created_utc':dt.datetime.now(dt.timezone.utc).isoformat()}
    with report_partial.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    if OUT.exists() or REPORT.exists():
        raise FileExistsError('A release appeared during packaging; preserve validated partials')
    # Windows rename refuses an existing destination; no overwrite mode is used.
    if os.name=='nt':
        partial.rename(OUT);report_partial.rename(REPORT)
    else:
        os.link(partial,OUT);partial.unlink()
        os.link(report_partial,REPORT);report_partial.unlink()
    return {k:v for k,v in result.items() if k not in ['source_hash_snapshot','member_hash_verification']}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true',help='Create the archive after all owners freeze')
    parser.add_argument('--all-frozen',action='store_true',help='Root confirms mechanical/skin/reviews/README are final for this batch')
    args=parser.parse_args()
    if args.execute and not args.all_frozen:
        parser.error('--execute requires --all-frozen; a rolling model/README is insufficient')
    files,history,current,freezes=collect()
    if not args.execute:
        print(json.dumps({'status':'PLAN_ONLY_NO_FILES_WRITTEN','source_files':len(files),
            'historical_heavy_binaries_hash_only':len(history),'freeze_sources':freezes,
            'next':'After all owners freeze: python scripts/package_h6.py --execute --all-frozen'},ensure_ascii=False))
        return
    try:
        print(json.dumps(write_archive(files,history,current,freezes),ensure_ascii=False))
    except Exception as exc:
        # Preserve incomplete archive and an append-only failure record. Never
        # erase a historical successful archive/report to make a retry pass.
        stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        fail=ROOT/'verification'/f'H6-delivery-failed-{stamp}.json'
        with fail.open('x',encoding='utf-8') as f:
            json.dump({'status':'PACKAGE_NOT_COMMITTED_OR_REPORT_COMMIT_FAILED','error':repr(exc),
                'partial_archive':rel(OUT.with_suffix('.partial.zip')),'preserved_for_review':True},f,ensure_ascii=False,indent=2)
        raise

if __name__=='__main__':
    main()
