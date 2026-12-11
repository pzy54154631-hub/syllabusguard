<#
.SYNOPSIS
  学脉 · SyllabusGuard 国内专门版 Windows 一键启动脚本（CPU-only，默认端口 8002）
.EXAMPLE
  .\start_cn.ps1
  .\start_cn.ps1 -Port 8002 -DbPath ".\data\cn_study.sqlite3"
#>
param(
  [int]$Port = 8002,
  [string]$BindHost = "127.0.0.1",
  [string]$DbPath = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$env:CUDA_VISIBLE_DEVICES = ""
$env:OMP_NUM_THREADS = "2"
$env:OPENBLAS_NUM_THREADS = "2"
$env:SYLLABUSGUARD_EDITION = "cn"
$env:PYTHONPATH = Join-Path $RepoRoot "src"

if ($DbPath -ne "") {
  $env:SYLLABUSGUARD_DB_PATH = $DbPath
} elseif (-not $env:SYLLABUSGUARD_DB_PATH) {
  $dataDir = Join-Path $RepoRoot "data"
  New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
  $env:SYLLABUSGUARD_DB_PATH = Join-Path $dataDir "workspaces_cn.sqlite3"
}

$py = if (Test-Path (Join-Path (Split-Path $RepoRoot -Parent) ".venv\Scripts\python.exe")) {
  Join-Path (Split-Path $RepoRoot -Parent) ".venv\Scripts\python.exe"
} elseif (Test-Path (Join-Path $RepoRoot ".venv\Scripts\python.exe")) {
  Join-Path $RepoRoot ".venv\Scripts\python.exe"
} else {
  "python"
}

Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host " 学脉 · SyllabusGuard 国内专门版 (CN Edition)" -ForegroundColor Cyan
Write-Host " 访问地址: http://${BindHost}:${Port}/" -ForegroundColor Green
Write-Host " 数据文件: $($env:SYLLABUSGUARD_DB_PATH)" -ForegroundColor Yellow
Write-Host "=======================================================" -ForegroundColor Cyan

& $py -m uvicorn syllabusguard.api:app --host $BindHost --port $Port
