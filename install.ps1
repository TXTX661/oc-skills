param([switch]$Quick, [switch]$ChooseProject)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$repo = $PSScriptRoot
$base = Join-Path $env:LOCALAPPDATA 'oc-skills'
$bin = Join-Path $base 'bin'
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

function Get-EmbeddedPython {
    $arch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    $hashes = @{
        amd64 = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
        arm64 = 'e3468b4af2bec7dd6390a271f347213b1a18658b0bf33a9d2b73554a2fba536e'
    }
    if (!$hashes.ContainsKey($arch)) { throw "Unsupported CPU: $arch" }
    $version = '3.14.11'
    $name = "python-$version-embed-$($arch.ToLowerInvariant())"
    $runtime = Join-Path $base $name
    if (!(Test-Path -LiteralPath $runtime)) {
        Write-Host 'Downloading private Python runtime from python.org...'
        $temp = Join-Path $base ([guid]::NewGuid().ToString())
        New-Item -ItemType Directory -Path $temp -Force | Out-Null
        try {
            $archive = Join-Path $temp 'python.zip'
            Invoke-WebRequest -UseBasicParsing -Uri "https://www.python.org/ftp/python/$version/$name.zip" -OutFile $archive
            if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $hashes[$arch]) {
                throw 'Python archive did not pass SHA-256 verification.'
            }
            $stage = Join-Path $temp 'runtime'
            Expand-Archive -LiteralPath $archive -DestinationPath $stage
            [IO.Directory]::Move($stage, $runtime)
        } finally {
            Remove-Item -LiteralPath $temp -Recurse -Force
        }
    }
    return $name
}

$flags = @()
if ($Quick) {
    $app = Join-Path $base 'app'
    $stamp = Join-Path $app '.oc-skills-install'
    if ((Test-Path -LiteralPath $app) -and !(Test-Path -LiteralPath $stamp -PathType Leaf)) {
        throw "Existing directory was not modified: $app"
    }
    $runtime = Get-EmbeddedPython
    $python = Join-Path $base "$runtime\python.exe"
    $invocation = "`"%~dp0..\$runtime\python.exe`""
    $files = @('oc_skills.py', 'sources.lock.json', 'presets\grill-with-docs\SKILL.md')
    foreach ($file in $files) {
        if (!(Test-Path -LiteralPath (Join-Path $repo $file) -PathType Leaf)) {
            throw 'Extract the entire oc-skills ZIP before running install.cmd.'
        }
    }
    New-Item -ItemType Directory -Path $app -Force | Out-Null
    Set-Content -LiteralPath $stamp -Encoding Ascii -Value 'oc-skills'
    foreach ($file in $files) {
        $dest = Join-Path $app $file
        New-Item -ItemType Directory -Path (Split-Path -Parent $dest) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $repo $file) -Destination $dest -Force
    }
    $repo = $app
} elseif (Get-Command py.exe -ErrorAction SilentlyContinue) {
    $python = 'py.exe'
    $flags = @('-3')
    $invocation = 'py.exe -3'
} else {
    $python = 'python.exe'
    $invocation = 'python.exe'
}
& $python @flags -c 'import sys; sys.exit(sys.version_info < (3, 12))'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 or later is required.' }
$script = Join-Path $repo 'oc_skills.py'
Write-Host 'Downloading pinned skills from GitHub...'
& $python @flags $script install
if ($LASTEXITCODE -ne 0) { throw 'Skill installation failed.' }
& $python @flags $script --project $repo doctor
if ($LASTEXITCODE -ne 0) { throw 'Skill verification failed.' }

New-Item -ItemType Directory -Path $bin -Force | Out-Null
Set-Content -LiteralPath (Join-Path $bin 'checkout.txt') -Encoding UTF8 -Value $script
Set-Content -LiteralPath $entry -Encoding Ascii -Value @'
# oc-skills launcher
from pathlib import Path
from runpy import run_path

script = Path(__file__).with_name("checkout.txt").read_text(encoding="utf-8-sig").rstrip("\r\n")
run_path(script, run_name="__main__")
'@
Set-Content -LiteralPath $launcher -Encoding Ascii -Value @(
    '@rem oc-skills launcher', '@echo off', "$invocation `"%~dp0launch.py`" %*"
)
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $bin) {
    [Environment]::SetEnvironmentVariable('Path', "$bin;$userPath".TrimEnd(';'), 'User')
}
if (($env:Path -split ';') -notcontains $bin) { $env:Path = "$bin;$env:Path" }
Write-Host 'Installed. Open your project in OpenCode Desktop. Try /tdd in chat.'
Write-Host 'In a new terminal, run: oc-skills presets'

if ($ChooseProject) {
    Write-Host 'Optional: enable automatic skill selection for a project.'
    Write-Host '1 - core (2 skills)   2 - dev (5 skills)   3 - web (8 skills)'
    Write-Host 'This replaces local oc-skills selections. Dev and web can write project docs.'
    $choice = Read-Host 'Choose 1, 2 or 3, or press Enter to skip'
    if ($choice -in @('1', '2', '3')) {
        $preset = @('core', 'dev', 'web')[([int]$choice - 1)]
        Add-Type -AssemblyName System.Windows.Forms
        $picker = New-Object System.Windows.Forms.FolderBrowserDialog
        $picker.Description = "Select the project root for the $preset preset"
        $picker.ShowNewFolderButton = $false
        try {
            if ($picker.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
                & $python @flags $script --project $picker.SelectedPath preset $preset
                if ($LASTEXITCODE -ne 0) { throw 'Installed, but could not apply the preset.' }
            }
        } finally {
            $picker.Dispose()
        }
    }
}
