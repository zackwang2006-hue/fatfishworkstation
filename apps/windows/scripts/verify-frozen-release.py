from pathlib import Path
import hashlib
import json
import zipfile
from datetime import datetime, timezone

project = Path(__file__).resolve().parents[1]
version = json.loads((project / 'package.json').read_text(encoding='utf-8'))['version']
evidence = project / 'evidence' / version
manifest = json.loads((evidence / 'source-freeze.json').read_text(encoding='utf-8'))
stage = project / 'dist' / 'WhaleWorkbench-win32-x64' / 'resources' / 'app'
expected = {item['path']: item for item in manifest['files']}
assert {p.relative_to(stage).as_posix() for p in stage.rglob('*') if p.is_file()} == set(expected)

def digest(data):
    return hashlib.sha256(data).hexdigest()

for name, item in expected.items():
    assert digest((stage / name).read_bytes()) == item['sha256'], name
    assert digest((evidence / 'frozen-app' / name).read_bytes()) == item['sha256'], name
    source = project.parents[1] / name.removeprefix('vendor/') if name.startswith('vendor/foundation/') else project / name
    assert digest(source.read_bytes()) == item['sha256'], name

archive = project / 'dist' / f'WhaleWorkbench-{version}-win-x64-portable.zip'
with zipfile.ZipFile(archive) as package:
    prefixes = [n[:-len('package.json')] for n in package.namelist() if n.endswith('resources/app/package.json')]
    assert len(prefixes) == 1
    prefix = prefixes[0]
    actual = {n[len(prefix):] for n in package.namelist() if n.startswith(prefix) and not n.endswith('/')}
    assert actual == set(expected), (actual - set(expected), set(expected) - actual)
    for name, item in expected.items():
        assert digest(package.read(prefix + name)) == item['sha256'], name

def read(name):
    return json.loads((evidence / name).read_text(encoding='utf-8'))

log = (evidence / 'tests.tap').read_text(encoding='utf-8')
assert '# fail 0' in log and '# tests 165' in log
voice = read('voice-verification.json')
required_voice = ['noUnarmedMicrophonePermission','permissionDeniedRecoverable','realGetUserMediaWorkletWav','explicitMicReleased','serverAudioDeleted','unknownUsage','noChatOrBusinessBeforeApply','fullEditablePreviewTextOnly','atomicFillWithoutSend','sendOriginalChatDraft','cancelRecordingNoUpload','emptyTranscriptCannotApply','draftChangeRequiresReReview','displayedReviewHashRaceRejected','mergedLimitNoTruncation','cancelRunningDiscardsLateText','pageLeaveStopsMicrophone','duplicateStartRejected','identitySwitchStopsAndIsolates','twentyActualEditableForms','lostStartReceiptNoImplicitRetry','rendererReloadRetainsPending']
required_voice_reopen = ['ok','actualNewProcess','twentyEditedFormsMatched','offlineFullPreview','interruptedRecordingCleaned','noLiveMicrophone','pendingTaskSameRequestIds','readOnlyRecoveryNoNewASR','consumeReplayNoDuplicateAppend','oldTaskCannotOverwriteConsumed']
assert voice['ok'] and all(voice['checks'].get(k) is True for k in required_voice)
assert all(voice['forcedReopen'].get(k) is True for k in required_voice_reopen)
assert voice['sourceAggregateSha256'] == manifest['aggregateSha256'] and voice['inputs_unchanged'] is True
assert voice['runtimeFileCount'] == len(expected) and voice['saved'] == 20 and len(voice['durations']) == 20 and voice['maxPersistedMs'] <= 1000
assert voice['capture']['synthetic'] is True and voice['capture']['realEnvironmentMicrophone'] is False and voice['capture']['realASR'] is False
assert len(voice['capture']['calls']) == 24 and len({r['task_id'] for r in voice['capture']['calls']}) == 24
assert all(r['nonzero_ratio'] > .1 and r['bytes'] == 44 + r['sample_count'] * 2 for r in voice['capture']['calls'])
memory = read('memory-verification.json')
required_memory = ['chatNavigation','fixedPersonaVersionAddress','actualSearchControls','fullUnicodeSources','completeCorrectionPreview','noMutationBeforeConfirm','cancelNoWrite','correctedLocked','originalChatStillAccessible','deletedSuppressionVisible','staleReviewBlocked','skillExplicitVersionEnable','pauseQueuesNoInvocation','resumeQueuedTask','explicitTaskRetry','unknownUsageNotZero','explicitBoundedBackfill','lostReceiptDurable','forcedReopen','offlineSources','offlineCannotConfirm','stableRequestId','noDuplicate','noBusinessWrites']
assert memory['ok'] and all(memory['checks'].get(k) is True for k in required_memory)
assert memory['sourceAggregateSha256'] == manifest['aggregateSha256']
assert memory['forcedReopen']['ok'] and memory['forcedReopen']['finalVersion'] == 2
agent = read('agent-verification.json')
required_agent = ['firstCredentialForceKillReopen','noWriteBeforeConfirm','actualMountedPreview','completeBeforeAfter','sourceVisible','confirmedBusinessSync','businessNavigation','undoBusinessSync','cancelNoWrite','stalePreviewBlocked','completeBillPreview201','billConfirmed201','lostReceiptRetained','offlineReadOnly','pendingDecisionForceKillReopen','stableRequestId','noDuplicate']
required_agent += ['renderedSourceDisclosure','originalSourceNavigation','restoreCompletePreview','restoreNoWriteBeforeConfirm','restoreOriginalId','restoreUndo','billRowCompletePreview','billRowNoWriteBeforeConfirm','billRowFreshCachedRevision','billRowNavigation','billRowUndoNewRevision','credentialChangeInvalidatesPreview','credentialChangeNoBusinessWrite']
assert agent['ok'] and all(agent['checks'].get(k) is True for k in required_agent)
assert agent['sourceAggregateSha256'] == manifest['aggregateSha256']
assert agent['forcedReopen']['ok'] and agent['forcedReopen']['recordVersion'] == 1
chat = read('chat-verification.json')
assert chat['ok'] and chat['saved'] == 20 and chat['maxPersistedMs'] <= 1000
assert chat['forcedReopen']['ok'] and chat['forcedReopen']['completeMessages'] == 8
legacy = read('verification.json')
assert legacy['sourceAggregateSha256'] == manifest['aggregateSha256']
assert legacy['inputs_unchanged'] is True and legacy['runtimeFileCount'] == len(expected)
assert legacy['runtimeBeforeSha256'] == legacy['runtimeAfterSha256']
legacy_stages = ['initial','reopen','migration','schemaMigration','schemaTwoMigration','compatibility','notesEditor','notesReopen','forcedTermination','forcedReopen']
assert all(legacy[name]['ok'] for name in legacy_stages)
assert legacy['schemaMigration']['toSchema'] == 9 and legacy['schemaTwoMigration']['toSchema'] == 9
assert read('bill-offline100.json')['ok']

