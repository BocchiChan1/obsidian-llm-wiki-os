<#
.SYNOPSIS
    Obsidian LLM-Wiki OS -- One-Click Windows Bootstrap & Polyglot Toolchain Verifier.
.DESCRIPTION
    Checks Python 3.11+, Rust/Cargo, Go 1.22+, Node.js, and Ollama on Windows,
    optionally builds vault-rs.exe (external %TEMP% target dir) and vault-hub.exe,
    and installs user-level shims into %LOCALAPPDATA%\VaultCli\bin.
.PARAMETER VaultRoot
    Path to your Obsidian vault root (defaults to four levels above this script or $env:VAULT_ROOT).
.PARAMETER BuildNative
    Compile Rust (vault-rs.exe) and Go (vault-hub.exe) into 914.data\_runtime\.
.PARAMETER InstallShims
    Create lightweight CLI shims in %LOCALAPPDATA%\VaultCli\bin and append to User PATH.
#>
[CmdletBinding()]
param(
    [string]$VaultRoot = "",
    [switch]$BuildNative,
    [switch]$InstallShims
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($VaultRoot)) {
    if (-not [string]::IsNullOrWhiteSpace($env:OBSIDIAN_VAULT_ROOT)) {
        $VaultRoot = $env:OBSIDIAN_VAULT_ROOT
    } elseif (-not [string]::IsNullOrWhiteSpace($env:VAULT_ROOT)) {
        $VaultRoot = $env:VAULT_ROOT
    } else {
        $VaultRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..")).Path
    }
}

$env:VAULT_ROOT = $VaultRoot
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"

Write-Host "=== Obsidian LLM-Wiki OS :: Windows Bootstrap ===" -ForegroundColor Cyan
Write-Host "VAULT_ROOT : $VaultRoot"

function Test-Tool {
    param([string]$Name, [string]$Cmd, [string[]]$Args)
    $found = Get-Command $Cmd -ErrorAction SilentlyContinue
    if (-not $found) {
        Write-Host ("[MISSING] {0,-10} : not found in PATH" -f $Name) -ForegroundColor Yellow
        return $false
    }
    try {
        $ver = (& $Cmd @Args 2>&1 | Select-Object -First 1)
        Write-Host ("[OK]      {0,-10} : {1}" -f $Name, $ver) -ForegroundColor Green
        return $true
    } catch {
        Write-Host ("[WARN]    {0,-10} : found at {1} (version probe failed)" -f $Name, $found.Source) -ForegroundColor Yellow
        return $true
    }
}

$hasPy     = Test-Tool "Python"  "python" @("--version")
$hasCargo  = Test-Tool "Rust"    "cargo"  @("--version")
$hasGo     = Test-Tool "Go"      "go"     @("version")
$hasNode   = Test-Tool "Node.js" "node"   @("--version")
$hasOllama = Test-Tool "Ollama"  "ollama" @("--version")

if ($BuildNative) {
    $rsDir = Join-Path $VaultRoot "900.maintenance\910.codey\912.vein\912-002.rs"
    $goDir = Join-Path $VaultRoot "900.maintenance\910.codey\912.vein\912-003.go"
    $rtRs  = Join-Path $VaultRoot "900.maintenance\910.codey\914.data\_runtime\vault-rs"
    $rtGo  = Join-Path $VaultRoot "900.maintenance\910.codey\914.data\_runtime\vault-go"

    if ($hasCargo -and (Test-Path (Join-Path $rsDir "Cargo.toml"))) {
        $rsTarget = Join-Path $env:TEMP "pub-vault-rs-target"
        Write-Host "`n[BUILD] Rust vault-rs (external target: $rsTarget)..." -ForegroundColor Cyan
        & cargo build --release --manifest-path (Join-Path $rsDir "Cargo.toml") --target-dir $rsTarget -p vault-cli
        if ($LASTEXITCODE -ne 0) { throw "Rust build failed (exit $LASTEXITCODE)" }
        New-Item -ItemType Directory -Force -Path $rtRs | Out-Null
        Copy-Item -Force (Join-Path $rsTarget "release\vault-rs.exe") (Join-Path $rtRs "vault-rs.exe")
        Write-Host "[OK] Deployed $rtRs\vault-rs.exe" -ForegroundColor Green
    }

    if ($hasGo -and (Test-Path (Join-Path $goDir "go.mod"))) {
        Write-Host "`n[BUILD] Go vault-hub.exe (CGO_ENABLED=0)..." -ForegroundColor Cyan
        New-Item -ItemType Directory -Force -Path $rtGo | Out-Null
        Push-Location $goDir
        try {
            $env:CGO_ENABLED = "0"
            & go build -ldflags="-s -w" -o (Join-Path $rtGo "vault-hub.exe") .
            if ($LASTEXITCODE -ne 0) { throw "Go build failed (exit $LASTEXITCODE)" }
        } finally {
            Pop-Location
        }
        Write-Host "[OK] Deployed $rtGo\vault-hub.exe" -ForegroundColor Green
    }
}

if ($InstallShims) {
    $shimDir = Join-Path $env:LOCALAPPDATA "VaultCli\bin"
    New-Item -ItemType Directory -Force -Path $shimDir | Out-Null
    $batDir = Join-Path $VaultRoot "900.maintenance\910.codey\913.shell\913-001.bat"
    $shimMap = @{
        "tcheck.bat"      = (Join-Path $batDir ",.bat.cli.tcheck.bat")
        "token-tools.bat" = (Join-Path $batDir ",.bat.cli.token-tools.bat")
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    foreach ($kv in $shimMap.GetEnumerator()) {
        $body = "@echo off`r`n@chcp 65001 >nul`r`nset `"VAULT_ROOT=$VaultRoot`"`r`ncall `"$($kv.Value)`" %*`r`n"
        [System.IO.File]::WriteAllText((Join-Path $shimDir $kv.Key), $body, $utf8NoBom)
    }

    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($userPath -notlike "*$shimDir*") {
        $newPath = if ([string]::IsNullOrWhiteSpace($userPath)) { $shimDir } else { "$userPath;$shimDir" }
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
        Write-Host "[OK] Added $shimDir to User PATH (restart shell to activate)." -ForegroundColor Green
    } else {
        Write-Host "[OK] Shims installed in $shimDir (already in User PATH)." -ForegroundColor Green
    }
}

Write-Host "`nBootstrap check complete." -ForegroundColor Cyan
