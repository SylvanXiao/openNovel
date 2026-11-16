@echo off
rem 启动前端：http://127.0.0.1:3001（Next dev，/api 反向代理到 8003）
rem 可用 OPENNOVEL_NODE 指定 node，默认取 PATH 里的 node
cd /d "%~dp0"
if not defined NEXT_PUBLIC_API_URL set "NEXT_PUBLIC_API_URL=http://127.0.0.1:8003"
set "NODE=node"
if defined OPENNOVEL_NODE set "NODE=%OPENNOVEL_NODE%"
"%NODE%" node_modules\next\dist\bin\next dev -H 127.0.0.1 -p 3001