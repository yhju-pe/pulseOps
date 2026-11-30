# Starts local test targets, the soft IOC and a PV subscriber. Ctrl+C stops all.
#   -Config <file>     targets file (default: local test targets)
#   -NoTargetServer    run tests\support\target_server.py yourself in another window
#   -Seconds <n>       stop automatically (used to check this script itself)
param(
    [string]$Config = '',
    [switch]$NoTargetServer,
    [int]$Seconds = 0
)
. "$PSScriptRoot\lib.ps1"

if (-not (Test-Path $VenvPython)) {
    Add-Result 'BLOCKED' 'dev' 'backend\.venv missing. Run scripts\bootstrap.ps1'
    exit 2
}
if (-not $Config) { $Config = Join-Path $Root 'tests\support\dev-targets.json' }
if (-not (Test-Path $Config)) {
    Add-Result 'FAIL' 'dev' "config not found: $Config"
    exit 1
}
$Config = (Resolve-Path $Config).Path
if (Get-NetUDPEndpoint -LocalPort 5064 -ErrorAction SilentlyContinue) {
    Add-Result 'BLOCKED' 'dev' 'UDP 5064 is in use: another IOC is probably running'
    exit 2
}

$logs = Join-Path $Root '.logs'
New-Item -ItemType Directory -Force $logs | Out-Null
$backend = Join-Path $Root 'backend'
$processes = @()
$code = 0

function Start-Python([string[]]$Arguments, [hashtable]$Options = @{}) {
    Start-Process -FilePath $VenvPython -ArgumentList $Arguments -WorkingDirectory $backend `
        -NoNewWindow -PassThru @Options
}

try {
    if (-not $NoTargetServer) {
        $script = Join-Path $Root 'tests\support\target_server.py'
        $targets = Start-Python @("`"$script`"")
        $processes += $targets
    }
    $ioc = Start-Python @('-m', 'pulseops.ioc', '--config', "`"$Config`"") `
        @{ RedirectStandardError = (Join-Path $logs 'ioc.log') }
    $processes += $ioc
    Start-Sleep -Seconds 2
    $dead = @($processes | Where-Object { $_.HasExited })
    if ($dead.Count) {
        Add-Result 'FAIL' 'dev' 'a process exited during startup. See .logs\ioc.log'
        Get-Content -Encoding UTF8 -Tail 15 (Join-Path $logs 'ioc.log') | Out-Host
        $code = 1
    } else {
        Write-Host 'IOC log: .logs\ioc.log   Electron: NOT_IMPLEMENTED (task UI-01)'
        $subscriber = Start-Python @('-m', 'pulseops.subscriber')
        $processes += $subscriber
        $clock = [System.Diagnostics.Stopwatch]::StartNew()
        while ($Seconds -le 0 -or $clock.Elapsed.TotalSeconds -lt $Seconds) {
            $dead = @($processes | Where-Object { $_.HasExited })
            if ($dead.Count) {
                Add-Result 'FAIL' 'dev' 'a process exited unexpectedly. See .logs\ioc.log'
                $code = 1
                break
            }
            Start-Sleep -Milliseconds 500
        }
    }
} finally {
    # The venv launcher takes its child interpreter down with it.
    foreach ($process in $processes) {
        if (-not $process.HasExited) {
            Stop-Process -Id $process.Id -Force -Confirm:$false -ErrorAction SilentlyContinue
        }
    }
}
exit $code
