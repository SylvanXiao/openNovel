@echo off
echo Starting OpenNovel Backend on port 8003...
cd /d "%~dp0"
py -3.10 -m uvicorn src.api.main:app --host 127.0.0.1 --port 8003 --timeout-keep-alive 300
