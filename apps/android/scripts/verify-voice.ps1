param([string]$Serial='emulator-5556',[string[]]$Suites=@('voice_contract'),[switch]$Install,[string]$CredentialFile='',[string]$EvidenceLabel='voice-device')
$ErrorActionPreference='Stop'
$projectPath=Split-Path -Parent $PSScriptRoot
$adb=Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
$evidence=Join-Path $projectPath 'evidence/0.7.0-alpha.1'
New-Item -ItemType Directory -Force -Path $evidence|Out-Null
$main=Join-Path $projectPath 'app/build/outputs/apk/debug/app-debug.apk'
$test=Join-Path $projectPath 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
$build=Get-Content -LiteralPath (Join-Path $projectPath 'evidence/build.json') -Raw|ConvertFrom-Json
if((Get-FileHash -LiteralPath $main).Hash.ToLowerInvariant() -ne $build.sha256 -or (Get-FileHash -LiteralPath $test).Hash.ToLowerInvariant() -ne $build.test_apk.sha256){throw 'APK fingerprint mismatch'}
if($Install){& $adb -s $Serial install -r $main;if($LASTEXITCODE -ne 0){throw 'main install failed'};& $adb -s $Serial install -r -t $test;if($LASTEXITCODE -ne 0){throw 'test install failed'}}
$credential=$null
if($CredentialFile){$credential=Get-Content -LiteralPath $CredentialFile -Raw|ConvertFrom-Json;$port=([Uri]$credential.url).Port;& $adb -s $Serial reverse "tcp:$port" "tcp:$port";if($LASTEXITCODE -ne 0){throw 'reverse failed'}}
$results=@();$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
foreach($suite in $Suites){
 & $adb -s $Serial shell am force-stop cn.jingjing.workstation.dev
 if($suite -eq 'voice_network'){& $adb -s $Serial shell input keyevent 4;& $adb -s $Serial shell pm revoke cn.jingjing.workstation.dev android.permission.RECORD_AUDIO;& $adb -s $Serial shell pm clear-permission-flags cn.jingjing.workstation.dev android.permission.RECORD_AUDIO user-set user-fixed}
 $arguments=@('-s',$Serial,'shell','am','instrument','-w','-r','-e','suite',$suite)
 if($credential){$arguments+=@('-e','baseUrl',$credential.url,'-e','url',$credential.url,'-e','token',$credential.token);if($credential.rotated_token){$arguments+=@('-e','rotated_token',$credential.rotated_token)};if($credential.other_token){$arguments+=@('-e','other_token',$credential.other_token)}}
 $arguments+='cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'
 $suiteStarted=Get-Date
 $log=Join-Path $evidence "$EvidenceLabel-$stamp-$suite.log"
 $lines=& $adb @arguments 2>&1 | Tee-Object -FilePath $log | ForEach-Object {Write-Host ("$_" -replace 'token=[^ ]+','token=[redacted]');$_}; $code=$LASTEXITCODE
 $suiteEnded=Get-Date
 $text=$lines -join "`n"
 $ok=$code -eq 0 -and $text.Contains('INSTRUMENTATION_CODE: -1') -and -not $text.Contains('FAIL after')
 if($suite.StartsWith('voice') -and $text -notmatch 'PASS [0-9]+ Android voice checks'){$ok=$false}
 $results+=@{suite=$suite;passed=$ok;log=$log;main_sha256=$build.sha256;test_sha256=$build.test_apk.sha256;direct_run=$true;started_at_utc=$suiteStarted.ToUniversalTime().ToString('o');finished_at_utc=$suiteEnded.ToUniversalTime().ToString('o');elapsed_ms=($suiteEnded-$suiteStarted).TotalMilliseconds}
 if(-not $ok){$results|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $evidence "$EvidenceLabel-$stamp-results.json");throw "Suite failed: $suite"}
}
$results|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $evidence "$EvidenceLabel-$stamp-results.json")
