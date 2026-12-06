$ErrorActionPreference='Stop'
$projectPath=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$appVersion=(Get-Content (Join-Path $projectPath 'package.json') -Raw|ConvertFrom-Json).version
$portablePath=Join-Path $projectPath 'dist/WhaleWorkbench-win32-x64'
$freeze=Get-Content (Join-Path $projectPath "evidence/$appVersion/source-freeze.json") -Raw|ConvertFrom-Json
function Verify-Frozen { foreach($entry in $freeze.files){$file=Join-Path $portablePath ('resources/app/'+$entry.path);if((Get-FileHash -LiteralPath $file).Hash.ToLowerInvariant() -ne $entry.sha256){throw "Frozen file changed: $($entry.path)"}} }
Verify-Frozen
$sevenZip=Join-Path $env:LOCALAPPDATA 'electron-builder/Cache/7zip@1.0.0/7zip-win-x64-a34pt/bin/7za.exe'
$nsis=Join-Path $env:LOCALAPPDATA 'electron-builder/Cache/nsis-3.0.4.1/nsis-3.0.4.1-1mx3n/Bin/makensis.exe'
$zipPath=Join-Path $projectPath "dist/WhaleWorkbench-$appVersion-win-x64-portable.zip"
& $sevenZip a -tzip $zipPath "$portablePath/*" -mx=3 | Out-Null
if($LASTEXITCODE -ne 0){throw 'Portable archive failed'}
$manifestPath=Join-Path $projectPath "dist/uninstall-$appVersion.nsh"
& (Join-Path $PSScriptRoot 'write-uninstall-manifest.ps1') -AppDirectory $portablePath -Destination $manifestPath
& $nsis '/V2' '/INPUTCHARSET' 'UTF8' "/DAPPDIR=$portablePath" "/DAPPVERSION=$appVersion" "/DUNINSTALL_MANIFEST=$manifestPath" "/DOUTFILE=$(Join-Path $projectPath "dist/WhaleWorkbench-$appVersion-setup.exe")" (Join-Path $PSScriptRoot 'installer.nsi')
if($LASTEXITCODE -ne 0){throw 'NSIS compilation failed'}
Verify-Frozen
Write-Output "Packaged unchanged frozen runtime $appVersion"
