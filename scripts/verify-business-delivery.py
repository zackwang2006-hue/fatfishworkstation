from pathlib import Path
import hashlib,json,re,zipfile,datetime
root=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
win=root/'apps/windows';android=root/'apps/android';we=win/'evidence/0.8B3';ae=android/'evidence/0.8B3'
build=json.loads((ae/'build.json').read_text(encoding='utf-8-sig'))
for group in ['source_sha256','test_source_sha256','build_input_sha256']:
    for name,sha in build[group].items():assert digest(android/name)==sha,('Android build input changed',name)
for path in [android/'dist/jingjing-0.8.0-alpha.3.apk',ae/'installed-main.apk']:assert digest(path)==build['sha256']
suites=[]
for name in ['business','life_contract','life_ui','life_reopen','billing_contract','billing_ui','billing_reopen']:
    text=(ae/(name+'.log')).read_text(encoding='utf-8-sig');assert 'INSTRUMENTATION_CODE: -1' in text and 'FAIL' not in text
    suites.append({'suite':name,'checks':int(re.search(r'INSTRUMENTATION_RESULT: stream=PASS (\d+)',text)[1]),'passed':True})
android_count=sum(s['checks'] for s in suites)
(ae/'verification.json').write_text(json.dumps({'passed':True,'checks':android_count,'all_attempts_passed':False,'observed_slow_save_ms':1167,'suites':suites,'installed_apk_sha256':build['sha256'],'physical_s23_tested':False},indent=2),encoding='utf-8')
freeze=json.loads((win/'evidence/0.8.0-alpha.3/source-freeze.json').read_text(encoding='utf-8'))
stage=win/'dist/WhaleWorkbench-win32-x64/resources/app'
with zipfile.ZipFile(win/'dist/WhaleWorkbench-0.8.0-alpha.3-win-x64-portable.zip') as archive:
    for entry in freeze['files']:
        assert digest(stage/entry['path'])==entry['sha256'],entry['path']
        source=(root/entry['path'].removeprefix('vendor/')) if entry['path'].startswith('vendor/foundation/') else win/entry['path']
        if source.exists():assert digest(source)==entry['sha256'],('Source/stage mismatch',entry['path'])
        assert hashlib.sha256(archive.read('resources/app/'+entry['path'])).hexdigest()==entry['sha256'],entry['path']
native=json.loads((we/'native.json').read_text(encoding='utf-8'));assert native['passed'] and len(native['checks'])==18
workspace=json.loads((we/'native-business.json').read_text(encoding='utf-8'));assert workspace['passed'] and len(workspace['checks'])==15
for filename,count in [('0.8B3-tests.log',132)]:
    text=(win/'evidence'/filename).read_text(encoding='utf-8-sig');assert f'pass {count}' in text and 'fail 0' in text
installation=json.loads((we/'installation.json').read_text(encoding='utf-8-sig'));assert all(installation['checks'].values());assert installation['new_installer_sha256']==digest(win/'dist/WhaleWorkbench-0.8.0-alpha.3-setup.exe')
files=[win/'dist/WhaleWorkbench-0.8.0-alpha.3-setup.exe',win/'dist/WhaleWorkbench-0.8.0-alpha.3-win-x64-portable.zip',android/'dist/jingjing-0.8.0-alpha.3.apk']
report={'version':'0.8.0-alpha.3','phase':'0.8B3','verified_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'windows_runtime_files':len(freeze['files']),'windows_runtime_aggregate':freeze['aggregateSha256'],'windows_node_and_shared_checks':132,'windows_native_checks':33,'windows_install_checks':len(installation['checks']),'android_checks':android_count,'android_known_slow_save_ms':1167,'android_all_attempts_passed':False,'physical_s23_tested':False,'public_server_tested':False,'packages':[{'path':str(p.relative_to(root)).replace('\\','/'),'bytes':p.stat().st_size,'sha256':digest(p)} for p in files]}
(we/'delivery.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
links=0
for name in ['0.8B3实施与验收记录.md','0.8B3人生地图账单与成就正式界面执行方案.md','0.8C整体候选联调与发布检查执行方案.md','未完成事项.md','开发缺口台账.md','人工验收清单.md']:
    p=root/'docs'/name
    for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf-8')):
        if '://' in target or target.startswith('#'):continue
        assert (p.parent/target.split('#')[0]).exists(),(name,target);links+=1
report['checked_document_links']=links
(we/'delivery.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True,indent=2))
