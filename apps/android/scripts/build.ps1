param([string]$Gradle = '', [switch]$Offline)
$ErrorActionPreference = 'Stop'
$projectPath = Split-Path -Parent $PSScriptRoot
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/draft-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/draft-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/rich-editor-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/rich-editor-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/bill-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/bill-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/life-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/life-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/chat-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/chat-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/agent-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/agent-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/memory-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/memory-fixtures.json') -Force
Copy-Item -LiteralPath (Join-Path $projectPath '../../foundation/contracts/voice-fixtures.json') -Destination (Join-Path $projectPath 'app/src/androidTest/assets/voice-fixtures.json') -Force
if (-not $env:JAVA_HOME) { $env:JAVA_HOME = 'C:\Program Files\Java\jdk-21' }
if (-not $env:ANDROID_HOME) { $env:ANDROID_HOME = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
if (-not $Gradle) {
    $installed = Get-Command gradle -ErrorAction SilentlyContinue
    if ($installed) { $Gradle = $installed.Source }
    else {
        $cached = Get-ChildItem -Path (Join-Path $env:USERPROFILE '.gradle\wrapper\dists\gradle-9.6.0-bin\*\gradle-9.6.0\bin\gradle.bat') -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cached) { $Gradle = $cached.FullName }
    }
}
if (-not $Gradle) { throw 'Gradle 9.6 is required. Pass -Gradle with its absolute path.' }
New-Item -ItemType Directory -Force -Path (Join-Path $projectPath 'evidence') | Out-Null
function Get-BuildFingerprint {
    $mainHashes=[ordered]@{}; $testHashes=[ordered]@{}; $inputHashes=[ordered]@{}
    foreach($group in @(@{root='app/src/main';target=$mainHashes},@{root='app/src/androidTest';target=$testHashes})) {
        foreach($file in (Get-ChildItem -LiteralPath (Join-Path $projectPath $group.root) -File -Recurse | Sort-Object FullName)) {
            $relative=$file.FullName.Substring($projectPath.Length+1).Replace('\','/')
            $group.target[$relative]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    foreach($relative in @('app/build.gradle','build.gradle','settings.gradle','gradle.properties','local.properties','scripts/build.ps1','gradle/wrapper/gradle-wrapper.properties','gradle/wrapper/gradle-wrapper.jar')) {
        $path=Join-Path $projectPath $relative
        if(Test-Path -LiteralPath $path){$inputHashes[$relative]=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()}
    }
    [ordered]@{source_sha256=$mainHashes;test_source_sha256=$testHashes;build_input_sha256=$inputHashes}
}
$buildStarted=[DateTime]::UtcNow.ToString('o')
$frozenInputs=Get-BuildFingerprint
[ordered]@{started_at_utc=$buildStarted;inputs=$frozenInputs}|ConvertTo-Json -Depth 10|Set-Content -LiteralPath (Join-Path $projectPath 'evidence/build-input-start.json')
Push-Location -LiteralPath $projectPath
try {
    $arguments = @(':app:assembleDebug', ':app:assembleDebugAndroidTest', ':app:lintDebug', '--no-daemon', '--console=plain')
    if ($Offline) { $arguments += '--offline' }
    # Windows PowerShell 5.1 wraps javac warning stderr as an ErrorRecord; only Gradle's exit code is a build failure.
    $buildErrorPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $Gradle @arguments 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath 'evidence/build.log'
        $buildExitCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $buildErrorPreference }
    if ($buildExitCode -ne 0) { throw 'Android build failed' }
    $afterInputs=Get-BuildFingerprint
    if(($frozenInputs|ConvertTo-Json -Depth 10 -Compress) -cne ($afterInputs|ConvertTo-Json -Depth 10 -Compress)){throw 'Build inputs changed during the build; this package is not a frozen-source artifact.'}
    $apk = Get-Item -LiteralPath 'app/build/outputs/apk/debug/app-debug.apk'
    $hash = (Get-FileHash -LiteralPath $apk.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $testApk=Get-Item -LiteralPath 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
    [ordered]@{ apk=$apk.FullName; bytes=$apk.Length; sha256=$hash; started_at_utc=$buildStarted;built_at_utc=[DateTime]::UtcNow.ToString('o'); source_sha256=$frozenInputs.source_sha256;test_source_sha256=$frozenInputs.test_source_sha256;build_input_sha256=$frozenInputs.build_input_sha256;inputs_unchanged=$true;test_apk=@{path=$testApk.FullName;bytes=$testApk.Length;sha256=(Get-FileHash -LiteralPath $testApk.FullName -Algorithm SHA256).Hash.ToLowerInvariant()}; target='Android 17 / API 37'; minimum_api=26; physical_s23_tested=$false } | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath 'evidence/build.json'
} finally { Pop-Location }