assert chat['sourceAggregateSha256'] == manifest['aggregateSha256']
node_inputs = read('node-final-inputs.json')
assert node_inputs['frozenRuntimeAggregate'] == manifest['aggregateSha256']
assert node_inputs.get('verifiedUnchangedAfterRun') is True
assert node_inputs.get('testLogSha256') == digest((evidence / 'tests.tap').read_bytes())
assert set(node_inputs['outputSha256']) == {'bill-offline100.json', 'life-500-sync.json'}
for name, expected_hash in node_inputs['outputSha256'].items():
    assert digest((evidence / name).read_bytes()) == expected_hash
life = read('life-500-sync.json')
assert life['ok'] is True and life['totalNodes'] == life['commandsSent'] == 500 and life['maxPathNodes'] == 8
assert life['dependencyRoundsIncludingFinalNoop'] == 9 and life['onePublicSyncCall'] is True and life['individualDurableReceipts'] is True
assert life['syncElapsedMs'] >= 0
for item in node_inputs['files']:
    assert digest((project.parents[1] / item['path']).read_bytes()) == item['sha256'], item['path']

baseline = json.loads((project / 'evidence/0.6.0-alpha.4/source-freeze.json').read_text(encoding='utf-8'))
baseline_files = {item['path']: item for item in baseline['files']}
unchanged = [name for name in expected if name in baseline_files and baseline_files[name]['sha256'] == expected[name]['sha256']]
changed = [name for name in expected if name in baseline_files and baseline_files[name]['sha256'] != expected[name]['sha256']]
added = [name for name in expected if name not in baseline_files]
artifacts = []
for filename in [f'WhaleWorkbench-{version}-setup.exe', archive.name]:
    path = project / 'dist' / filename
    artifacts.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path.read_bytes())})
result = {
    'ok': True, 'version': version, 'verifiedAt': datetime.now(timezone.utc).isoformat(),
    'sourceAggregateSha256': manifest['aggregateSha256'], 'stagedAndZipFilesMatchFreeze': len(expected),
    'artifacts': artifacts, 'nodeLog': 'tests.tap', 'nodeTests': 165,
    'legacyElectronStages': len(legacy_stages), 'legacyMigrationTarget': 9,
    'memory': memory, 'agent': agent, 'chat': chat, 'voice': voice, 'chatAcceptanceLimitMs': 1000,
    'chatNativeCandidateAggregateSha256': chat['sourceAggregateSha256'], 'nodeInputs': node_inputs['inputAggregateSha256'],
    'chatEvidenceReuse': 'None. Final native chat and Node suites rerun on the final frozen runtime. Older candidates are retained only as history.',
    'unchangedFrom06D': unchanged, 'changedFrom06D': changed, 'addedFrom06D': added,
    'priorModulePerformance': 'Historical rich/life/bill-specific native timing and sphere FPS are not rerun or claimed as fresh 0.7A results. Old business has current Node regression and 10 native stages.',
    'billOffline100': read('bill-offline100.json'),
    'life500': life, 'nodeOutputSha256': node_inputs['outputSha256'],
    'historicalReportOutputIncident': read('historical-report-output-incident.json'),
    'realProviderGeneration': False,
    'installationAndCrossDeviceAcceptance': 'Performed separately by root integration; not implied by this file.'
}
(evidence / 'release-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'ok': True, 'sourceFiles': len(expected), 'artifacts': artifacts}, ensure_ascii=False))
