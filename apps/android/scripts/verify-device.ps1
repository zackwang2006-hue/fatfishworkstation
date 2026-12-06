param([string]$Serial = 'emulator-5556', [switch]$Network)
$ErrorActionPreference = 'Stop'
$projectPath = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectPath
try {
    & adb -s $Serial install -r 'app/build/outputs/apk/debug/app-debug.apk'
    if ($LASTEXITCODE -ne 0) { throw 'APK installation failed' }
    & adb -s $Serial install -r 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
    if ($LASTEXITCODE -ne 0) { throw 'Test APK installation failed' }
    $arguments = @('-s', $Serial, 'shell', 'am', 'instrument', '-w')
    $expected = 20
    if ($Network) {
        # Credentials belong solely to scripts/network-fixture.mjs, never a real account.
        $fixture = Get-Content -LiteralPath 'evidence/private/network.credentials.local.json' -Raw | ConvertFrom-Json
        & adb -s $Serial reverse tcp:4181 tcp:4181
        if ($LASTEXITCODE -ne 0) { throw 'adb reverse failed' }
        $arguments += @('-e', 'url', $fixture.url, '-e', 'token', $fixture.token)
        $expected = 24
    }
    $arguments += 'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'
    $result = (& adb @arguments | Out-String)
    $result | Set-Content -LiteralPath 'evidence/instrumentation.txt'
    $result
    if ($result -notmatch "PASS $expected Android SQLite/protocol tests") { throw 'Instrumentation did not pass all expected checks' }
} finally { Pop-Location }
