# Shared helpers. Keep every .ps1 file ASCII only: Windows PowerShell 5.1 reads
# files without a BOM using the system code page (CP949 on Korean Windows).

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root 'backend\.venv\Scripts\python.exe'
$env:PYTHONUTF8 = '1'

$script:Results = @()

# Status: PASS, FAIL, BLOCKED, NOT_IMPLEMENTED, WARN, INFO
function Add-Result([string]$Status, [string]$Name, [string]$Detail = '') {
    $script:Results += [pscustomobject]@{ Status = $Status; Name = $Name }
    Write-Host ("[{0}] {1}  {2}" -f $Status, $Name, $Detail)
}

# Runs a native command, shows its output and records PASS or FAIL.
function Invoke-Check([string]$Name, [scriptblock]$Command) {
    Write-Host "--- $Name"
    $global:LASTEXITCODE = $null
    try {
        & $Command | Out-Host
    } catch {
        Add-Result 'FAIL' $Name $_.Exception.Message
        return
    }
    if ($global:LASTEXITCODE -eq 0) {
        Add-Result 'PASS' $Name
    } else {
        Add-Result 'FAIL' $Name "exit code $($global:LASTEXITCODE)"
    }
}

# Prints the summary and returns the exit code:
# 0 = everything passed, 1 = a FAIL, 2 = incomplete (BLOCKED / NOT_IMPLEMENTED)
function Get-Summary([string]$Title) {
    $count = @{}
    foreach ($status in 'PASS', 'FAIL', 'BLOCKED', 'NOT_IMPLEMENTED', 'WARN') {
        $count[$status] = @($script:Results | Where-Object { $_.Status -eq $status }).Count
    }
    $code = 0
    if ($count.BLOCKED -or $count.NOT_IMPLEMENTED) { $code = 2 }
    if ($count.FAIL) { $code = 1 }
    Write-Host ("{0}: PASS={1}, FAIL={2}, BLOCKED={3}, NOT_IMPLEMENTED={4}, WARN={5} -> exit {6}" -f `
        $Title, $count.PASS, $count.FAIL, $count.BLOCKED, $count.NOT_IMPLEMENTED, $count.WARN, $code)
    return $code
}
