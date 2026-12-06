param([ValidateSet('contracts','memory','memory-base','memory-forms','chat-native','chat-network','agent','billing','large','integration','voice','voice-forms')][string]$Phase,[switch]$Install)
$ErrorActionPreference='Stop'
$projectPath=Split-Path -Parent $PSScriptRoot
$workspace=Split-Path -Parent (Split-Path -Parent $projectPath)
function Start-IsolatedFixture([string]$Name){
 $pidFile=Join-Path $projectPath "evidence/private/$Name.pid"
 if(Test-Path -LiteralPath $pidFile){$ownedId=[int](Get-Content -LiteralPath $pidFile);$owned=Get-CimInstance Win32_Process -Filter "ProcessId=$ownedId";if($owned -and $owned.CommandLine -like "*$Name-fixture.mjs*"){Stop-Process -Id $ownedId}}
 $stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
 $started=Get-Date
 $fixturePath=Join-Path $projectPath "scripts/$Name-fixture.mjs"
 $process=Start-Process -FilePath node -ArgumentList $fixturePath -WorkingDirectory $workspace -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $projectPath "evidence/private/$Name-$stamp.stdout.log") -RedirectStandardError (Join-Path $projectPath "evidence/private/$Name-$stamp.stderr.log")
 $process.Id|Set-Content -LiteralPath $pidFile
 $credential=Join-Path $projectPath "evidence/private/$Name.credentials.local.json"
 $deadline=(Get-Date).AddSeconds(15)
 do {Start-Sleep -Milliseconds 100;if($process.HasExited){throw "Fixture failed: $Name"};$ready=(Test-Path -LiteralPath $credential) -and (Get-Item -LiteralPath $credential).LastWriteTime -ge $started}until($ready -or (Get-Date) -ge $deadline)
 if(-not $ready){throw "Fixture start timed out: $Name"}
 return $credential
}
$verify=Join-Path $PSScriptRoot 'verify-voice.ps1'
switch($Phase){
 'voice' {$credential=Start-IsolatedFixture 'voice-network';& $verify -Install:$Install -Suites @('voice_contract','voice_network','voice_reopen','voice_text_reopen','voice_applied_reopen') -CredentialFile $credential -EvidenceLabel 'final-voice-base'}
 'voice-forms' {$credential=Join-Path $projectPath 'evidence/private/voice-network.credentials.local.json';& $verify -Install:$Install -Suites @('voice_forms','voice_forms_reopen') -CredentialFile $credential -EvidenceLabel 'final-voice-forms'}
 'integration' {$credential=Start-IsolatedFixture 'integration-network';& $verify -Install:$Install -Suites @('integration_contract','integration_network','integration_reopen') -CredentialFile $credential -EvidenceLabel 'final-integration'}
 'contracts' {& $verify -Install:$Install -Suites @('agent_contract','foundation','schedule','protocol','draft_contract','life_contract','billing_contract','billing_scheduler','chat_contract') -EvidenceLabel 'final-contracts'}
 'memory' {$credential=Start-IsolatedFixture 'memory-network';& $verify -Install:$Install -Suites @('memory_contract','memory_network','memory_reopen','memory_identity','memory_forms','memory_forms_reopen') -CredentialFile $credential -EvidenceLabel 'final-memory'}
 'memory-base' {$credential=Start-IsolatedFixture 'memory-network';& $verify -Install:$Install -Suites @('memory_contract','memory_network','memory_reopen','memory_identity') -CredentialFile $credential -EvidenceLabel 'final-memory-base'}
 'memory-forms' {$credential=Join-Path $projectPath 'evidence/private/memory-network.credentials.local.json';& $verify -Install:$Install -Suites @('memory_forms','memory_forms_reopen') -CredentialFile $credential -EvidenceLabel 'final-memory-forms'}
 'chat-native' {& $verify -Install:$Install -Suites @('chat_ui','chat_reopen','chat_copy') -EvidenceLabel 'final-chat-native'}
 'chat-network' {$credential=Start-IsolatedFixture 'chat-network';& $verify -Install:$Install -Suites @('chat_network','chat_network_reopen') -CredentialFile $credential -EvidenceLabel 'final-chat-network'}
 'agent' {$credential=Start-IsolatedFixture 'agent-network';& $verify -Install:$Install -Suites @('agent_network','agent_reopen','agent_navigation') -CredentialFile $credential -EvidenceLabel 'final-agent'}
 'billing' {$credential=Start-IsolatedFixture 'billing-fault';& $verify -Install:$Install -Suites @('billing_scheduler_http','billing_undo_race','billing_undo_reopen') -CredentialFile $credential -EvidenceLabel 'final-billing'}
 'large' {$credential=Start-IsolatedFixture 'large-history';$adb=Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe';& $adb -s emulator-5556 logcat -c;& $verify -Install:$Install -Suites @('draft_rich_network') -CredentialFile $credential -EvidenceLabel 'd20-final-preserved-copy';$pointer=Get-Content -LiteralPath (Join-Path $projectPath 'evidence/private/large-history-current.json') -Raw|ConvertFrom-Json;& $adb -s emulator-5556 logcat -d -s D20_PROFILE:I '*:S' | Set-Content -LiteralPath (Join-Path $pointer.dir 'final-stage-times.log')}
}
