param([string]$Serial = 'emulator-5556', [switch]$Network)
$ErrorActionPreference = 'Stop'
if ($Serial -notlike 'emulator-*') { throw 'This verification run is scoped to an emulator; S23 testing is deferred.' }
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    & adb -s $Serial install -r 'app/build/outputs/apk/debug/app-debug.apk'
    if ($LASTEXITCODE -ne 0) { throw 'APK installation failed' }
    & adb -s $Serial install -r 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
    if ($LASTEXITCODE -ne 0) { throw 'Test APK installation failed' }
    & adb -s $Serial shell pm grant cn.jingjing.workstation.dev android.permission.POST_NOTIFICATIONS
    & adb -s $Serial shell appops set cn.jingjing.workstation.dev SCHEDULE_EXACT_ALARM allow
    $arguments = @('-s', $Serial, 'shell', 'am', 'instrument', '-w', '-e', 'suite', 'schedule')
    $expected = 21
    if ($Network) {
        $fixture = Get-Content -LiteralPath 'evidence/private/network.credentials.local.json' -Raw | ConvertFrom-Json
        & adb -s $Serial reverse tcp:4181 tcp:4181
        $arguments += @('-e', 'url', $fixture.url, '-e', 'token', $fixture.token)
        $expected = 24
    }
    $arguments += 'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'
    $result = (& adb @arguments | Out-String)
    $result | Set-Content -LiteralPath 'evidence/schedule-instrumentation.txt'
    $result
    if ($result -notmatch "PASS $expected Android schedule/reminder tests") { throw 'Schedule verification failed' }
} finally { Pop-Location }
