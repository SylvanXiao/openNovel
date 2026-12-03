# ============================================================================
# OpenNovel 一键部署脚本（Windows PowerShell）
# 用法：
#   .\deploy.ps1            # 引导 .env + 构建启动 + 健康检查
#   .\deploy.ps1 -NoInput   # 非交互（.env 缺失时自动从 .env.example 复制）
#   .\deploy.ps1 -NoHealth  # 跳过健康检查轮询
# 首次运行若被策略拦截：Set-ExecutionPolicy -Scope Process Bypass
# ============================================================================
[CmdletBinding()]
param(
    [switch]$NoInput,
    [switch]$NoHealth
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Write-Step([string]$msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-Err([string]$msg) { Write-Host "错误：$msg" -ForegroundColor Red; exit 1 }

Write-Step "[1/6] 检查 Docker 环境"
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) { Write-Err "未找到 docker，请先安装 Docker Desktop（https://www.docker.com/products/docker-desktop/）" }
$composeOk = $false
try { docker compose version | Out-Null; $composeOk = $true } catch {}
if (-not $composeOk) {
    try { docker-compose version | Out-Null; $composeOk = $true } catch {}
}
if (-not $composeOk) { Write-Err "未找到 docker compose 插件" }
$compose = "docker compose"
docker compose version 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { $compose = "docker-compose" }

Write-Step "[2/6] 准备环境变量 .env"
if (-not (Test-Path .env)) {
    if (-not (Test-Path .env.example)) { Write-Err "缺少 .env.example，无法生成 .env" }
    Copy-Item .env.example .env
    Write-Host "    已从 .env.example 生成 .env" -ForegroundColor Yellow
    if (-not $NoInput) {
        Write-Host "    请编辑 .env 填入模型密钥（至少 OPENAI_API_KEY）后重新运行本脚本；"
        Write-Host "    或按回车继续（将使用占位值，之后可随时编辑重跑）" -ForegroundColor Yellow
        Read-Host | Out-Null
    }
} else {
    Write-Host "    已存在 .env（跳过生成）"
}

Write-Step "[3/6] 准备 Docker secrets（compose 缺文件会直接启动失败）"
New-Item -ItemType Directory -Path (Join-Path $root "secrets") -Force | Out-Null
$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    & python (Join-Path $root "scripts/gen_docker_secrets.py") --root $root
    if ($LASTEXITCODE -ne 0) { Write-Err "生成 Docker secrets 失败" }
} else {
    Write-Host "    未找到 python，改用 PowerShell 兜底生成（模型密钥请在「模型设置」页配置）" -ForegroundColor Yellow
    foreach ($name in @("openai_api_key", "deepseek_api_key", "agnes_api_key", "nvidia_api_key", "sensenova_api_key")) {
        $p = Join-Path $root "secrets/$name.txt"
        if (-not (Test-Path $p)) { [IO.File]::WriteAllText($p, "") }
    }
    $db = Join-Path $root "secrets/db_password.txt"
    if (-not (Test-Path $db) -or (Get-Item $db).Length -eq 0) {
        $bytes = New-Object byte[] 24
        [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $hex = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
        [IO.File]::WriteAllText($db, $hex)
        Write-Host "    已生成 secrets/db_password.txt（随机）" -ForegroundColor Green
    }
}

Write-Step "[4/6] 校验密钥配置"
$missing = @()
foreach ($key in @("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "AGNES_API_KEY", "GEMINI_API_KEY")) {
    $line = Select-String -Path .env -Pattern "^${key}=" -ErrorAction SilentlyContinue | Select-Object -First 1
    $val = ""
    if ($line) {
        $parts = $line.Line -split "=", 2
        if ($parts.Count -gt 1) { $val = $parts[1] }
    }
    if ([string]::IsNullOrWhiteSpace($val) -or $val -match "your-|your_|sk-your|placeholder") {
        Write-Host "    提示：${key} 未配置或仍为占位值" -ForegroundColor Yellow
        $missing += $key
    }
}
if ($missing.Count -gt 0 -and -not $NoInput) {
    Write-Host "    已检测到未配置密钥，如确有可用模型请忽略；按回车继续构建..." -ForegroundColor Yellow
    Read-Host | Out-Null
}

Write-Step "[5/6] 构建并启动服务"
Invoke-Expression "$compose up -d --build"

Write-Step "[6/6] 等待后端健康检查（最多 60 秒）"
$ok = $false
if (-not $NoHealth) {
    for ($i = 0; $i -lt 20; $i++) {
        try {
            # 用就绪检查而不是存活检查：数据库/目录不可用时 503，避免误报部署成功
            $resp = Invoke-WebRequest -Uri "http://localhost:8003/ready" -TimeoutSec 5 -UseBasicParsing
            if ($resp.StatusCode -eq 200) { $ok = $true; break }
        } catch { Start-Sleep -Seconds 3 }
    }
    if ($ok) { Write-Host "    后端健康检查通过 ✓" -ForegroundColor Green }
    else { Write-Host "    警告：60 秒内后端未就绪，请用 '$compose logs -f backend' 排查" -ForegroundColor Yellow }
}

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " 部署完成：" -ForegroundColor Green
Write-Host "   前端  http://localhost:3000"
Write-Host "   后端  http://localhost:8003（健康检查 /health，指标 /metrics）"
Write-Host " 常用命令："
Write-Host "   查看日志  $compose logs -f"
Write-Host "   停止服务  $compose down"
Write-Host "   更新部署  git pull && $compose up -d --build"
Write-Host "==========================================================" -ForegroundColor Cyan
