# Real processes, real Channel Access, local test servers only.
# Exit code: 0 all passed, 1 a check failed, 2 incomplete.
. "$PSScriptRoot\lib.ps1"

if (-not (Test-Path $VenvPython)) {
    Add-Result 'BLOCKED' 'smoke test' 'backend\.venv missing. Run scripts\bootstrap.ps1'
    exit (Get-Summary 'smoke')
}
$global:LASTEXITCODE = $null
& $VenvPython (Join-Path $Root 'tests\smoke\smoke_test.py')
if ($null -eq $global:LASTEXITCODE) {
    Add-Result 'FAIL' 'smoke test' 'python did not start'
    exit 1
}
exit $global:LASTEXITCODE
