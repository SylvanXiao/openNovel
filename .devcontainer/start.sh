#!/usr/bin/env bash
# Codespaces 一键启动 OpenNovel：后端 :8003 + 前端 :3000
set -euo pipefail
cd "$(dirname "$0")/.."

# 后端必须 0.0.0.0，Codespaces 才能把端口转发到浏览器
export API_HOST=0.0.0.0
export API_PORT=8003
export BACKEND_URL=http://localhost:8003
export OPENNOVEL_CORS_ORIGINS="http://localhost:3000,https://*.github.dev,https://*.app.github.dev"

mkdir -p data/logs
echo "==> 启动后端 http://0.0.0.0:8003 (日志 data/logs/backend.log)"
python -X utf8 -m uvicorn src.api.main:app \
  --host 0.0.0.0 --port 8003 --timeout-keep-alive 300 \
  > data/logs/backend.log 2>&1 &
BACKEND_PID=$!

cleanup() {
  echo ""
  echo "==> 停止服务 (backend pid $BACKEND_PID)"
  kill "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# 等待后端就绪，最多 60 秒
echo "==> 等待后端就绪..."
for i in $(seq 1 60); do
  if python - <<'PY' 2>/dev/null
import urllib.request, sys
sys.exit(0 if urllib.request.urlopen("http://127.0.0.1:8003/health", timeout=2).status == 200 else 1)
PY
  then
    echo "==> 后端已就绪"
    break
  fi
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "!! 后端启动失败，查看日志：" >&2
    tail -40 data/logs/backend.log >&2
    exit 1
  fi
  sleep 1
done

echo "==> 启动前端 http://0.0.0.0:3000"
cd web
npx next dev -H 0.0.0.0 -p 3000
