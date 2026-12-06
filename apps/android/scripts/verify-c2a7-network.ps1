param([string]$Serial='emulator-5556')
$ErrorActionPreference='Stop'
$workspace=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$project=Join-Path $workspace 'apps/android'
$fixture=Join-Path $PSScriptRoot 'integration-network-fixture.mjs'
$credential=Join-Path $project 'evidence/private/integration-network.credentials.local.json'
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$started=Get-Date
$process=Start-Process node -ArgumentList $fixture -WorkingDirectory $workspace -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $project "evidence/0.8C2A7/fixture-$stamp.log") -RedirectStandardError (Join-Path $project "evidence/0.8C2A7/fixture-$stamp.err.log")
try {
 $deadline=(Get-Date).AddSeconds(15)
 do {Start-Sleep -Milliseconds 100;if($process.HasExited){throw 'Fixture exited'};$ready=(Test-Path -LiteralPath $credential) -and (Get-Item -LiteralPath $credential).LastWriteTime -ge $started}until($ready -or (Get-Date) -ge $deadline)
 if(-not $ready){throw 'Fixture timeout'}
 & (Join-Path $PSScriptRoot 'verify-c2a7.ps1') -Serial $Serial -Suites @('integration_contract','integration_network','integration_reopen') -CredentialFile $credential -EvidenceLabel 'offline-recovery'
} finally {
 if(-not $process.HasExited){Stop-Process -Id $process.Id}
 if(Test-Path -LiteralPath $credential){$port=([Uri](Get-Content -LiteralPath $credential -Raw|ConvertFrom-Json).url).Port;& (Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe') -s $Serial reverse --remove "tcp:$port"}
}
