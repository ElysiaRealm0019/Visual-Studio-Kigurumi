#Requires -Version 5.1
[CmdletBinding()]
param(
    [switch]$Unpacked,
    [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed (exit $LASTEXITCODE)" }
}

if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem) {
    throw 'Run this script on Windows x64.'
}

Push-Location $PSScriptRoot
try {
    Invoke-Checked 'node.exe' @('-e', "const [major,minor]=process.versions.node.split('.').map(Number); if(process.arch!=='x64'||major<22||(major===22&&minor<12)) throw Error('Node.js x64 22.12+ required')")
    $stage = 'build\win64'
    $python = "$stage\venv\Scripts\python.exe"
    $builder = '.\node_modules\.bin\electron-builder.cmd'
    New-Item -Path $stage -ItemType Directory -Force | Out-Null

    if (-not $SkipInstall) {
        if (-not (Test-Path $python)) {
            Invoke-Checked 'uv' @('venv', '--python', '3.12', "$stage\venv")
        }
        Invoke-Checked 'uv' @('pip', 'install', '--python', $python, '-r', '..\backend\pyproject.toml', 'pyinstaller==6.22.3')
        Invoke-Checked 'npm.cmd' @('--prefix', '..\frontend', 'ci')
        Invoke-Checked 'npm.cmd' @('ci')
    }
    if (-not (Test-Path $python) -or -not (Test-Path $builder)) {
        throw 'Missing build dependencies. Run without -SkipInstall.'
    }
    Invoke-Checked $python @('-c', "import platform,sys; sys.exit(0 if platform.machine().lower() in ('amd64','x86_64') and sys.maxsize > 2**32 else 'Python x64 required')")
    if (-not (Test-Path 'node_modules\electron\dist\electron.exe')) {
        $env:ELECTRON_MIRROR = 'https://npmmirror.com/mirrors/electron/'
        Invoke-Checked 'node.exe' @('node_modules\electron\install.js')
    }
    Invoke-Checked 'npm.cmd' @('--prefix', '..\frontend', 'run', 'build')
    Invoke-Checked $python @('-c', "from PIL import Image; Image.open('../frontend/public/logo.png').convert('RGBA').resize((256,256), Image.Resampling.LANCZOS).save('build/win64/icon.ico')")

    # Keep stdin/stdout for Electron's private startup handshake. Electron hides the console.
    $fixtures = Join-Path (Resolve-Path '..\backend').Path 'app\static\fixtures\kigurumi-candidate-[1-4].webp'
    Invoke-Checked $python @(
        '-m', 'PyInstaller', '--clean', '--noconfirm', '--onedir', '--console',
        '--name', 'vsk-service', '--paths', '..\backend',
        '--add-data', "${fixtures}:app/static/fixtures", '--collect-submodules', 'uvicorn',
        '--distpath', "$stage\dist", '--workpath', "$stage\work", '--specpath', $stage, 'service.py'
    )
    $builderArgs = @('--config', 'win64.cjs', '--win', '--x64', '--publish', 'never')
    if ($Unpacked) { $builderArgs += '--dir' }
    Invoke-Checked $builder $builderArgs
    Write-Host "Windows x64 output: $PSScriptRoot\release"
} finally {
    Pop-Location
}
