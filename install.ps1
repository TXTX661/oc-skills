$ErrorActionPreference = 'Stop'
$repo = $PSScriptRoot
$bin = Join-Path $env:LOCALAPPDATA 'oc-skills\bin'
$launcher = Join-Path $bin 'oc-skills.cmd'
$entry = Join-Path $bin 'launch.py'
$marker = '# oc-skills launcher'

if ((Test-Path -LiteralPath $launcher) -and
    ((Get-Content -LiteralPath $launcher -TotalCount 1) -ne '@rem oc-skills launcher')) {
    throw "Existing executable was not modified: $launcher"
}
if ((Test-Path -LiteralPath $entry) -and
    ((Get-Content -LiteralPath $entry -TotalCount 1) -ne $marker)) {
    throw "Existing file was not modified: $entry"
}

$python = if (Get-Command py.exe -ErrorAction SilentlyContinue) { 'py.exe' } else { 'python.exe' }
$flags = if ($python -eq 'py.exe') { @('-3') } else { @() }
& $python @flags -c 'import sys; sys.exit(sys.version_info < (3, 12))'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 or later is required.' }
$script = Join-Path $repo 'oc_skills.py'
& $python @flags $script install
if ($LASTEXITCODE -ne 0) { throw 'Skill installation failed.' }

New-Item -ItemType Directory -Path $bin -Force | Out-Null
Set-Content -LiteralPath (Join-Path $bin 'checkout.txt') -Encoding UTF8 -Value $script
Set-Content -LiteralPath $entry -Encoding Ascii -Value @'
# oc-skills launcher
from pathlib import Path
from runpy import run_path

script = Path(__file__).with_name("checkout.txt").read_text(encoding="utf-8-sig").rstrip("\r\n")
run_path(script, run_name="__main__")
'@
$invocation = if ($flags.Count -gt 0) { 'py.exe -3' } else { 'python.exe' }
Set-Content -LiteralPath $launcher -Encoding Ascii -Value @(
    '@rem oc-skills launcher', '@echo off', "$invocation `"%~dp0launch.py`" %*"
)
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $bin) {
    [Environment]::SetEnvironmentVariable('Path', "$bin;$userPath".TrimEnd(';'), 'User')
}
if (($env:Path -split ';') -notcontains $bin) { $env:Path = "$bin;$env:Path" }
Write-Host 'Installed. Run oc-skills list from PowerShell.'
