param([string]$Serial = 'emulator-5556', [switch]$Network)
$ErrorActionPreference = 'Stop'
if ($Serial -notlike 'emulator-*') { throw 'Protocol verification is scoped to an emulator; S23 remains deferred.' }
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    & adb -s $Serial install -r 'app/build/outputs/apk/debug/app-debug.apk'
    if ($LASTEXITCODE -ne 0) { throw 'APK installation failed' }
    & adb -s $Serial install -r 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
    if ($LASTEXITCODE -ne 0) { throw 'Test APK installation failed' }
    $arguments = @('-s', $Serial, 'shell', 'am', 'instrument', '-w', '-e', 'suite', 'protocol')
    if ($Network) {
        $fixture = Get-Content -LiteralPath 'evidence/private/network.credentials.local.json' -Raw | ConvertFrom-Json
        & adb -s $Serial reverse tcp:4181 tcp:4181
        if ($LASTEXITCODE -ne 0) { throw 'adb reverse failed' }
        $arguments += @('-e', 'url', $fixture.url, '-e', 'token', $fixture.token)
    }
    $arguments += 'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'
    $result = (& adb @arguments | Out-String)
    $result | Set-Content -LiteralPath 'evidence/protocol-instrumentation.txt'
    $result
    if ($result -match '(?m)^FAIL' -or $result -notmatch 'PASS \d+ Android protocol 2 tests') { throw 'Protocol verification failed' }
} finally { Pop-Location }
