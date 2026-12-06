$ErrorActionPreference='Stop'
1..20 | ForEach-Object { & apps/android/scripts/verify-c2a3.ps1 -Suites scale_cold -EvidenceLabel "cold-exclusive-$_" }
& apps/android/scripts/verify-c2a3.ps1 -Suites scale_ui -EvidenceLabel scale-final
python scripts/capture-c2a3-android.py
if($LASTEXITCODE -ne 0){throw 'Capture failed'}
& apps/android/scripts/verify-c2a3.ps1 -Suites @('foundation','schedule','billing_contract','billing_ui','billing_reopen','billing_pagination','draft_rich','draft_rich_reopen','life_scene') -EvidenceLabel regression
& apps/android/scripts/verify-c2a3-network.ps1
& "$env:LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" -s emulator-5556 emu kill
