from pathlib import Path
import hashlib,json,zipfile,datetime,re
root=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
win=root/'apps/windows';android=root/'apps/android';we=win/'evidence/0.8C1';ae=android/'evidence/0.8C1';fe=root/'foundation/evidence/0.8C1';version='0.8.1-alpha.1'
build=read(ae/'build.json')
for group in ['source_sha256','test_source_sha256','build_input_sha256']:
 for name,sha in build[group].items():assert digest(android/name)==sha,('Android input changed',name)
for p in [android/'dist'/f'jingjing-{version}.apk',ae/'installed-main.apk']:assert digest(p)==build['sha256']
results_by_suite={};attempts=[]
for label in ['final-ui','offline-recovery']:
 paths=sorted(ae.glob(label+'-*-results.json'));assert paths,label
 for path in paths:
  data=read(path);data=data if isinstance(data,list) else [data]
  for item in data:
   assert item['main_sha256']==build['sha256'] and item['test_sha256']==build['test_apk']['sha256']
   attempts.append({'suite':item['suite'],'passed':item['passed'],'log':item['log']})
   if not item['passed']:continue
   text=Path(item['log']).read_text(encoding='utf-8-sig');assert 'INSTRUMENTATION_CODE: -1' in text and 'FAIL after' not in text
   results_by_suite[item['suite']]={'suite':item['suite'],'checks':int(re.search(r'INSTRUMENTATION_RESULT: stream=PASS (\d+)',text)[1]),'log':item['log']}
results=list(results_by_suite.values())
assert {'life_ui','life_reopen','draft_activity','draft_rich','draft_rich_reopen','billing_ui','billing_reopen','integration_contract','integration_network','integration_reopen'}=={i['suite'] for i in results}
freeze=read(win/'evidence'/version/'source-freeze.json');stage=win/'dist/WhaleWorkbench-win32-x64/resources/app'
with zipfile.ZipFile(win/'dist'/f'WhaleWorkbench-{version}-win-x64-portable.zip') as archive:
 for e in freeze['files']:
  assert digest(stage/e['path'])==e['sha256']
  source=root/e['path'].removeprefix('vendor/') if e['path'].startswith('vendor/foundation/') else win/e['path']
  if source.exists():assert digest(source)==e['sha256'],e['path']
  assert hashlib.sha256(archive.read('resources/app/'+e['path'])).hexdigest()==e['sha256']
agent=read(win/'evidence'/version/'agent-verification.json');assert agent['ok'] and all(agent['checks'].values());assert agent['sourceAggregateSha256']==freeze['aggregateSha256']
cross=read(fe/'integration-cross.json');assert cross['passed'] and len(cross['rounds'])==20
assert cross['client_fingerprints']['android_apk_sha256']==build['sha256']
assert cross['client_fingerprints']['android_test_apk_sha256']==build['test_apk']['sha256']
for name,sha in cross['client_fingerprints']['windows_source_sha256'].items():assert digest(stage/name)==sha,name
recovery=read(fe/'day-recovery.json');assert recovery['passed'] and all(recovery['checks'].values())
server=read(fe/'agent-integration.json');assert server['passed']
for name,sha in server['source_sha256'].items():assert digest(root/name)==sha,name
for name,sha in cross['client_fingerprints']['backend_source_sha256'].items():assert digest(root/'foundation'/name)==sha,name
for p,count in [(we/'tests.log',180),(root/'ops/evidence/0.8C1/recovery-tests.log',16)]:
 text=p.read_text(encoding='utf-8-sig');assert f'pass {count}' in text and 'fail 0' in text
installation=read(we/'installation.json');assert all(installation['checks'].values());assert installation['new_installer_sha256']==digest(win/'dist'/f'WhaleWorkbench-{version}-setup.exe')
files=[win/'dist'/f'WhaleWorkbench-{version}-setup.exe',win/'dist'/f'WhaleWorkbench-{version}-win-x64-portable.zip',android/'dist'/f'jingjing-{version}.apk']
report={'version':version,'phase':'0.8C1','verified_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'windows_runtime_files':len(freeze['files']),'windows_runtime_aggregate':freeze['aggregateSha256'],'windows_node_checks':180,'windows_agent_native_checks':len(agent['checks']),'windows_install_checks':len(installation['checks']),'android_checks':sum(i['checks'] for i in results),'android_suites':results,'android_attempts':attempts,'cross_rounds':20,'cross_p95_ms':cross['p95_ms'],'unified_restore_records':recovery['records'],'ops_tests':16,'all_attempts_passed':False,'historical_and_diagnostic_slow_rounds_retained':True,'physical_s23_tested':False,'real_external_services_tested':False,'packages':[{'path':str(p.relative_to(root)).replace(chr(92),'/'),'bytes':p.stat().st_size,'sha256':digest(p)} for p in files]}
links=0
for name in ['0.8C1实施与验收记录.md','0.8C2性能规模与持续运行执行方案.md','未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md']:
 p=root/'docs'/name
 for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf-8')):
  if '://' in target or target.startswith('#'):continue
  assert (p.parent/target.split('#')[0]).exists(),(name,target);links+=1
report['checked_document_links']=links
(we/'delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True,indent=2))
