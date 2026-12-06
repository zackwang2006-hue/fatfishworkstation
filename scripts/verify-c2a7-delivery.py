from pathlib import Path
import hashlib,json,zipfile,datetime,re
root=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
win=root/'apps/windows';android=root/'apps/android';we=win/'evidence/0.8C2A7';ae=android/'evidence/0.8C2A7';fe=root/'foundation/evidence/0.8C2A7';version='0.8.1-alpha.8'
build=read(ae/'build.json')
for group in ['source_sha256','test_source_sha256','build_input_sha256']:
 for name,sha in build[group].items():assert digest(android/name)==sha,('Android input changed',name)
for p in [android/'dist'/f'jingjing-{version}.apk',ae/'installed-main.apk']:assert digest(p)==build['sha256']
benchmark_build=read(ae/'benchmark-build.json')
assert benchmark_build['sha256']==build['sha256']
for group in ['source_sha256','build_input_sha256']:assert benchmark_build[group]==build[group]
assert benchmark_build['test_source_sha256'].keys()==build['test_source_sha256'].keys()
changed_test=[k for k in build['test_source_sha256'] if benchmark_build['test_source_sha256'][k]!=build['test_source_sha256'][k]]
assert changed_test==['app/src/androidTest/java/cn/jingjing/workstation/LedgerUiChecks.java'],changed_test
intermediate=read(ae/'recycle-attempt-build.json')
for group in ['source_sha256','build_input_sha256']:assert intermediate[group]==build[group]
assert intermediate['sha256']==build['sha256']
assert [k for k in build['test_source_sha256'] if intermediate['test_source_sha256'][k]!=build['test_source_sha256'][k]]==changed_test
assert digest(ae/'benchmark-test.apk')==benchmark_build['test_apk']['sha256']
assert digest(ae/'recycle-attempt-test.apk')==intermediate['test_apk']['sha256']
accepted_test_hashes={build['test_apk']['sha256'],benchmark_build['test_apk']['sha256'],intermediate['test_apk']['sha256']}
results_by_suite={};attempts=[]
for label in ['page-query','scale-final','regression','offline-recovery','advanced-final','visual-final']:
 paths=sorted(ae.glob(label+'-*-results.json'));assert paths,label
 for path in paths:
  data=read(path);data=data if isinstance(data,list) else [data]
  for item in data:
   assert item['main_sha256']==build['sha256'] and item['test_sha256'] in accepted_test_hashes
   attempts.append({'suite':item['suite'],'passed':item['passed'],'log':item['log']})
   if not item['passed']:continue
   text=Path(item['log']).read_text(encoding='utf-8-sig');assert 'INSTRUMENTATION_CODE: -1' in text and 'FAIL after' not in text
   results_by_suite[item['suite']]={'suite':item['suite'],'checks':int(re.search(r'INSTRUMENTATION_RESULT: stream=PASS (\d+)',text)[1]),'log':item['log']}
cold_paths=list(ae.glob('cold-exclusive-*-results.json'));assert len(cold_paths)==20
for path in cold_paths:
 item=read(path);assert item['passed'] and item['suite']=='scale_cold' and item['main_sha256']==build['sha256'] and item['test_sha256'] in accepted_test_hashes
 assert 'INSTRUMENTATION_CODE: -1' in Path(item['log']).read_text(encoding='utf-8-sig')
results=list(results_by_suite.values())
assert {'query','scale_visual','scale_ui','foundation','schedule','billing_contract','billing_ui','billing_reopen','billing_pagination','draft_rich','draft_rich_reopen','life_scene','integration_contract','integration_network','integration_reopen','scale_lifecycle','scale_mixed'}=={i['suite'] for i in results}
freeze=read(win/'evidence'/version/'source-freeze.json');stage=win/'dist/WhaleWorkbench-win32-x64/resources/app'
with zipfile.ZipFile(win/'dist'/f'WhaleWorkbench-{version}-win-x64-portable.zip') as archive:
 for e in freeze['files']:
  assert digest(stage/e['path'])==e['sha256']
  source=root/e['path'].removeprefix('vendor/') if e['path'].startswith('vendor/foundation/') else win/e['path']
  if source.exists():assert digest(source)==e['sha256'],e['path']
  assert hashlib.sha256(archive.read('resources/app/'+e['path'])).hexdigest()==e['sha256']
