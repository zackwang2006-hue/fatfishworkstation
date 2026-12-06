"""Package the frozen H2A structure; no geometry regeneration or GUI execution."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent.parent;DELIVERY=PROJECT/'deliverables'
BASE='Jingjing-Structure-H2A-20261205';ZIP=DELIVERY/(BASE+'.zip');VERIFY=DELIVERY/(BASE+'.package-verification.json')
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def frozen_geometry():
    snapshot=json.loads((ROOT/'evidence/packaging-input-geometry-snapshot.json').read_text(encoding='utf-8'))
    for row in snapshot['files']:
        p=ROOT/row['path'];assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],f'Frozen geometry or preview changed: {p}'
    return len(snapshot['files'])
def main():
    if ZIP.exists() or VERIFY.exists():raise FileExistsError('Refusing to overwrite an existing delivery')
    count_frozen=frozen_geometry();DELIVERY.mkdir(exist_ok=True)
    manifest=json.loads((ROOT/'artifact-manifest.json').read_text(encoding='utf-8'))
    for row in manifest['files']:
        p=ROOT/row['path'];assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
    chosen=[]
    chosen.extend(p for p in ROOT.iterdir() if p.is_file())
    for sub in ['output','preview','input']:
        chosen.extend(p for p in (ROOT/sub).rglob('*') if p.is_file() and p.suffix!='.blend1')
    chosen.extend(p for p in (ROOT/'evidence').iterdir() if p.is_file())
    companions=[
        'mechanical/H1/TOOLING.md',
        'mechanical/source/tegnike-LICENSE-CC-BY-NC-SA-4.0.txt',
        'mechanical/source/tegnike-README.zh-CN.md',
        'mechanical/source/PROVENANCE.md',
        'mechanical/source/download-manifest.json',
        'verification/h1/microphone-native-footprint-review.json',
        'verification/h1/j1-manufacturing-audit/j1-native-geometry.json',
        'verification/h1/j1-manufacturing-audit/j1-copper-locator-conflict.png',
        'verification/h1/j1-manufacturing-audit/manufacturer-pcb-layout.png',
        'requirements/h2a-idc-harness-proposal.json',
        'sources/pdf/speaker-40mm-c50387224.pdf',
        'sources/pdf/usb-vertical-c49261571.pdf',
        'sources/pdf/idc-c9144.pdf',
        'sources/pdf/zts6216-datasheet.pdf',
        'sources/h1-idc-mate/C2803444.pdf',
        'sources/source-manifest.json',
        'sources/h1-source-manifest.json',
    ]
    for name in companions:
        p=PROJECT/name
        if not p.is_file():raise FileNotFoundError(p)
        chosen.append(p)
    selected={p.relative_to(PROJECT).as_posix():p for p in sorted(set(chosen))}
    assert all('/tools/' not in name and '__pycache__' not in name and not name.endswith('.glb') and 'before_clearance' not in name for name in selected)
    rows=[{'path':name,'bytes':p.stat().st_size,'sha256':sha(p)} for name,p in selected.items()]
    readme='''# 鲸鲸音箱 H2A 内部结构交付包

这是内部工程样版，非可打印角色整机，也不是生产放行包。本批模型/预览保持原样，仅更新验证状态和交付说明。

先看 mechanical/H2A/preview/H2A_engineering_review.png，再看 mechanical/H2A/README.md。STEP、STL、可编辑 Blender 在 mechanical/H2A/output；参数/生成/复核脚本及最终证据随包提供。STEP/STL 单位 mm；Blender 以 m 存储、显示 mm。包内 Blender 已含贴图，可直接检查现有装配。

已核范围：保存后的真实原生 PCB 中，MIC101/MIC102 均在 A 面旋转180°，名义声孔位置与当前内衬一致，未镜像或重编号；证据随包位于 verification/h1/microphone-native-footprint-review.json。麦克风焊盘趾部/钢网/装配及声学 DFM 仍未放行。

新增制造阻断：J1 C49261571 原生定位孔到壳脚铜间距约0.035–0.036mm，不可将真实定位孔删去或豁免处理。本批保留该 USB 及承托几何为候选，下一 H2B 可能替换连接器并改承托/后口。证据和图在 verification/h1/j1-manufacturing-audit/。

下一批门槛保持：内框到鞋底的连续承力、重心/倾倒，以及真实27×1.2mm扁平排线路径尚未完成；不新增独立音箱底座，不改已认可角色外形。本包不扩展机械实现。H2B负载路径图是明确标注的未建方案。

复现输入：提取现有 Jingjing-Character-H1R1-20261205.zip 到同一项目根目录，即可取得 mechanical/H1/output/Jingjing_H1_source_derived_Q.blend、H1 manifest 和相关输入。认可 H1 .blend SHA256：db5d6d8a8aab07e0cf27c5662f43fef9441f88d4ac0ac1276d21c29c2b25bf7b。H1R1角色包 SHA256：4a98ba289fabadcf122e79743698934c97d93f30ef671773b6acc7e34860978d。本包不重复携带92MB的H1 GLB或原角色大文件；H2A/input内保留只读网格截面数据，供已有截面检查复现。

复现工具：按 mechanical/H1/TOOLING.md 自行准备官方 Blender 和 Python/CadQuery/trimesh/numpy/Shapely/Pillow 等环境。使用 --background --factory-startup --disable-autoexec，不启动界面或执行来源文件嵌入脚本。工具程序、虚拟环境、缓存、H0、大体积中间失败模型/旧渲染不在此 ZIP；原始失败继续保留于工作区，README的历史记录引用不代表最终文件缺失。

署名：原角色上善无形；女仆服设计ZipZipPipe；3Dニケ/tegnike；角色比例/姿态派生及本批工程整合：鲸鲸工作台。角色派生资产遵循CC BY-NC-SA4.0：署名、非商业、相同方式共享，完整许可随包。厂商器件图仅作为技术核查证据，其原版权不被该角色许可替代。

ZIP根目录package-manifest.json记录载荷逐文件SHA256。外部同名.package-verification.json记录最终ZIP SHA256、CRC和每成员SHA校验，避免ZIP自引用。历史证据仍保留在工作区。
'''.encode('utf-8')
    rows.append({'path':'README-PACKAGE.md','bytes':len(readme),'sha256':hashlib.sha256(readme).hexdigest()})
    created=datetime.now(timezone.utc).isoformat()
    payload={'status':'H2A_INTERNAL_STRUCTURE_PROTOTYPE_NOT_FOR_MANUFACTURE','created_utc':created,'frozen_model_preview_files_unchanged':count_frozen,'mic_orientation_readback':'A_SIDE_180_VERIFIED_DFM_NOT_RELEASED','usb':'C49261571_MANUFACTURING_BLOCKED_GEOMETRY_CANDIDATE_ONLY','files':rows}
    package_manifest=(json.dumps(payload,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    expected={r['path']:r for r in rows};expected['package-manifest.json']={'path':'package-manifest.json','bytes':len(package_manifest),'sha256':hashlib.sha256(package_manifest).hexdigest()}
    with zipfile.ZipFile(ZIP,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
        for name,p in selected.items():archive.write(p,name)
        archive.writestr('README-PACKAGE.md',readme);archive.writestr('package-manifest.json',package_manifest)
    checked=[]
    with zipfile.ZipFile(ZIP,'r') as archive:
        assert archive.testzip() is None,'CRC failure'
        assert len(archive.infolist())==len(set(archive.namelist()))==len(expected)
        for info in archive.infolist():
            assert not info.filename.startswith('/') and '..' not in Path(info.filename).parts
            h=hashlib.sha256()
            with archive.open(info) as f:
                for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
            row=expected[info.filename];assert h.hexdigest()==row['sha256'] and info.file_size==row['bytes'],info.filename
            checked.append({**row,'crc32':f'{info.CRC:08x}','sha256_match':True})
    frozen_geometry()
    for name,p in selected.items():assert sha(p)==expected[name]['sha256'],'Source changed during packing: '+name
    result={'status':'PASS_ZIP_CRC_AND_EVERY_FILE_SHA256','created_utc':created,'archive':{'path':str(ZIP),'bytes':ZIP.stat().st_size,'sha256':sha(ZIP)},'file_count':len(checked),'zip_crc':'PASS','all_file_sha256_match':True,'frozen_model_preview_files_unchanged':count_frozen,'manufacturing_release':False,'next_batch_gates':['ground-load-path-and-stability','actual-ribbon-route','USB-connector-manufacturing-resolution'],'files':checked}
    with VERIFY.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:result[k] for k in ['status','archive','file_count','zip_crc','all_file_sha256_match','frozen_model_preview_files_unchanged']},ensure_ascii=False));print('VERIFICATION_REPORT '+str(VERIFY))
if __name__=='__main__':main()
