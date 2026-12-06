param([Parameter(Mandatory=$true)][string]$AppDirectory, [Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference = 'Stop'
$packageRoot = [IO.Path]::GetFullPath($AppDirectory).TrimEnd('\')
$outputFile = [IO.Path]::GetFullPath($Destination)
if (-not (Test-Path -LiteralPath $packageRoot -PathType Container)) { throw 'Package directory is missing' }
$entries = @(Get-ChildItem -LiteralPath $packageRoot -Recurse -Force)
$lines = [Collections.Generic.List[string]]::new()
$lines.Add('; Compile-time list of application-owned files. Never recursively remove the installation directory.')
function Escape-Nsis([string]$Value) {
    if ($Value -match '[\r\n]' -or $Value.Contains('"')) { throw 'Unsupported package filename' }
    return $Value.Replace('$','$$')
}
foreach ($entry in $entries) {
    $absolute = [IO.Path]::GetFullPath($entry.FullName)
    if (-not $absolute.StartsWith($packageRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Package entry escaped its root' }
    if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Links are not allowed in the application package' }
}
$fileIndex = 0
foreach ($entry in @($entries | Where-Object { -not $_.PSIsContainer } | Sort-Object FullName)) {
    $relative = Escape-Nsis $entry.FullName.Substring($packageRoot.Length + 1)
    $fileIndex++
    $doneLabel = 'owned_file_' + $fileIndex + '_done'
    $lines.Add('IfFileExists "$INSTDIR\' + $relative + '" 0 ' + $doneLabel)
    $lines.Add('ClearErrors')
    $lines.Add('Delete "$INSTDIR\' + $relative + '"')
    $lines.Add('IfErrors uninstall_files_failed')
    $lines.Add($doneLabel + ':')
}
foreach ($entry in @($entries | Where-Object PSIsContainer | Sort-Object { $_.FullName.Length } -Descending)) {
    $relative = Escape-Nsis $entry.FullName.Substring($packageRoot.Length + 1)
    $lines.Add('RMDir "$INSTDIR\' + $relative + '"')
}
[IO.File]::WriteAllLines($outputFile, $lines, [Text.UTF8Encoding]::new($false))
