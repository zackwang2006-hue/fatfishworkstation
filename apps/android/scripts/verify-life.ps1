param([string]$Serial='emulator-5556',[string]$Suite='life_contract',[switch]$Install,[switch]$Network)
$ErrorActionPreference='Stop'
if($Serial -ne 'emulator-5556'){throw 'Select and verify ownership before using another device.'}
$projectPath=Split-Path -Parent $PSScriptRoot
$adb=Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe'
Push-Location -LiteralPath $projectPath
try {
    $destination='evidence/0.4.0-alpha.1'
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    if($Install){
        & $adb -s $Serial install -r app/build/outputs/apk/debug/app-debug.apk
        if($LASTEXITCODE -ne 0){throw 'Main APK installation failed'}
        & $adb -s $Serial install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
        if($LASTEXITCODE -ne 0){throw 'Test APK installation failed'}
    }
    $argsList=@('-s',$Serial,'shell','am','instrument','-w','-e','suite',$Suite)
    if($Network){
        $fixture=Get-Content -LiteralPath evidence/private/life-network.credentials.local.json -Raw | ConvertFrom-Json
        $port=([Uri]$fixture.url).Port
        & $adb -s $Serial reverse "tcp:$port" "tcp:$port"
        $argsList+=@('-e','url',$fixture.url,'-e','token',$fixture.token)
    }
    $argsList+='cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'
    $result=(& $adb @argsList | Out-String)
    $result | Set-Content -LiteralPath "$destination/$Suite.txt"
    $result
    if($result -match '(?m)^FAIL|Process crashed' -or $result -notmatch 'PASS \d+ Android'){throw "$Suite failed"}
} finally {Pop-Location}
