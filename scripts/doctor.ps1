# Read-only environment check. Changes nothing on this machine.
. "$PSScriptRoot\lib.ps1"

Add-Result 'INFO' 'powershell' $PSVersionTable.PSVersion.ToString()

# Reports PASS only when the tool actually ran.
function Test-Tool([string]$Tool) {
    if (-not (Get-Command $Tool -ErrorAction SilentlyContinue)) {
        Add-Result 'FAIL' $Tool 'not found'
        return
    }
    $global:LASTEXITCODE = $null
    $version = & $Tool --version
    if ($global:LASTEXITCODE -eq 0) {
        Add-Result 'PASS' $Tool "$version"
    } else {
        Add-Result 'FAIL' $Tool "--version failed"
    }
}
Test-Tool 'git'

# electron-vite and vite require Node ^20.19.0 or >=22.12.0; the project uses 22+.
if (Get-Command node -ErrorAction SilentlyContinue) {
    $node = (node --version).TrimStart('v')
    if ([version]$node -ge [version]'22.12.0') {
        Add-Result 'PASS' 'node' $node
    } else {
        Add-Result 'FAIL' 'node' "$node, need >= 22.12.0. This script never switches versions."
    }
} else {
    Add-Result 'FAIL' 'node' 'not found'
}
Test-Tool 'npm'
if (Get-Command nvm -ErrorAction SilentlyContinue) {
    Add-Result 'INFO' 'nvm' 'installed. "nvm use" changes Node for the whole PC; do not run it from this project.'
}
$npmrc = Join-Path $env:USERPROFILE '.npmrc'
if ((Test-Path $npmrc) -and (Select-String -Path $npmrc -Pattern '^\s*python\s*=.*2\.7' -Quiet)) {
    Add-Result 'WARN' 'user .npmrc' 'points node-gyp at Python 2.7 (left unchanged; avoid native modules)'
}

if (Test-Path $VenvPython) {
    $global:LASTEXITCODE = $null
    $python = & $VenvPython -c "import platform; print(platform.python_version())"
    if ($global:LASTEXITCODE -eq 0 -and [version]$python -ge [version]'3.11') {
        Add-Result 'PASS' 'venv python' $python
    } else {
        Add-Result 'FAIL' 'venv python' "$python, need >= 3.11"
    }
    $global:LASTEXITCODE = $null
    $detail = & $VenvPython (Join-Path $PSScriptRoot 'check_deps.py')
    if ($LASTEXITCODE -eq 0) {
        Add-Result 'PASS' 'python dependencies' $detail
    } else {
        Add-Result 'FAIL' 'python dependencies' "$detail. Run scripts\bootstrap.ps1"
    }
    $global:LASTEXITCODE = $null
    & $VenvPython -c "import caproto.asyncio.server, caproto.threading.client, numpy"
    if ($LASTEXITCODE -eq 0) {
        Add-Result 'PASS' 'caproto import' 'server and client (real communication: smoke test)'
    } else {
        Add-Result 'FAIL' 'caproto import' 'cannot import caproto/numpy'
    }
} else {
    Add-Result 'BLOCKED' 'venv python' 'backend\.venv missing. Run scripts\bootstrap.ps1'
}

$used = Get-NetUDPEndpoint -LocalPort 5064 -ErrorAction SilentlyContinue
if ($used) {
    Add-Result 'WARN' 'CA port 5064' "in use by process $(@($used.OwningProcess | Sort-Object -Unique) -join ', ')"
} else {
    Add-Result 'PASS' 'CA port 5064' 'free'
}

if (Get-Command caget -ErrorAction SilentlyContinue) {
    Add-Result 'INFO' 'EPICS Base' 'caget found'
} else {
    Add-Result 'INFO' 'EPICS Base' 'not installed (optional: the soft IOC is caproto)'
}

$package = Get-Content -Raw -Encoding UTF8 (Join-Path $Root 'package.json') | ConvertFrom-Json
foreach ($dependency in $package.devDependencies.PSObject.Properties) {
    $manifest = Join-Path $Root "node_modules\$($dependency.Name)\package.json"
    if (-not (Test-Path $manifest)) {
        Add-Result 'FAIL' $dependency.Name 'not installed. Run scripts\bootstrap.ps1'
        continue
    }
    $found = (Get-Content -Raw -Encoding UTF8 $manifest | ConvertFrom-Json).version
    if ($found -eq $dependency.Value) {
        Add-Result 'PASS' $dependency.Name $found
    } else {
        Add-Result 'FAIL' $dependency.Name "$found, want $($dependency.Value)"
    }
}
if (Test-Path (Join-Path $Root 'node_modules\electron\dist\electron.exe')) {
    Add-Result 'PASS' 'electron binary' 'present'
} else {
    Add-Result 'FAIL' 'electron binary' 'missing. Run scripts\bootstrap.ps1'
}
if (-not (Test-Path (Join-Path $Root 'src\main'))) {
    Add-Result 'NOT_IMPLEMENTED' 'electron app' 'only the automation probe exists (task UI-01)'
}

exit (Get-Summary 'doctor')
