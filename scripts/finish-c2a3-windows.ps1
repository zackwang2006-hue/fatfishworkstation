param([switch]$SkipCore,[switch]$SkipPerformance)
$ErrorActionPreference='Stop'
if(-not $SkipCore){
& apps/windows/scripts/build.ps1 -StageOnly > apps/windows/evidence/0.8C2A3/stage-delivery.log 2>&1
node apps/windows/scripts/freeze-source.mjs > apps/windows/evidence/0.8C2A3/freeze-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Freeze failed'}
node --test --test-concurrency=1 apps/windows/tests/*.test.mjs foundation/client/server-cache.test.mjs foundation/tests/paging.test.mjs > apps/windows/evidence/0.8C2A3/tests-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Core tests failed'}
node --test foundation/tests/cache-http.test.mjs > apps/windows/evidence/0.8C2A3/cache-http.log 2>&1
if($LASTEXITCODE -ne 0){throw 'HTTP tests failed'}
}
if(-not $SkipPerformance){
node scripts/verify-c2a3-cold-windows.mjs > apps/windows/evidence/0.8C2A3/cold-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Cold tests failed'}
node scripts/verify-c2a3-native-windows.mjs > apps/windows/evidence/0.8C2A3/native-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Scale tests failed'}
node scripts/verify-c2a3-references.mjs > apps/windows/evidence/0.8C2A3/references-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'References tests failed'}
}
node apps/windows/scripts/agent-smoke.mjs > apps/windows/evidence/0.8C2A3/agent-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Native agent tests failed'}
node apps/windows/scripts/rich-smoke.mjs > apps/windows/evidence/0.8C2A3/rich-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Rich tests failed'}
New-Item -ItemType Directory -Force foundation/evidence/0.8C2A3 | Out-Null
node scripts/verify-c2a3-agent-integration.mjs > foundation/evidence/0.8C2A3/agent-delivery.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Agent integration failed'}
& apps/windows/scripts/package-frozen.ps1 > apps/windows/evidence/0.8C2A3/package-delivery.log 2>&1
& scripts/test-installation.ps1 -OldInstaller C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-0.8.1-alpha.3-setup.exe -NewInstaller C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-0.8.1-alpha.4-setup.exe -AppDirectory C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-win32-x64 -EvidencePath C:/FatFishWorkstation/apps/windows/evidence/0.8C2A3/installation.json -RetainedEvidence C:/FatFishWorkstation/apps/windows/evidence/0.8C2A2/installation.json -OldVersion 0.8.1-alpha.3 -NewVersion 0.8.1-alpha.4 > apps/windows/evidence/0.8C2A3/installation.log 2>&1
