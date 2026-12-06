$ErrorActionPreference='Stop'
1..20 | ForEach-Object { & apps/android/scripts/verify-c2a7.ps1 -Suites scale_cold -EvidenceLabel "cold-exclusive-$_" }
& apps/android/scripts/verify-c2a7.ps1 -Suites scale_ui -EvidenceLabel scale-final
python scripts/capture-c2a7-android.py
if($LASTEXITCODE -ne 0){throw 'Capture failed'}
& apps/android/scripts/verify-c2a7.ps1 -Suites scale_visual -EvidenceLabel visual-final
& "$env:LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" -s emulator-5556 pull /sdcard/Android/data/cn.jingjing.workstation.dev/files/c2a7-scale/ledger-header.png apps/android/evidence/0.8C2A7/ledger-header.png
& "$env:LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" -s emulator-5556 pull /sdcard/Android/data/cn.jingjing.workstation.dev/files/c2a7-scale/ledger-middle.png apps/android/evidence/0.8C2A7/ledger-middle.png
& "$env:LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" -s emulator-5556 pull /sdcard/Android/data/cn.jingjing.workstation.dev/files/c2a7-scale/ledger-footer.png apps/android/evidence/0.8C2A7/ledger-footer.png
& apps/android/scripts/verify-c2a7.ps1 -Suites @('scale_lifecycle','scale_mixed') -EvidenceLabel advanced-final
& "$env:LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" -s emulator-5556 pull /sdcard/Android/data/cn.jingjing.workstation.dev/files/c2a7-scale/metrics.jsonl apps/android/evidence/0.8C2A7/advanced-metrics.jsonl
& apps/android/scripts/verify-c2a7.ps1 -Suites @('foundation','schedule','billing_contract','billing_ui','billing_reopen','billing_pagination','draft_rich','draft_rich_reopen','life_scene') -EvidenceLabel regression
python scripts/capture-c2a7-life.py
if($LASTEXITCODE -ne 0){throw 'Life capture failed'}
& apps/android/scripts/verify-c2a7-network.ps1
& "$env:LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" -s emulator-5556 emu kill
