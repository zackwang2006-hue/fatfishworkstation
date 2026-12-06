param([string]$Serial='emulator-5556',[string]$ResumeStamp='')
$ErrorActionPreference='Stop'
$project=Split-Path -Parent $PSScriptRoot
$dest=Join-Path $project 'evidence/0.7.0-alpha.2'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
$build=Get-Content -LiteralPath (Join-Path $project 'evidence/build.json') -Raw | ConvertFrom-Json
$main=Join-Path $project 'app/build/outputs/apk/debug/app-debug.apk'
$test=Join-Path $project 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
function Check-Inputs {
 if((Get-FileHash -LiteralPath $main).Hash.ToLowerInvariant() -ne $build.sha256 -or (Get-FileHash -LiteralPath $test).Hash.ToLowerInvariant() -ne $build.test_apk.sha256){throw 'APK changed'}
}
Check-Inputs
& adb -s $Serial install -r $main
if($LASTEXITCODE -ne 0){throw 'Main install failed'}
& adb -s $Serial install -r -t $test
if($LASTEXITCODE -ne 0){throw 'Test install failed'}
$stamp=if($ResumeStamp){$ResumeStamp}else{Get-Date -Format 'yyyyMMdd-HHmmss'}
$results=@()
foreach($suite in @('companion','chat_contract','chat_ui','voice_contract','agent_contract','foundation')) {
 & adb -s $Serial shell am force-stop cn.jingjing.workstation.dev
 $log=Join-Path $dest "$stamp-$suite.log"
 $reused=$ResumeStamp -and (Test-Path -LiteralPath $log)
 if($reused){if((Get-Item -LiteralPath $log).LastWriteTimeUtc -lt ([DateTime]$build.built_at_utc).ToUniversalTime()){throw "Old log predates build"};$text=Get-Content -LiteralPath $log -Raw;$LASTEXITCODE=0}
 else {$text=(& adb -s $Serial shell am instrument -w -r -e suite $suite cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation | Out-String)
 $text | Set-Content -LiteralPath $log -Encoding utf8}
 if($LASTEXITCODE -ne 0 -or $text -notmatch 'INSTRUMENTATION_CODE: -1' -or $text -match 'stream=FAIL|INSTRUMENTATION_FAILED'){throw "Suite failed: $suite; see $log"}
 $matches=[regex]::Matches($text,'PASS (\d+) (?:companion emulator checks|Android[^\r\n]*)')
 if($matches.Count -eq 0){throw "Missing suite count: $suite"}
 $count=[int]$matches[$matches.Count-1].Groups[1].Value
 if($suite -eq 'companion' -and $count -ne 12){throw 'Companion count mismatch'}
 $results+=@{suite=$suite;passed=$true;count=$count;log=$log;retained_same_build_log=[bool]$reused;main_sha256=$build.sha256;test_sha256=$build.test_apk.sha256}
 Write-Output "$suite passed: $count"
}
Check-Inputs
& adb -s $Serial pull /sdcard/Android/data/cn.jingjing.workstation.dev/files/companion-evidence/companion.json (Join-Path $dest 'companion.json')
if($LASTEXITCODE -ne 0){throw 'Evidence pull failed'}
& adb -s $Serial pull /sdcard/Android/data/cn.jingjing.workstation.dev/files/companion-evidence/android-companion.png (Join-Path $dest 'android-companion.png')
if($LASTEXITCODE -ne 0){throw 'Screenshot pull failed'}
$installed=((& adb -s $Serial shell pm path cn.jingjing.workstation.dev) -join '').Trim().Replace('package:','')
if(-not $installed.StartsWith('/data/app/') -or -not $installed.EndsWith('/base.apk')){throw 'Unexpected installed path'}
& adb -s $Serial pull $installed (Join-Path $dest 'installed-main.apk')
if($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath (Join-Path $dest 'installed-main.apk')).Hash.ToLowerInvariant() -ne $build.sha256){throw 'Installed APK differs'}
[ordered]@{passed=$true;version='0.7.0-alpha.2';physical_s23_tested=$false;installed_main_sha256=$build.sha256;suites=$results}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $dest 'verification.json') -Encoding utf8
Copy-Item -LiteralPath (Join-Path $project 'evidence/build.json') -Destination (Join-Path $dest 'build.json') -Force
Copy-Item -LiteralPath (Join-Path $project 'evidence/build.log') -Destination (Join-Path $dest 'build.log') -Force
Copy-Item -LiteralPath (Join-Path $project 'app/build/reports/lint-results-debug.xml') -Destination (Join-Path $dest 'lint.xml') -Force
Copy-Item -LiteralPath $main -Destination (Join-Path $project 'dist/jingjing-0.7.0-alpha.2.apk') -Force
Copy-Item -LiteralPath $test -Destination (Join-Path $project 'dist/jingjing-0.7.0-alpha.2.androidTest.apk') -Force
