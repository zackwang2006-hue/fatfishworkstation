$ErrorActionPreference='Stop'
node scripts/verify-c2a5-cold-windows.mjs > apps/windows/evidence/0.8C2A5/cold-final.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Windows cold failed'}
node scripts/verify-c2a5-native-windows.mjs > apps/windows/evidence/0.8C2A5/native-final.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Windows scale failed'}
node apps/windows/scripts/rich-smoke.mjs > apps/windows/evidence/0.8C2A5/rich-final.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Rich persistence failed'}
& apps/windows/scripts/package-frozen.ps1 > apps/windows/evidence/0.8C2A5/package.log 2>&1
if($LASTEXITCODE -ne 0){throw 'Package failed'}
& scripts/test-installation.ps1 -OldInstaller 'C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-0.8.1-alpha.5-setup.exe' -NewInstaller 'C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-0.8.1-alpha.6-setup.exe' -AppDirectory 'C:/FatFishWorkstation/apps/windows/dist/WhaleWorkbench-win32-x64' -EvidencePath 'C:/FatFishWorkstation/apps/windows/evidence/0.8C2A5/installation.json' -RetainedEvidence 'C:/FatFishWorkstation/apps/windows/evidence/0.8C2A4/installation.json' -OldVersion '0.8.1-alpha.5' -NewVersion '0.8.1-alpha.6' > apps/windows/evidence/0.8C2A5/installation.log 2>&1
