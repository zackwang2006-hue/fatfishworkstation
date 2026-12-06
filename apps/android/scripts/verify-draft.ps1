param([string]$Serial='emulator-5556', [switch]$Ui)
$ErrorActionPreference='Stop'
if ($Serial -notlike 'emulator-*') { throw 'This script is limited to an owned synthetic test emulator.' }
$projectPath=Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectPath
try {
    $adb=Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe'
    & $adb -s $Serial install -r 'app/build/outputs/apk/debug/app-debug.apk'
    if ($LASTEXITCODE -ne 0) { throw 'Application install failed' }
    & $adb -s $Serial install -r 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
    if ($LASTEXITCODE -ne 0) { throw 'Test install failed' }
    $suite=if($Ui){'draft_activity'}else{'draft'}
    $destination='evidence/0.3.0-alpha.3'
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    $result=(& $adb -s $Serial shell am instrument -w -e suite $suite 'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation' | Out-String)
    $result | Set-Content -LiteralPath "$destination/$suite.txt"
    $result
    if ($result -match '(?m)^FAIL|Process crashed' -or $result -notmatch 'PASS \d+ Android draft tests') { throw 'Draft suite failed; do not continue to termination test.' }
    if($Ui) {
        & $adb -s $Serial shell am force-stop cn.jingjing.workstation.dev
        $reopened=(& $adb -s $Serial shell am instrument -w -e suite draft_reopen 'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation' | Out-String)
        $reopened | Set-Content -LiteralPath "$destination/draft-process-reopen.txt"
        $reopened
        if ($reopened -match '(?m)^FAIL|Process crashed' -or $reopened -notmatch 'PASS 1 Android draft tests') { throw 'Fresh-process verification failed' }
    }
} finally { Pop-Location }
