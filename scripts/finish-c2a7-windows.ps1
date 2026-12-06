throw 'User constraint: foreground/native Windows UI verification is deferred. Do not run this script until a fully isolated non-disruptive environment is established.'
$ErrorActionPreference='Stop'
node scripts/verify-c2a7-cold-windows.mjs > apps/windows/evidence/0.8C2A7/cold-final.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Windows cold failed'}
node scripts/verify-c2a7-native-windows.mjs > apps/windows/evidence/0.8C2A7/native-final.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Windows scale failed'}
node apps/windows/scripts/rich-smoke.mjs > apps/windows/evidence/0.8C2A7/rich-final.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Rich persistence failed'}
# Frozen package was generated before final independent performance cohorts; delivery verifier compares every byte.
if(-not (Test-Path apps/windows/dist/WhaleWorkbench-0.8.1-alpha.8-setup.exe)){throw 'Frozen package missing'}
& scripts/test-installation.ps1 -OldInstaller 'C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-0.8.1-alpha.7-setup.exe' -NewInstaller 'C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-0.8.1-alpha.8-setup.exe' -AppDirectory 'C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-win32-x64' -EvidencePath 'C:/FatFishWorkstation/apps/windows/evidence/0.8C2A7/installation.json' -RetainedEvidence 'C:/FatFishWorkstation/apps/windows/evidence/0.8C2A6/installation.json' -OldVersion '0.8.1-alpha.7' -NewVersion '0.8.1-alpha.8' > apps/windows/evidence/0.8C2A7/installation.log 2>&1
