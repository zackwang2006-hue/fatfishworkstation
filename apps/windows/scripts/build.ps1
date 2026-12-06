param([string]$ElectronArchive = (Join-Path $env:LOCALAPPDATA 'electron/Cache/f22ed746d6afe4413723c1ec95408e33d6635bf7d817a70edb1df9220a236ab0/electron-v45.0.0-win32-x64.zip'), [switch]$StageOnly)
$ErrorActionPreference = 'Stop'
$projectPath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$appVersion = (Get-Content -LiteralPath (Join-Path $projectPath 'package.json') -Raw | ConvertFrom-Json).version
$portablePath = Join-Path $projectPath 'dist/WhaleWorkbench-win32-x64'
$sevenZip = Join-Path $env:LOCALAPPDATA 'electron-builder/Cache/7zip@1.0.0/7zip-win-x64-a34pt/bin/7za.exe'
$nsis = Join-Path $env:LOCALAPPDATA 'electron-builder/Cache/nsis-3.0.4.1/nsis-3.0.4.1-1mx3n/Bin/makensis.exe'
& (Join-Path $PSScriptRoot 'create-icon.ps1')
[System.IO.Directory]::CreateDirectory($portablePath) | Out-Null
if (-not (Test-Path -LiteralPath (Join-Path $portablePath 'WhaleWorkbench.exe'))) {
  if (Test-Path -LiteralPath $sevenZip) { & $sevenZip x $ElectronArchive "-o$portablePath" -y | Out-Null; if ($LASTEXITCODE -ne 0) { throw 'Electron extraction failed' } }
  else { Expand-Archive -LiteralPath $ElectronArchive -DestinationPath $portablePath -Force }
  Move-Item -LiteralPath (Join-Path $portablePath 'electron.exe') -Destination (Join-Path $portablePath 'WhaleWorkbench.exe')
}
$appPath = Join-Path $portablePath 'resources/app'
[System.IO.Directory]::CreateDirectory($appPath) | Out-Null
foreach ($name in @('background.mjs','connection.mjs','package.json','main.mjs','preload.cjs','shared.mjs','vault.mjs','controller.mjs','attachment-library.mjs','local-database.mjs','reminders.mjs','note-drafts.mjs','auto-sync.mjs','rich-note.mjs','life-drafts.mjs','bill-drafts.mjs','bill-query.mjs','bill-imports.mjs','chat-client.mjs','agent-client.mjs','memory-client.mjs','voice-client.mjs','voice-permission.mjs','wake-engine.mjs','wake-worker.mjs','wake-service.mjs','companion-state.mjs','companion-window.mjs','companion-preload.cjs')) { Copy-Item -LiteralPath (Join-Path $projectPath $name) -Destination $appPath -Force }
foreach ($name in @('ui','assets','node_modules')) { Copy-Item -LiteralPath (Join-Path $projectPath $name) -Destination $appPath -Recurse -Force }
[System.IO.Directory]::CreateDirectory((Join-Path $appPath 'scripts')) | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'scale-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'business-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'workspaces-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'shell-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'electron-smoke.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'agent-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'memory-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'voice-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'wake-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'companion-native.mjs') -Destination (Join-Path $appPath 'scripts') -Force
$vendorPath = Join-Path $appPath 'vendor/foundation/client'
[System.IO.Directory]::CreateDirectory($vendorPath) | Out-Null
foreach ($name in @('offline-queue.mjs','server-cache.mjs')) { Copy-Item -LiteralPath (Join-Path $projectPath "../../foundation/client/$name") -Destination $vendorPath -Force }
$contractPath = Join-Path $appPath 'vendor/foundation/contracts'
[System.IO.Directory]::CreateDirectory($contractPath) | Out-Null
foreach ($name in @('event.mjs','record.mjs','draft.mjs','life.mjs','bill.mjs','chat.mjs','agent.mjs','memory.mjs','voice.mjs')) { Copy-Item -LiteralPath (Join-Path $projectPath "../../foundation/contracts/$name") -Destination $contractPath -Force }
if ($StageOnly) { Write-Output "Staged $appVersion"; exit 0 }
$zipPath = Join-Path $projectPath "dist/WhaleWorkbench-$appVersion-win-x64-portable.zip"
if (Test-Path -LiteralPath $sevenZip) { & $sevenZip a -tzip $zipPath "$portablePath/*" -mx=3 | Out-Null; if ($LASTEXITCODE -ne 0) { throw 'Portable archive failed' } }
else { Compress-Archive -Path (Join-Path $portablePath '*') -DestinationPath $zipPath -Force }
if (Test-Path -LiteralPath $nsis) {
  $manifestPath = Join-Path $projectPath "dist/uninstall-$appVersion.nsh"
  & (Join-Path $PSScriptRoot 'write-uninstall-manifest.ps1') -AppDirectory $portablePath -Destination $manifestPath
  & $nsis '/V2' '/INPUTCHARSET' 'UTF8' "/DAPPDIR=$portablePath" "/DAPPVERSION=$appVersion" "/DUNINSTALL_MANIFEST=$manifestPath" "/DOUTFILE=$(Join-Path $projectPath "dist/WhaleWorkbench-$appVersion-setup.exe")" (Join-Path $PSScriptRoot 'installer.nsi')
  if ($LASTEXITCODE -ne 0) { throw 'NSIS compilation failed' }
}
Get-ChildItem -LiteralPath (Join-Path $projectPath 'dist') | Select-Object Name,Length

