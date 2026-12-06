param([string]$Serial='emulator-5556',[string[]]$Suites=@('billing_contract','billing_ui','billing_reopen','billing_network','billing_import_ui'),[switch]$Install)
$ErrorActionPreference='Stop'
if($Serial -ne 'emulator-5556'){throw 'This run is restricted to the owned synthetic emulator.'}
$project=Split-Path -Parent $PSScriptRoot
$adb=Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe'
if((& $adb -s $Serial shell getprop ro.kernel.qemu).Trim() -ne '1'){throw 'Not a synthetic emulator'}
Push-Location -LiteralPath $project
try {
  $destination='evidence/0.5.0-alpha.1'
  New-Item -ItemType Directory -Force -Path $destination | Out-Null
  if($Install){
    & $adb -s $Serial install -r app/build/outputs/apk/debug/app-debug.apk
    if($LASTEXITCODE -ne 0){throw 'Main APK installation failed'}
    & $adb -s $Serial install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
    if($LASTEXITCODE -ne 0){throw 'Test APK installation failed'}
  }
  $fixture=Get-Content evidence/private/billing-network.credentials.local.json -Raw | ConvertFrom-Json
  $port=([Uri]$fixture.url).Port
  & $adb -s $Serial reverse "tcp:$port" "tcp:$port"
  foreach($suite in $Suites){
    & $adb -s $Serial shell am force-stop cn.jingjing.workstation.dev
    $selectedFixture=$fixture
    if($suite -in @('billing_undo_race','billing_undo_reopen','billing_scheduler_http')){$selectedFixture=Get-Content evidence/private/billing-fault.credentials.local.json -Raw | ConvertFrom-Json;$faultPort=([Uri]$selectedFixture.url).Port;& $adb -s $Serial reverse "tcp:$faultPort" "tcp:$faultPort"}
    $arguments=@('-s',$Serial,'shell','am','instrument','-w','-e','suite',$suite)
    if($suite -in @('foundation','schedule','protocol','draft','draft_activity','draft_rich_network','life_network','billing_network','billing_import_ui','billing_undo_race','billing_undo_reopen','billing_scheduler_http')){$arguments+=@('-e','url',$selectedFixture.url,'-e','token',$selectedFixture.token)}
    $arguments+='cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'
    $startedAt=[DateTime]::UtcNow.ToString("o")
    $output=(& $adb @arguments | Out-String)
    [ordered]@{suite=$suite;serial=$Serial;started_at_utc=$startedAt;ended_at_utc=[DateTime]::UtcNow.ToString("o");build_apk_sha256=(Get-FileHash app/build/outputs/apk/debug/app-debug.apk -Algorithm SHA256).Hash.ToLowerInvariant();build_test_apk_sha256=(Get-FileHash app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk -Algorithm SHA256).Hash.ToLowerInvariant()}|ConvertTo-Json|Set-Content -LiteralPath "$destination/$suite.run.json"
    $output | Set-Content -LiteralPath "$destination/$suite.txt"
    $summary=($output -split "`r?`n" | Where-Object {$_ -match '^PASS \d+ Android|^FAIL'}) -join "`n"
    Write-Output "$suite`: $summary"
    if($output -match '(?m)^FAIL|Process crashed|INSTRUMENTATION_FAILED' -or $output -notmatch 'PASS \d+ Android'){$output;throw "$suite failed"}
  }
} finally {Pop-Location}


