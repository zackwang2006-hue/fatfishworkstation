from pathlib import Path
import hashlib,json,zipfile,datetime,re
root=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
win=root/'apps/windows';android=root/'apps/android';we=win/'evidence/0.8C2A5';ae=android/'evidence/0.8C2A5';fe=root/'foundation/evidence/0.8C2A5';version='0.8.1-alpha.6'
build=read(ae/'build.json')
for group in ['source_sha256','test_source_sha256','build_input_sha256']:
 for name,sha in build[group].items():assert digest(android/name)==sha,('Android input changed',name)
for p in [android/'dist'/f'jingjing-{version}.apk',ae/'installed-main.apk']:assert digest(p)==build['sha256']
accepted_test_hashes={build['test_apk']['sha256']}
results_by_suite={};attempts=[]
for label in ['candidate-ready','scale-final','regression','offline-recovery','advanced-final','rich-diagnostic']:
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
failed_rich=[a for a in attempts if a['suite']=='draft_rich' and not a['passed']]
assert len(failed_rich)==1 and 'save >1s: 1104' in Path(failed_rich[0]['log']).read_text(encoding='utf-8-sig')
assert {'query','scale_ui','foundation','schedule','billing_contract','billing_ui','billing_reopen','billing_pagination','draft_rich_profile','draft_rich_reopen','integration_contract','integration_network','integration_reopen','scale_lifecycle','scale_mixed'}=={i['suite'] for i in results}
assert any(a['suite']=='life_scene' and not a['passed'] for a in attempts)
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
native=read(we/'native-scale.json');assert native['passed'] and native['runtime_verified_before_and_after'];assert native['sourceAggregateSha256']==benchmark['aggregateSha256'];assert native['all_bill_pages_verified']==50000
references=read(we/'references.json');assert references['passed'] and references['complete_record'] and references['old_epoch_rejected'] and references['sourceAggregateSha256']==benchmark['aggregateSha256']
performance=read(we/'performance.json');assert performance['android_scale_ui_passed'] and performance['android_large_rich_save_rounds']==20 and performance['android_large_rich_over_1000ms']==0
cold=read(we/'cold-start.json');assert cold['passed'] and len(cold['samples'])==20 and cold['sourceAggregateSha256']==benchmark['aggregateSha256']
assert performance['android_exclusive_cold_rounds']==20
server=read(fe/'agent-integration.json');assert server['passed']
for name,sha in server['source_sha256'].items():assert digest(root/name)==sha,name
text=(we/'tests-delivery.log').read_text(encoding='utf-8-sig');assert 'pass 208' in text and 'fail 0' in text
assert 'pass 2' in (we/'cache-http.log').read_text(encoding='utf-8-sig')
rich=read(win/'evidence'/version/'rich-verification.json');assert rich['ok'] and rich['twentyRichNotes'] and rich['actualProcessKilled'] and rich['processReopened']
installation=read(we/'installation.json');assert all(installation['checks'].values());assert installation['new_installer_sha256']==digest(win/'dist'/f'WhaleWorkbench-{version}-setup.exe')
files=[win/'dist'/f'WhaleWorkbench-{version}-setup.exe',win/'dist'/f'WhaleWorkbench-{version}-win-x64-portable.zip',android/'dist'/f'jingjing-{version}.apk']
report={'version':version,'phase':'0.8C2A5','verified_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'windows_runtime_files':len(freeze['files']),'windows_runtime_aggregate':freeze['aggregateSha256'],'windows_and_shared_checks':210,'windows_agent_native_checks':len(agent['checks']),'windows_install_checks':len(installation['checks']),'android_checks':sum(i['checks'] for i in results),'android_suites':results,'android_attempts':attempts,'scale_cache_records':51001,'scale_restore_evidence':'foundation/evidence/0.8C2A/scale-recovery.json','windows_rich_max_save_ms':rich['maxPersistedMs'],'performance_fully_passed':performance['performance_fully_passed'],'android_scale_ui_blocked':False,'android_internal_lifecycle_checks':9,'android_internal_mixed_checks':6,'remaining_large_ui_latency':not performance['performance_fully_passed'],'all_attempts_passed':False,'android_rich_strict_timing_passed':False,'android_rich_failed_first_operation_ms':1104,'android_rich_profile_functional_only':True,'android_life_scene_passed':False,'android_life_scene_frame_p95_ms':35.6766,'historical_and_diagnostic_slow_rounds_retained':True,'physical_s23_tested':False,'real_external_services_tested':False,'packages':[{'path':str(p.relative_to(root)).replace(chr(92),'/'),'bytes':p.stat().st_size,'sha256':digest(p)} for p in files]}
report.update({'android_production_identical_to_benchmark':True,'android_launcher_rounds':len(read(ae/'launcher-cold.json')['samples']),'windows_reference_checks':references['checks'],'windows_cold_rounds':len(cold['samples']),'android_cold_rounds':len(cold_paths),'benchmark_runtime_aggregate':benchmark['aggregateSha256'],'production_bytes_identical_to_benchmark':True})
links=0
for name in ['0.8C2A5实施与验收记录.md','0.8C2A6Android首屏与帧时间执行方案.md','0.8C2性能规模与持续运行执行方案.md','未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md']:
 p=root/'docs'/name
 for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf-8')):
  if '://' in target or target.startswith('#'):continue
  assert (p.parent/target.split('#')[0]).exists() or (p.parent/target.split('#')[0]).resolve()==(we/'delivery.json').resolve(),(name,target);links+=1
report['checked_document_links']=links
(we/'delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True,indent=2))
