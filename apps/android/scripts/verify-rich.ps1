param([string]$Serial='emulator-5556', [switch]$Network)
$ErrorActionPreference='Stop'
if($Serial -notlike 'emulator-*'){throw 'Synthetic rich UI verification is restricted to an owned emulator.'}
$projectPath=Split-Path -Parent $PSScriptRoot
$adb=Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe'
Push-Location -LiteralPath $projectPath
try {
    & $adb -s $Serial install -r 'app/build/outputs/apk/debug/app-debug.apk'
    if($LASTEXITCODE -ne 0){throw 'Main APK installation failed'}
    & $adb -s $Serial install -r 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
    if($LASTEXITCODE -ne 0){throw 'Test APK installation failed'}
    $destination='evidence/0.3.0-alpha.3'
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    if($Network){
        $fixture=Get-Content -LiteralPath evidence/private/network.credentials.local.json -Raw | ConvertFrom-Json
        & $adb -s $Serial reverse tcp:4181 tcp:4181
        $networkResult=(& $adb -s $Serial shell am instrument -w -e suite draft_rich_network -e url $fixture.url -e token $fixture.token cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation | Out-String)
        $networkResult | Set-Content -LiteralPath "$destination/draft_rich_network.txt"
        $networkResult
        if($networkResult -match '(?m)^FAIL|Process crashed' -or $networkResult -notmatch 'PASS 4 Android draft tests'){throw 'Rich HTTP checks failed'}
    }
    $result=(& $adb -s $Serial shell am instrument -w -e suite draft_rich cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation | Out-String)
    $result | Set-Content -LiteralPath "$destination/draft_rich.txt"
    $result
    if($result -match '(?m)^FAIL|Process crashed' -or $result -notmatch 'PASS 38 Android draft tests'){throw 'Rich UI checks failed; do not force stop unfinished notes'}
    & $adb -s $Serial shell am force-stop cn.jingjing.workstation.dev
    $reopen=(& $adb -s $Serial shell am instrument -w -e suite draft_rich_reopen cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation | Out-String)
    $reopen | Set-Content -LiteralPath "$destination/rich-process-reopen.txt"
    $reopen
    if($reopen -match '(?m)^FAIL|Process crashed' -or $reopen -notmatch 'PASS 1 Android draft tests'){throw 'Fresh-process rich restore failed'}
} finally {Pop-Location}
