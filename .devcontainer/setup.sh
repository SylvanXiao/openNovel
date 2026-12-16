#!/usr/bin/env bash
# Codespaces 初始化：安装依赖、准备占位配置。不写入任何真实 API Key。
set -euo pipefail
cd "$(dirname "$0")/.."
echo "==> [OpenNovel] 安装后端依赖"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "==> [OpenNovel] 安装前端依赖"
(cd web && npm install --silent)

echo "==> [OpenNovel] 准备配置占位"
if [ ! -f .env ]; then
  cp .env.example .env
  echo "已生成 .env（占位），请在启动前填入你自己的模型 API Key。"
fi
if [ ! -f config/agent-config.json ] && [ -f config/agent-config.example.json ]; then
  cp config/agent-config.example.json config/agent-config.json
fi

# Codespaces 特有：后端必须监听 0.0.0.0 才能端口转发；前端 rewrites 指向该地址
export BACKEND_URL="http://localhost:8003"
echo "export BACKEND_URL=http://localhost:8003" >> ~/.bashrc

echo ""
echo "============================================================"
echo " OpenNovel 环境就绪"
echo " 1) 编辑 .env，填入至少一个模型 API Key"
echo " 2) 运行: bash .devcontainer/start.sh"
echo " 3) 前端端口 3000 会自动转发，浏览器打开即可"
echo "============================================================"
