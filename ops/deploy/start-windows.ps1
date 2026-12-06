$ErrorActionPreference = 'Stop'
if (-not $env:JINGJING_SERVER_DATA) { throw 'Set JINGJING_SERVER_DATA to the dedicated data directory.' }
$taskCli = Join-Path (Split-Path $PSScriptRoot -Parent) 'cli.mjs'
& node $taskCli recover-dead-locks
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& node $taskCli serve
exit $LASTEXITCODE
