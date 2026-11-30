# Installs project-local dependencies only. Never installs or switches anything
# globally (no "nvm use", no "npm install -g", no system pip install).
. "$PSScriptRoot\lib.ps1"

function Test-PythonVersion([string]$Exe, [string[]]$Prefix) {
    if (-not (Get-Command $Exe -ErrorAction SilentlyContinue)) { return $false }
    & $Exe @Prefix -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    return $LASTEXITCODE -eq 0
}

if (-not (Test-Path $VenvPython)) {
    $venv = Join-Path $Root 'backend\.venv'
    if (Test-PythonVersion 'py' @('-3')) {
        Invoke-Check 'create venv' { py -3 -m venv $venv }
    } elseif (Test-PythonVersion 'python' @()) {
        Invoke-Check 'create venv' { python -m venv $venv }
    } else {
        Add-Result 'BLOCKED' 'create venv' 'Python 3.11 or newer not found'
    }
}

if (Test-Path $VenvPython) {
    $requirements = Join-Path $Root 'backend\requirements-dev.txt'
    Invoke-Check 'python dependencies' {
        & $VenvPython -m pip install --disable-pip-version-check -q -r $requirements
    }
}

$package = Get-Content -Raw -Encoding UTF8 (Join-Path $Root 'package.json') | ConvertFrom-Json
if ($package.dependencies -or $package.devDependencies) {
    Push-Location $Root
    if (Test-Path (Join-Path $Root 'package-lock.json')) {
        Invoke-Check 'node dependencies' { npm ci }
    } else {
        Invoke-Check 'node dependencies' { npm install }
    }
    # Electron downloads its binary separately (into node_modules, cached per user).
    if (Test-Path node_modules\electron) {
        Invoke-Check 'electron binary' { npx --no-install install-electron }
    }
    Pop-Location
} else {
    Add-Result 'INFO' 'node dependencies' 'package.json has none'
}

# Unlike verify, setup succeeds when everything that is declared was installed.
$failed = @($script:Results | Where-Object { $_.Status -in 'FAIL', 'BLOCKED' }).Count
if ($failed) {
    Write-Host "bootstrap: $failed step(s) failed or blocked -> exit 1"
    exit 1
}
Write-Host 'bootstrap: everything that exists is installed -> exit 0'
exit 0
