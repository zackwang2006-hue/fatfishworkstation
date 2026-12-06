"""Create the immutable H1 character-only delivery, verify CRC and every SHA256."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, zipfile

HERE=Path(__file__).resolve().parent
MECHANICAL=HERE.parent
PROJECT=MECHANICAL.parent
DELIVERY=PROJECT/'deliverables'
BASENAME='Jingjing-Character-H1R1-20261205'
ARCHIVE=DELIVERY/(BASENAME+'.zip')
REPORT=DELIVERY/(BASENAME+'.package-verification.json')

def sha_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''): digest.update(chunk)
    return digest.hexdigest()

def check_frozen_assets():
    manifest=json.loads((HERE/'artifact-manifest.json').read_text(encoding='utf-8-sig'))
    for entry in manifest['files']:
        path=HERE/entry['path']
        assert path.stat().st_size==entry['bytes'],f'Frozen asset size changed: {path}'
        assert sha_file(path)==entry['sha256'],f'Frozen asset SHA changed: {path}'
    return manifest

def main():
    if ARCHIVE.exists() or REPORT.exists():
        raise FileExistsError('Delivery exists; refusal to overwrite: '+str(ARCHIVE))
    DELIVERY.mkdir(exist_ok=True)
    frozen=check_frozen_assets()
    relative_files=[
        'H1/output/Jingjing_H1_source_derived_Q.blend',
        'H1/output/Jingjing_H1_source_derived_Q.glb',
        'H1/artifact-manifest.json','H1/README.md','H1/TOOLING.md',
        'H1/derive_character.py','H1/audit_derived.py','H1/inspect_source.py',
        'H1/compose_review.py','H1/package_character.py',
        'H1/evidence/audit-derived.json','H1/evidence/audit-derived.log',
        'H1/evidence/derivation-report.json','H1/evidence/derive-character-H1R1.log',
        'H1/evidence/source-inventory.json','H1/evidence/inspect-source.log',
        'source/tegnike-DeepSeek-chan.blend',
        'source/tegnike-LICENSE-CC-BY-NC-SA-4.0.txt',
        'source/tegnike-README.zh-CN.md','source/PROVENANCE.md','source/download-manifest.json',
    ]
    relative_files.extend('H1/preview/'+p.name for p in sorted((HERE/'preview').glob('*.png')))
    selected={('mechanical/'+name):(MECHANICAL/name) for name in relative_files}
    assert all(path.is_file() for path in selected.values())
    assert all('/tools/' not in name and '/first-pass/' not in name and '/depth-overrun-pass/' not in name for name in selected)
    rows=[{'path':name,'bytes':path.stat().st_size,'sha256':sha_file(path)} for name,path in selected.items()]
    package_readme='''# H1R1 角色外观候选独立交付包

本包是基于作者真实角色网格的 Q 版外观候选，外观验收 pending；不是可打印壳体，不含已完成的音箱结构设计、生产 STL/STEP 或 PCB 工程。

先看 mechanical/H1/preview/H1_review_three_views.png 和 H1_source_comparison.png。可编辑模型在 mechanical/H1/output/：Blender 文件已打包原贴图，GLB 也内嵌贴图；打开模型不需要联网找贴图。整体尺寸约 142.223×149.193×219.952 mm。旧主板、音频板和声腔叠放仅为工程约束参考，不代表已经挖壳或无干涉。

本包保留相对目录 mechanical/H1/ 与 mechanical/source/。含最终模型、全部最终渲染及标注图、源模型对照、生成/复核/拼图/打包脚本、最终日志与审计记录。原始作者 .blend、授权全文、中文 README、来源 PROVENANCE 和下载 manifest 随包提供。详细说明见 mechanical/H1/README.md。

原角色：上善无形；女仆服设计：ZipZipPipe；3D 模型：ニケ（tegnike）；Q 版比例和姿态派生：鲸鲸工作台。角色资产遵循 CC BY-NC-SA 4.0：署名、非商业、相同方式共享。本包不授权商业销售。

排除便携 Blender 二进制/压缩包、H0、虚拟环境、缓存、大体积中间失败副本；这些仍保留在原工作区。README 中提到的中间失败记录属于工作区历史，不是本包缺失的最终成果。下载 manifest 记录过的作者原始预览图未收入本包，源模型实际 SHA 校验见最终审计。

复核既有模型：安装 TOOLING.md 指定的官方 Blender，使用 --background --factory-startup --disable-autoexec 运行 audit_derived.py。重建时从 mechanical/ 执行 derive_character.py；生成脚本已去掉未使用的 H0 参数文件读取，因此不依赖 H0。该移除不改模型几何或渲染，冻结模型与预览 SHA 保持不变。compose_review.py 需要 Python/Pillow；工具二进制和 Python 环境需自行准备，不会随包自动运行。

根目录 package-manifest.json 记录载荷逐文件 SHA256。ZIP 完成后另行执行 ZIP CRC 检查，并对所有 ZIP 成员逐文件 SHA256 与来源比对；对应外部报告为 Jingjing-Character-H1R1-20261205.package-verification.json，含最终 ZIP 的 SHA256。报告不放入 ZIP，避免对 ZIP 本身形成自引用校验。
'''.encode('utf-8')
    rows.append({'path':'README-PACKAGE.md','bytes':len(package_readme),'sha256':hashlib.sha256(package_readme).hexdigest()})
    created=datetime.now(timezone.utc).isoformat()
    manifest={'status':'H1R1_visual_candidate_pending_NOT_PRINTABLE_ENCLOSURE','created_utc':created,'files':rows,'exclusions':['mechanical/tools','H0','virtual environment','cache','intermediate failure copies'],'frozen_artifact_manifest_verified':True}
    manifest_bytes=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    expected={row['path']:row for row in rows}
    expected['package-manifest.json']={'path':'package-manifest.json','bytes':len(manifest_bytes),'sha256':hashlib.sha256(manifest_bytes).hexdigest()}
    with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
        for name,path in selected.items(): archive.write(path,name)
        archive.writestr('README-PACKAGE.md',package_readme)
        archive.writestr('package-manifest.json',manifest_bytes)
    verified=[]
    with zipfile.ZipFile(ARCHIVE,'r') as archive:
        bad=archive.testzip()
        assert bad is None,f'ZIP CRC failure: {bad}'
        assert len(archive.namelist())==len(set(archive.namelist()))==len(expected)
        for info in archive.infolist():
            assert info.filename in expected
            assert not info.filename.startswith('/') and '..' not in Path(info.filename).parts
            digest=hashlib.sha256()
            with archive.open(info) as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''): digest.update(chunk)
            actual=digest.hexdigest(); entry=expected[info.filename]
            assert actual==entry['sha256'] and info.file_size==entry['bytes'],f'ZIP SHA mismatch: {info.filename}'
            verified.append({**entry,'archive_crc32':f'{info.CRC:08x}','sha256_match':True})
    check_frozen_assets()
    for name,path in selected.items():
        assert sha_file(path)==expected[name]['sha256'],f'Source changed while packaging: {path}'
    verification={'status':'PASS_ZIP_CRC_AND_ALL_FILE_SHA256','visual_acceptance':'pending','manufacturability':'NOT_PRINTABLE_ENCLOSURE_NOT_VERIFIED','created_utc':created,'archive':{'path':str(ARCHIVE),'bytes':ARCHIVE.stat().st_size,'sha256':sha_file(ARCHIVE)},'zip_crc':'PASS','file_count':len(verified),'all_file_sha256_match':True,'frozen_models_previews_and_audits_unchanged':True,'files':verified,'excluded_history_retained_in_workspace':True}
    with REPORT.open('x',encoding='utf-8') as stream: json.dump(verification,stream,ensure_ascii=False,indent=2)
    print(json.dumps({k:verification[k] for k in ['status','archive','file_count','zip_crc','all_file_sha256_match','frozen_models_previews_and_audits_unchanged']},ensure_ascii=False))
    print('VERIFICATION_REPORT '+str(REPORT))

if __name__=='__main__': main()
