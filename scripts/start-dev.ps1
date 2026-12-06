param(
    [switch]$BackendOnly,
    [ValidateRange(1,65535)][int]$Port = 4180,
    [string]$DataDirectory = '',
    [ValidateRange(1,60)][int]$StartupTimeoutSeconds = 10
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$workspace = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$foundationPath = Join-Path $workspace 'foundation'
$expectedBackendVersion = (Get-Content -LiteralPath (Join-Path $foundationPath 'package.json') -Raw | ConvertFrom-Json).version
$expectedSchema = if ($expectedBackendVersion -eq '0.5.0-alpha.1') { 5 } elseif ($expectedBackendVersion -eq '0.6.0-alpha.1') { 6 } elseif ($expectedBackendVersion -eq '0.6.0-alpha.2') { 7 } elseif ($expectedBackendVersion -eq '0.6.0-alpha.3') { 8 } elseif ($expectedBackendVersion -eq '0.6.0-alpha.4') { 9 } else { 10 }
if (-not $DataDirectory) { $DataDirectory = Join-Path $foundationPath 'data' }
$dataPath = [IO.Path]::GetFullPath($DataDirectory)
New-Item -ItemType Directory -Path $dataPath -Force | Out-Null
$databasePath = Join-Path $dataPath 'jingjing.sqlite'
if ((Test-Path -LiteralPath (Join-Path $dataPath '.restore-incomplete')) -or (Test-Path -LiteralPath ($databasePath + '.restore-incomplete'))) { throw '备份恢复尚未完成，后台未启动。请先核对恢复结果。' }
$origin = "http://127.0.0.1:$Port"
$healthy = $false
try { $state = Invoke-RestMethod -Uri "$origin/health" -TimeoutSec 2; $healthy = $state.status -eq 'ok' -and $state.service -eq 'jingjing' -and $state.schema -eq $expectedSchema -and $state.protocol_version -eq 4 -and $state.version -eq $expectedBackendVersion } catch { }
if ($healthy -and $PSBoundParameters.ContainsKey('DataDirectory')) {
    $descriptorPath = Join-Path $dataPath 'backend.process.local.json'
    if (-not (Test-Path -LiteralPath $descriptorPath)) { throw '此端口已有后台，但不属于指定的数据目录，未复用。' }
    $descriptor = Get-Content -LiteralPath $descriptorPath -Raw | ConvertFrom-Json
    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($descriptor.origin -ne $origin -or [IO.Path]::GetFullPath($descriptor.database) -ne $databasePath -or $listener.OwningProcess -notcontains $descriptor.pid) { throw '后台身份与指定的数据目录不一致，未复用。' }
}
if (-not $healthy) {
    if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw '端口已由其他服务或旧版后台占用；请先核对并关闭旧实例，未强制停止任何程序。' }
    $nodeExecutable = (Get-Command node -ErrorAction Stop).Source
    $launchId = [Guid]::NewGuid().ToString('N')
    $stdout = Join-Path $dataPath "backend-$launchId.stdout.log"
    $stderr = Join-Path $dataPath "backend-$launchId.stderr.log"
    $previousDbEnvironment = $env:JINGJING_DB
    $previousPortEnvironment = $env:JINGJING_PORT
    try {
        $env:JINGJING_DB = $databasePath
        $env:JINGJING_PORT = [string]$Port
        $process = Start-Process -FilePath $nodeExecutable -ArgumentList ('"' + (Join-Path $foundationPath 'server.mjs') + '"') -WorkingDirectory $foundationPath -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    } finally {
        $env:JINGJING_DB = $previousDbEnvironment
        $env:JINGJING_PORT = $previousPortEnvironment
    }
    try {
        $deadline = [DateTime]::UtcNow.AddSeconds($StartupTimeoutSeconds)
        do {
            Start-Sleep -Milliseconds 200
            if ($process.HasExited) { throw "后台退出，请查看 $stderr" }
            try { $state = Invoke-RestMethod -Uri "$origin/health" -TimeoutSec 1; $healthy = $state.status -eq 'ok' -and $state.service -eq 'jingjing' -and $state.schema -eq $expectedSchema -and $state.protocol_version -eq 4 -and $state.version -eq $expectedBackendVersion } catch { }
        } while (-not $healthy -and [DateTime]::UtcNow -lt $deadline)
        if (-not $healthy) { throw "后台启动未就绪，请查看 $stderr" }
        $descriptorJson = [pscustomobject]@{pid=$process.Id;started_at_utc=$process.StartTime.ToUniversalTime().ToString('o');database=$databasePath;origin=$origin;script=(Join-Path $foundationPath 'server.mjs');stdout=$stdout;stderr=$stderr} | ConvertTo-Json
        [IO.File]::WriteAllText((Join-Path $dataPath 'backend.process.local.json'), $descriptorJson, [Text.UTF8Encoding]::new($false))
    } catch {
        if (-not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
        throw
    }
}
Write-Host "鲸鲸后台已就绪：$origin"
if (-not $BackendOnly) {
    $program = Join-Path $workspace 'apps/windows/dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'
    if (-not (Test-Path -LiteralPath $program -PathType Leaf)) { throw '未找到Windows开发程序，请先构建或解压便携包。' }
    # This is the interactive app the user explicitly launches; only the backend is hidden.
    Start-Process -FilePath $program | Out-Null
}
