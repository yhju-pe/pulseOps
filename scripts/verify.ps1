# Static checks, tests and build. Real EPICS behaviour: scripts\smoke-test.ps1.
# Exit code: 0 all passed, 1 a check failed, 2 incomplete.
. "$PSScriptRoot\lib.ps1"
Set-Location $Root

if (Test-Path $VenvPython) {
    Invoke-Check 'harness' { & $VenvPython scripts\check_harness.py }
    Invoke-Check 'python lint (ruff)' { & $VenvPython -m ruff check backend tests scripts }
    Invoke-Check 'python types (mypy)' { & $VenvPython -m mypy }
    Invoke-Check 'python tests (pytest)' {
        Push-Location (Join-Path $Root 'backend')
        try { & $VenvPython -m pytest -q } finally { Pop-Location }
    }
} else {
    foreach ($name in 'harness', 'python lint (ruff)', 'python types (mypy)', 'python tests (pytest)') {
        Add-Result 'BLOCKED' $name 'backend\.venv missing. Run scripts\bootstrap.ps1'
    }
}

# Frontend checks switch on as soon as package.json defines these npm scripts.
$package = Get-Content -Raw -Encoding UTF8 package.json | ConvertFrom-Json
# Invoke-Check has a $Name parameter and PowerShell ignores case: the loop variable
# used inside the script block must be called something else.
foreach ($npmScript in 'typecheck', 'lint', 'test', 'build') {
    $label = "frontend $npmScript"
    if (-not ($package.scripts.PSObject.Properties.Name -contains $npmScript)) {
        Add-Result 'NOT_IMPLEMENTED' $label "no 'npm run $npmScript' yet (task UI-01)"
    } elseif (-not (Test-Path node_modules)) {
        Add-Result 'BLOCKED' $label 'node_modules missing. Run scripts\bootstrap.ps1'
    } else {
        Invoke-Check $label { npm run $npmScript }
    }
}

# Playwright: the probe proves only that Electron can be automated here.
if (-not (Test-Path node_modules)) {
    Add-Result 'BLOCKED' 'e2e probe' 'node_modules missing. Run scripts\bootstrap.ps1'
} else {
    Invoke-Check 'e2e probe (automation capability, not the app)' { npm run test:e2e }
}

# Application scenarios from docs/TEST-PLAN.md count only when a test title names
# them. Skip/fixme markers are rejected by the harness check, and the run above
# must pass, so a listed title is an executed test.
if (Test-Path node_modules) {
    $listed = @(npx --no-install playwright test --list)
    if ($LASTEXITCODE -ne 0) {
        Add-Result 'FAIL' 'e2e app scenarios' 'cannot list Playwright tests'
    } else {
        $titles = $listed -join "`n"
        $missing = @(1..9 | ForEach-Object { "E2E-0$_" } |
            Where-Object { -not $titles.Contains($_) })
        if ($missing.Count) {
            Add-Result 'NOT_IMPLEMENTED' 'e2e app scenarios' "$($missing -join ', ') (tasks UI-02, DB-02)"
        }
    }
} else {
    Add-Result 'BLOCKED' 'e2e app scenarios' 'node_modules missing. Run scripts\bootstrap.ps1'
}

exit (Get-Summary 'verify')
