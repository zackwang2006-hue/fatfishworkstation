param()
$ErrorActionPreference='Stop'
$project=Split-Path -Parent $PSScriptRoot
$dest=Join-Path $project 'evidence/0.7.0-alpha.1'
Copy-Item -LiteralPath (Join-Path $project 'evidence/build.json') -Destination (Join-Path $dest 'build.json') -Force
Copy-Item -LiteralPath (Join-Path $project 'evidence/build.log') -Destination (Join-Path $dest 'build.log') -Force
Copy-Item -LiteralPath (Join-Path $project 'app/build/reports/lint-results-debug.xml') -Destination (Join-Path $dest 'lint.xml') -Force
Copy-Item -LiteralPath (Join-Path $project 'app/build/outputs/apk/debug/app-debug.apk') -Destination (Join-Path $project 'dist/jingjing-0.7.0-alpha.1.apk') -Force
Copy-Item -LiteralPath (Join-Path $project 'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk') -Destination (Join-Path $project 'dist/jingjing-0.7.0-alpha.1.androidTest.apk') -Force
$signer=Get-ChildItem -Path "$env:LOCALAPPDATA/Android/Sdk/build-tools/*/apksigner.bat" | Sort-Object FullName -Descending | Select-Object -First 1
& $signer.FullName verify --verbose (Join-Path $project 'dist/jingjing-0.7.0-alpha.1.apk') | Set-Content (Join-Path $dest 'signature-main.txt')
if($LASTEXITCODE -ne 0){throw 'main signature failed'}
& $signer.FullName verify --verbose (Join-Path $project 'dist/jingjing-0.7.0-alpha.1.androidTest.apk') | Set-Content (Join-Path $dest 'signature-test.txt')
if($LASTEXITCODE -ne 0){throw 'test signature failed'}
