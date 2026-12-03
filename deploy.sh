#!/usr/bin/env bash
# ============================================================================
# OpenNovel 一键部署脚本（Linux / macOS / Git Bash）
# 用法：
#   ./deploy.sh            # 引导 .env + 构建启动 + 健康检查
#   ./deploy.sh --no-input # 非交互（.env 缺失时自动从 .env.example 复制）
#   ./deploy.sh --no-health# 跳过健康检查轮询
# ============================================================================
set -euo pipefail

cd "$(dirname "$0")"

NO_INPUT=0
NO_HEALTH=0
for arg in "$@"; do
  case "$arg" in
    --no-input) NO_INPUT=1 ;;
    --no-health) NO_HEALTH=1 ;;
    *) echo "未知参数: $arg（支持 --no-input / --no-health）"; exit 1 ;;
  esac
done

echo "==> [1/6] 检查 Docker 环境"
if ! command -v docker >/dev/null 2>&1; then
  echo "错误：未找到 docker，请先安装 Docker（https://docs.docker.com/get-docker/）"
  exit 1
fi
if docker compose version >/dev/null 2>&1; then
  COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE="docker-compose"
else
  echo "错误：未找到 docker compose 插件"
  exit 1
fi
echo "    docker: $(docker --version | head -1)"
echo "    compose: $($COMPOSE version | head -1)"

echo "==> [2/6] 准备环境变量 .env"
if [ ! -f .env ]; then
  if [ -f .env.example ]; then
    cp .env.example .env
    echo "    已从 .env.example 生成 .env"
    if [ "$NO_INPUT" -eq 0 ]; then
      echo "    请编辑 .env 填入模型密钥（至少 OPENAI_API_KEY）后重新运行本脚本；"
      echo "    或输入任意键继续（将使用 .env.example 占位值，之后可随时编辑重跑）"
      read -r -n 1 -s || true
      echo ""
    fi
  else
    echo "错误：缺少 .env.example，无法生成 .env"
    exit 1
  fi
else
  echo "    已存在 .env（跳过生成）"
fi

echo "==> [3/6] 准备 Docker secrets（compose 缺文件会直接启动失败）"
mkdir -p secrets
if command -v python3 >/dev/null 2>&1; then
  python3 scripts/gen_docker_secrets.py
elif command -v python >/dev/null 2>&1; then
  python scripts/gen_docker_secrets.py
else
  echo "    未找到 python，改用 shell 兜底生成（模型密钥请在「模型设置」页配置）"
  for f in openai_api_key deepseek_api_key agnes_api_key nvidia_api_key sensenova_api_key; do
    [ -f "secrets/$f.txt" ] || : > "secrets/$f.txt"
  done
  if [ ! -s secrets/db_password.txt ]; then
    if command -v openssl >/dev/null 2>&1; then
      openssl rand -hex 24 > secrets/db_password.txt
    else
      head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n' > secrets/db_password.txt
    fi
    chmod 600 secrets/db_password.txt 2>/dev/null || true
    echo "    已生成 secrets/db_password.txt（随机）"
  fi
fi

echo "==> [4/6] 校验密钥配置"
MISSING=0
for KEY in OPENAI_API_KEY DEEPSEEK_API_KEY AGNES_API_KEY GEMINI_API_KEY; do
  VAL=$(grep -E "^${KEY}=" .env | head -1 | cut -d= -f2- || true)
  if [ -z "$VAL" ] || echo "$VAL" | grep -qE "your-|your_|sk-your|placeholder"; then
    echo "    提示：${KEY} 未配置或仍为占位值（可通过该 key 之外的模型路由继续使用）"
    MISSING=1
  fi
done
if [ "$MISSING" -eq 1 ] && [ "$NO_INPUT" -eq 0 ]; then
  echo "    已检测到未配置的密钥，如确有可用模型请忽略；按任意键继续构建..."
  read -r -n 1 -s || true
  echo ""
fi

echo "==> [5/6] 构建并启动服务"
$COMPOSE up -d --build

if [ "$NO_HEALTH" -eq 1 ]; then
  echo "==> [6/6] 已跳过健康检查"
else
  echo "==> [6/6] 等待后端健康检查（最多 60 秒）"
  OK=0
  for i in $(seq 1 20); do
    if curl -s -m 3 -f http://localhost:8003/ready >/dev/null 2>&1; then
      OK=1
      break
    fi
    sleep 3
  done
  if [ "$OK" -eq 1 ]; then
    echo "    后端健康检查通过 ✓"
  else
    echo "    警告：60 秒内后端未就绪，请用 '${COMPOSE} logs -f backend' 排查"
  fi
fi

echo ""
echo "=========================================================="
echo " 部署完成："
echo "   前端  http://localhost:3000"
echo "   后端  http://localhost:8003（健康检查 /health，指标 /metrics）"
echo " 常用命令："
echo "   查看日志  $COMPOSE logs -f"
echo "   停止服务  $COMPOSE down"
echo "   更新部署  git pull && $COMPOSE up -d --build"
echo "=========================================================="
