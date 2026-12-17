[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$InstallRoot,
 [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedWrapperSha256)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath($InstallRoot)
$required = @('PhrexIntelligence.exe','PhrexIntelligence.xml','runtime\Scripts\python.exe','app\service_entry.py','app\bot.py','app\runtime_paths.py','app\service_config.py','app\runtime_lock.py','app\runtime_launcher.py')
# Cloud modules are imported by the current service release even while cloud is disabled.
$cloudRequired = @(
 'app\standalone_client_cloud_registration.py',
 'app\standalone_client_cloud_config.py',
 'app\standalone_client_cloud_preflight.py',
 'app\standalone_client_cloud_rotation.py',
 'app\standalone_client_cloud_lifecycle.py',
 'app\standalone_client_cloud_transport.py',
 'app\standalone_client_cloud_job.py',
 'app\standalone_client_cloud_policy.py',
 'app\standalone_client_cloud_credentials.py',
 'app\standalone_cloud_verification.py',
 'app\standalone_cloud_authorization.py',
 'app\cloud_diagnostic_worker.py',
 'app\gateway_auth.py',
 'app\gateway_http.py',
 'app\gateway_protocol.py',
 'app\gateway_audit.py',
 'app\standalone_commands.py',
 'app\standalone_capabilities.py',
 'app\standalone_dispatch.py',
 'app\standalone_identity.py',
 'app\standalone_credentials.py',
 'app\adaptive_routing.py',
 'app\cloud_provider.py',
 'app\gemini_provider.py',
 'app\openrouter_provider.py',
 'app\cerebras_provider.py',
 'app\groq_registry.py',
 'app\groq_selection.py',
 'app\model_quota.py',
 'app\cloud_quota.py',
 'app\prompt_screening.py',
 'app\token_usage.py',
 'app\adaptive_metrics.py',
 'app\historical_metrics.py',
 'app\response_attribution.py',
 'app\neural_engine.py',
 'app\command_reference.py',
 'app\circuit_presentation.py'
)
$required = @($required + $cloudRequired | Select-Object -Unique)
$files = @($required | ForEach-Object { [pscustomobject]@{ RelativePath = $_; Exists = (Test-Path -LiteralPath (Join-Path $root $_) -PathType Leaf) } })
$wrapper = Join-Path $root 'PhrexIntelligence.exe'
$hashMatches = $false
if (Test-Path -LiteralPath $wrapper -PathType Leaf) {
 $hashMatches = ((Get-FileHash -LiteralPath $wrapper -Algorithm SHA256).Hash -ieq $ExpectedWrapperSha256)
}
$service = Get-Service -Name 'PhrexIntelligence' -ErrorAction SilentlyContinue
$task = Get-ScheduledTask -TaskName 'CodePhrex - Phrex AI' -TaskPath '\' -ErrorAction SilentlyContinue
[pscustomobject]@{
 InstallRoot = $root
 RequiredFiles = $files
 WrapperHashMatches = $hashMatches
 ServiceState = $(if ($service) { [string]$service.Status } else { 'Not found or inaccessible' })
 ScheduledTaskState = $(if ($task) { [string]$task.State } else { 'Not found or inaccessible' })
 RequiredFilesPresent = (@($files | Where-Object { -not $_.Exists }).Count -eq 0)
 CloudRequiredFilesPresent = (@($files | Where-Object { ($cloudRequired -contains $_.RelativePath) -and (-not $_.Exists) }).Count -eq 0)
 CloudInferenceVerified = $false
 InstallationAuthorized = $false
 PendingChecks = @('Independent wrapper provenance and trusted digest acquisition','Service identity and ACLs','Runtime compatibility','Credential provisioning','Exclusive activation','Recovery and rollback validation')
} | ConvertTo-Json -Depth 5