benchmark=read(we/'benchmark-source-freeze.json');before={f['path']:f['sha256'] for f in benchmark['files']};after={f['path']:f['sha256'] for f in freeze['files']};assert before.keys()==after.keys()
assert before==after,'Final runtime must exactly match benchmark runtime'
agent=read(win/'evidence'/version/'agent-verification.json');assert agent['ok'] and all(agent['checks'].values());assert agent['sourceAggregateSha256']==freeze['aggregateSha256']
references=read(we/'references.json');assert references['passed'] and references['complete_record'] and references['old_epoch_rejected'] and references['sourceAggregateSha256']==benchmark['aggregateSha256']
performance=read(we/'performance.json');assert performance['android_scale_ui_passed'] and performance['android_large_rich_save_rounds']==20 and performance['android_large_rich_over_1000ms']==0
assert performance['android_exclusive_cold_rounds']==20
server=read(fe/'agent-integration.json');assert server['passed']
for name,sha in server['source_sha256'].items():assert digest(root/name)==sha,name
text=(we/'tests-delivery.log').read_text(encoding='utf-8-sig');assert 'pass 203' in text and 'fail 0' in text
assert 'pass 15' in (we/'cache-unit.log').read_text(encoding='utf-8-sig')
assert 'pass 6' in (we/'paging.log').read_text(encoding='utf-8-sig')
assert 'pass 2' in (we/'cache-http.log').read_text(encoding='utf-8-sig')
old_freeze=read(win/'evidence/0.8.1-alpha.7/source-freeze.json');old={x['path']:x['sha256'] for x in old_freeze['files']};new={x['path']:x['sha256'] for x in freeze['files']};assert old.keys()==new.keys()
changed=[k for k in old if old[k]!=new[k]];assert set(changed)=={'package.json','ui/index.html'},changed
for name in changed:
 old_text=(win/'evidence/0.8.1-alpha.7/frozen-app'/name).read_text(encoding='utf-8')
 new_text=(stage/name).read_text(encoding='utf-8')
 assert old_text.replace('alpha.7','alpha.8').replace('0.8C2A6','0.8C2A7')==new_text
files=[win/'dist'/f'WhaleWorkbench-{version}-setup.exe',win/'dist'/f'WhaleWorkbench-{version}-win-x64-portable.zip',android/'dist'/f'jingjing-{version}.apk']
report={'version':version,'phase':'0.8C2A7','verified_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'windows_runtime_files':len(freeze['files']),'windows_runtime_aggregate':freeze['aggregateSha256'],'windows_and_shared_checks':226,'windows_agent_native_checks':len(agent['checks']),'windows_install_checks':0,'windows_installation_tested':False,'windows_native_performance_tested':False,'windows_deferred_reason':'User prohibits foreground windows; native performance and installation deferred.','windows_runtime_only_label_changes':changed,'android_checks':sum(i['checks'] for i in results),'android_suites':results,'android_attempts':attempts,'scale_cache_records':51001,'scale_restore_evidence':'foundation/evidence/0.8C2A/scale-recovery.json','windows_rich_tested_this_phase':False,'performance_fully_passed':performance['performance_fully_passed'],'android_scale_ui_blocked':False,'android_internal_lifecycle_checks':10,'android_internal_mixed_checks':6,'remaining_android_ui_latency':not performance['android_performance_passed'],'android_performance_passed':performance['android_performance_passed'],'all_final_attempts_passed':all(a['passed'] for a in attempts),'android_test_only_changed_files':changed_test,'android_benchmark_test_sha256':benchmark_build['test_apk']['sha256'],'android_final_test_sha256':build['test_apk']['sha256'],'android_rich_strict_timing_passed':True,'android_life_scene_passed':True,'historical_and_diagnostic_slow_rounds_retained':True,'physical_s23_tested':False,'real_external_services_tested':False,'packages':[{'path':str(p.relative_to(root)).replace(chr(92),'/'),'bytes':p.stat().st_size,'sha256':digest(p)} for p in files]}
report.update({'android_production_identical_to_benchmark':True,'android_launcher_rounds':len(read(ae/'launcher-cold.json')['samples']),'windows_reference_checks':references['checks'],'windows_cold_rounds':0,'android_cold_rounds':len(cold_paths),'benchmark_runtime_aggregate':benchmark['aggregateSha256'],'windows_production_bytes_identical_to_current_functional_runtime':True})
links=0
for name in ['0.8C2A7实施与验收记录.md','0.8C2B1无干扰验收与持续运行准备.md','0.8C2性能规模与持续运行执行方案.md','未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md']:
 p=root/'docs'/name
 for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf-8')):
  if '://' in target or target.startswith('#'):continue
  assert (p.parent/target.split('#')[0]).exists() or (p.parent/target.split('#')[0]).resolve()==(we/'delivery.json').resolve(),(name,target);links+=1
report['checked_document_links']=links
(we/'delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True,indent=2))
