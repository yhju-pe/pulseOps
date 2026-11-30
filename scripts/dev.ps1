# Starts local test targets and the app in development mode. Ctrl+C stops all.
#   -NoUi              no Electron: soft IOC + PV subscriber in this console
#   -Config <file>     targets for the first start (default: local test targets)
#   -NoTargetServer    run tests\support\target_server.py yourself in another window
#   -Seconds <n>       stop automatically (used to check this script itself)
param(
    [switch]$NoUi,
    [string]$Config = '',
    [switch]$NoTargetServer,
    [int]$Seconds = 0
)
. "$PSScriptRoot\lib.ps1"

if (-not (Test-Path $VenvPython)) {
    Add-Result 'BLOCKED' 'dev' 'backend\.venv missing. Run scripts\bootstrap.ps1'
    exit 2
}
if (-not $NoUi -and -not (Test-Path (Join-Path $Root 'node_modules\electron-vite'))) {
    Add-Result 'BLOCKED' 'dev' 'node_modules missing. Run scripts\bootstrap.ps1'
    exit 2
}
if (-not $Config) { $Config = Join-Path $Root 'tests\support\dev-targets.json' }
if (-not (Test-Path $Config)) {
    Add-Result 'FAIL' 'dev' "config not found: $Config"
    exit 1
}
$Config = (Resolve-Path $Config).Path
if (Get-NetUDPEndpoint -LocalPort 5064 -ErrorAction SilentlyContinue) {
    Add-Result 'BLOCKED' 'dev' 'UDP 5064 is in use: another IOC or PulseOps is running'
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
        $processes += Start-Python @("`"$script`"")
    }
    if ($NoUi) {
        $processes += Start-Python @('-m', 'pulseops.ioc', '--config', "`"$Config`"") `
            @{ RedirectStandardError = (Join-Path $logs 'ioc.log') }
        Start-Sleep -Seconds 2
        $processes += Start-Python @('-m', 'pulseops.subscriber')
        Write-Host 'IOC log: .logs\ioc.log'
    } else {
        # Development data is kept apart from the data of a normal start.
        $env:PULSEOPS_USER_DATA = Join-Path $logs 'dev-user-data'
        $env:PULSEOPS_DB = Join-Path $logs 'dev.sqlite3'
        $env:PULSEOPS_SEED = $Config
        $cli = Join-Path $Root 'node_modules\electron-vite\bin\electron-vite.js'
        $processes += Start-Process -FilePath 'node' -ArgumentList "`"$cli`"", 'dev' `
            -WorkingDirectory $Root -NoNewWindow -PassThru
        Write-Host 'App data and process logs: .logs\dev-user-data, database: .logs\dev.sqlite3'
    }
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    while ($Seconds -le 0 -or $clock.Elapsed.TotalSeconds -lt $Seconds) {
        $dead = @($processes | Where-Object { $_.HasExited })
        if ($dead.Count) {
            # Closing the app window ends the session normally.
            $app = $processes[-1]
            if ($NoUi -or -not $app.HasExited) {
                Add-Result 'FAIL' 'dev' 'a process exited unexpectedly. See .logs'
                $code = 1
            }
            break
        }
        Start-Sleep -Milliseconds 500
    }
} finally {
    # /T also ends the processes started by a child (Electron, Python interpreter).
    foreach ($process in $processes) {
        if (-not $process.HasExited) {
            & taskkill /F /T /PID $process.Id | Out-Null
        }
    }
}
exit $code
