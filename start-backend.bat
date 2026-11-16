@echo off
rem 启动后端：http://127.0.0.1:8003（无 --reload，改后端必须重启）
rem 可用 OPENNOVEL_PYTHON 指定解释器，默认取 PATH 里的 python
cd /d "%~dp0"
set "PY=python"
if defined OPENNOVEL_PYTHON set "PY=%OPENNOVEL_PYTHON%"
"%PY%" -X utf8 -m uvicorn src.api.main:app --host 127.0.0.1 --port 8003 --timeout-keep-alive 300