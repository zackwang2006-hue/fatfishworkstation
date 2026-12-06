param(
    [Parameter(Mandatory=$true)][string]$OldInstaller,
    [Parameter(Mandatory=$true)][string]$NewInstaller,
    [Parameter(Mandatory=$true)][string]$AppDirectory,
    [Parameter(Mandatory=$true)][string]$EvidencePath,
    [string]$RecoveryInstallation = '',
    [string]$RetainedEvidence = '',
    [string]$OldVersion = '0.1.0',
    [string]$NewVersion = '0.2.0'
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$installRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Programs\JingjingWorkbenchDev'))
$profileRoot = [IO.Path]::GetFullPath((Join-Path $env:APPDATA 'JingjingWorkbenchDev'))
$registryRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev'
$probeName = '.installation-probe-' + [Guid]::NewGuid().ToString('N') + '.txt'
$checks = [ordered]@{}
function Assert-Check([string]$Name, [bool]$Passed) {
    $checks[$Name] = $Passed
    if (-not $Passed) { throw "Installation check failed: $Name" }
}
function Run-Hidden([string]$File, [string[]]$Arguments, [int]$ExpectedExit = 0) {
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(120000)) { throw "Installer timed out; retained process $($process.Id) for inspection" }
    $process.Refresh()
    $stepPath = Join-Path ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($EvidencePath))) 'installation-steps.jsonl'
    [ordered]@{at_utc=[DateTime]::UtcNow.ToString('o');file=$File;arguments=$Arguments;expected=$ExpectedExit;actual=$process.ExitCode}|ConvertTo-Json -Compress|Add-Content -LiteralPath $stepPath -Encoding UTF8
    if ($process.ExitCode -ne $ExpectedExit) { throw "Unexpected exit from $File : expected $ExpectedExit, actual $($process.ExitCode)" }
    Assert-Check ('exit_' + [IO.Path]::GetFileName($File)) ($process.ExitCode -eq $ExpectedExit)
}
foreach ($file in @($OldInstaller,$NewInstaller,(Join-Path $AppDirectory 'WhaleWorkbench.exe'))) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required artifact is missing: $file" }
}
# Never replace an existing user's installation or profile during this test.
$priorProbeHashes = @{}
if ((Test-Path -LiteralPath $installRoot) -or (Test-Path -LiteralPath $profileRoot)) {
    if (-not $RetainedEvidence) { throw 'Existing installation/profile detected. No installation test actions were performed.' }
    $prior = Get-Content -LiteralPath $RetainedEvidence -Raw | ConvertFrom-Json
    if ($prior.install_directory -ne $installRoot -or -not $prior.checks.uninstall_removed_application -or -not $prior.checks.uninstall_removed_registry -or (Test-Path -LiteralPath $registryRoot)) { throw 'Prior test did not leave an uninstalled fixture' }
    $allowedProbes = @($prior.retained_test_files)
    foreach ($probe in $allowedProbes) {
        $absolute = [IO.Path]::GetFullPath($probe)
        if ([IO.Path]::GetDirectoryName($absolute) -notin @($installRoot,$profileRoot) -or [IO.Path]::GetFileName($absolute) -notmatch '^\.installation-probe-[a-f0-9]{32}\.txt$') { throw 'Prior evidence has an invalid probe path' }
        $priorProbeHashes[$absolute] = (Get-FileHash -LiteralPath $absolute).Hash
    }
    foreach ($retainedRoot in @($installRoot,$profileRoot)) {
        if (-not (Test-Path -LiteralPath $retainedRoot)) { continue }
        if ((Get-Item -LiteralPath $retainedRoot).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse-point fixture refused' }
        foreach ($entry in Get-ChildItem -LiteralPath $retainedRoot -Force) {
            if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -or ($entry.FullName -notin $allowedProbes -and $entry.FullName -ne (Join-Path $installRoot 'Uninstall.exe'))) { throw 'Existing non-test content detected; no installation actions performed' }
        }
    }
}
$initialRegistryLocation = $null
if (Test-Path -LiteralPath $registryRoot) {
    # A failed earlier custom-path test may have registered its own isolated fixture.
    # Preserve that directory; allow the normal fresh installer to replace only its registration.
    if (-not $RecoveryInstallation) { throw 'Existing registration detected. No installation test actions were performed.' }
    $recoveryRoot = [IO.Path]::GetFullPath($RecoveryInstallation)
    $evidenceRoot = [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($EvidencePath))
    if ([IO.Path]::GetDirectoryName($recoveryRoot) -ne $evidenceRoot -or [IO.Path]::GetFileName($recoveryRoot) -notmatch '^forbidden-install-[a-f0-9]{32}$') { throw 'Recovery path is not an isolated test fixture' }
    $registeredFixture = Get-ItemProperty -LiteralPath $registryRoot
    $fixtureMarker = Get-Content -LiteralPath (Join-Path $recoveryRoot 'jingjing-install.ini') -Raw
    if ($registeredFixture.InstallLocation -ne $recoveryRoot -or $registeredFixture.DisplayVersion -ne '0.2.0' -or -not $fixtureMarker.Contains('product=JingjingWorkbenchDev')) { throw 'Existing registration is not owned by this test fixture' }
    $initialRegistryLocation = $recoveryRoot
}
foreach ($ancestor in @($env:LOCALAPPDATA,(Join-Path $env:LOCALAPPDATA 'Programs'),$env:APPDATA)) {
    if (Test-Path -LiteralPath $ancestor) {
        if ((Get-Item -LiteralPath $ancestor).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse-point parent refused' }
    }
}
$refusedPath = Join-Path ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($EvidencePath))) ('forbidden-install-' + [Guid]::NewGuid().ToString('N'))
Run-Hidden ([IO.Path]::GetFullPath($NewInstaller)) @('/S', ('/D=' + $refusedPath)) 2
Assert-Check 'custom_install_directory_refused' (-not (Test-Path -LiteralPath $refusedPath))
if ($initialRegistryLocation) { Assert-Check 'refusal_preserved_existing_test_registry' ((Get-ItemProperty -LiteralPath $registryRoot).InstallLocation -eq $initialRegistryLocation) }
else { Assert-Check 'refusal_created_no_registry' (-not (Test-Path -LiteralPath $registryRoot)) }
Run-Hidden ([IO.Path]::GetFullPath($NewInstaller)) @('/S')
Assert-Check 'fresh_version_installed' ((Get-ItemProperty -LiteralPath $registryRoot).DisplayVersion -eq $NewVersion)
Assert-Check 'fresh_executable_present' (Test-Path -LiteralPath (Join-Path $installRoot 'WhaleWorkbench.exe'))
Run-Hidden (Join-Path $installRoot 'Uninstall.exe') @('/S', ('_?=' + $installRoot))
Assert-Check 'fresh_uninstall_removed_application' (-not (Test-Path -LiteralPath (Join-Path $installRoot 'WhaleWorkbench.exe')))
Assert-Check 'fresh_uninstall_removed_registry' (-not (Test-Path -LiteralPath $registryRoot))
Run-Hidden ([IO.Path]::GetFullPath($OldInstaller)) @('/S')
Assert-Check 'old_version_installed' ((Get-ItemProperty -LiteralPath $registryRoot).DisplayVersion -eq $OldVersion)
Assert-Check 'old_executable_present' (Test-Path -LiteralPath (Join-Path $installRoot 'WhaleWorkbench.exe'))
[IO.Directory]::CreateDirectory($profileRoot) | Out-Null
$profileProbe = Join-Path $profileRoot $probeName
$installationProbe = Join-Path $installRoot $probeName
[IO.File]::WriteAllText($profileProbe, 'preserve-user-data-' + $probeName)
[IO.File]::WriteAllText($installationProbe, 'preserve-unknown-file-' + $probeName)
$profileHash = (Get-FileHash -LiteralPath $profileProbe -Algorithm SHA256).Hash
$installationHash = (Get-FileHash -LiteralPath $installationProbe -Algorithm SHA256).Hash
Run-Hidden ([IO.Path]::GetFullPath($NewInstaller)) @('/S')
$registered = Get-ItemProperty -LiteralPath $registryRoot
Assert-Check 'new_version_registered' ($registered.DisplayVersion -eq $NewVersion)
Assert-Check 'fixed_install_location' ($registered.InstallLocation -eq $installRoot)
Assert-Check 'installed_executable_matches_package' ((Get-FileHash -LiteralPath (Join-Path $installRoot 'WhaleWorkbench.exe')).Hash -eq (Get-FileHash -LiteralPath (Join-Path $AppDirectory 'WhaleWorkbench.exe')).Hash)
$installedPackage = Get-Content -LiteralPath (Join-Path $installRoot 'resources\app\package.json') -Raw | ConvertFrom-Json
Assert-Check 'installed_application_version' ($installedPackage.version -eq $NewVersion)
$packagedApplication = [IO.Path]::GetFullPath((Join-Path $AppDirectory 'resources\app'))
$installedApplication = Join-Path $installRoot 'resources\app'
$packagedSources = @(Get-ChildItem -LiteralPath $packagedApplication -File -Recurse)
$installedSources = @(Get-ChildItem -LiteralPath $installedApplication -File -Recurse)
Assert-Check 'installed_source_file_count' ($installedSources.Count -eq $packagedSources.Count)
foreach ($source in $packagedSources) {
    $relative = $source.FullName.Substring($packagedApplication.Length + 1)
    $installedFile = Join-Path $installedApplication $relative
    $packagedFile = $source.FullName
    Assert-Check ('installed_source_matches_' + $relative) ((Get-FileHash -LiteralPath $installedFile).Hash -eq (Get-FileHash -LiteralPath $packagedFile).Hash)
}
Assert-Check 'upgrade_preserved_profile' ((Get-FileHash -LiteralPath $profileProbe).Hash -eq $profileHash)
Assert-Check 'upgrade_preserved_unknown_file' ((Get-FileHash -LiteralPath $installationProbe).Hash -eq $installationHash)
$lockedFile = [IO.File]::Open((Join-Path $installRoot 'WhaleWorkbench.exe'), [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
try { Run-Hidden (Join-Path $installRoot 'Uninstall.exe') @('/S', ('_?=' + $installRoot)) 3 }
finally { $lockedFile.Dispose() }
Assert-Check 'locked_file_failure_preserved_registry' (Test-Path -LiteralPath $registryRoot)
Assert-Check 'locked_file_failure_preserved_marker' (Test-Path -LiteralPath (Join-Path $installRoot 'jingjing-install.ini'))
Run-Hidden ([IO.Path]::GetFullPath($NewInstaller)) @('/S')
Assert-Check 'repair_after_blocked_uninstall' ((Get-FileHash -LiteralPath (Join-Path $installRoot 'WhaleWorkbench.exe')).Hash -eq (Get-FileHash -LiteralPath (Join-Path $AppDirectory 'WhaleWorkbench.exe')).Hash)
Run-Hidden (Join-Path $installRoot 'Uninstall.exe') @('/S', ('_?=' + $installRoot))
Assert-Check 'uninstall_removed_application' (-not (Test-Path -LiteralPath (Join-Path $installRoot 'WhaleWorkbench.exe')))
Assert-Check 'uninstall_removed_registry' (-not (Test-Path -LiteralPath $registryRoot))
Assert-Check 'uninstall_preserved_profile' ((Get-FileHash -LiteralPath $profileProbe).Hash -eq $profileHash)
Assert-Check 'uninstall_preserved_unknown_file' ((Get-FileHash -LiteralPath $installationProbe).Hash -eq $installationHash)
foreach ($probe in $priorProbeHashes.Keys) { Assert-Check ('previous_probe_preserved_' + ([IO.Path]::GetDirectoryName($probe) -eq $profileRoot) + '_' + [IO.Path]::GetFileName($probe)) ((Get-FileHash -LiteralPath $probe).Hash -eq $priorProbeHashes[$probe]) }
$report = [ordered]@{ verified_at = [DateTime]::UtcNow.ToString('o'); checks = $checks; old_version = $OldVersion; new_version = $NewVersion; old_installer_sha256 = (Get-FileHash -LiteralPath $OldInstaller).Hash.ToLowerInvariant(); new_installer_sha256 = (Get-FileHash -LiteralPath $NewInstaller).Hash.ToLowerInvariant(); install_directory = $installRoot; retained_test_files = @($priorProbeHashes.Keys) + @($profileProbe,$installationProbe); retained_failed_test_fixture = $initialRegistryLocation }
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($EvidencePath))) | Out-Null
[IO.File]::WriteAllText([IO.Path]::GetFullPath($EvidencePath), ($report | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))
$report | ConvertTo-Json -Depth 8
