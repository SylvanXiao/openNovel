@echo off
setlocal
REM ============================================================
REM  OpenNovel one-click launcher (local mode, no Docker)
REM  Usage:
REM    start.bat          -> development mode (uvicorn + next dev, port 3001)
REM    start.bat -prod    -> production mode (uvicorn + next build + next start)
REM    start.bat -stop    -> stop backend(8003) / frontend(3001) started by this script
REM  Logs: data\logs\backend.log / web\web-dev.log or web\web-server.log
REM ============================================================
chcp 65001 >nul
cd /d "%~dp0"

set BACKEND_PORT=8003
set FRONTEND_PORT=3001
set PYEXE=py
set PYVER=-3.10
py -3.10 --version >nul 2>&1
if errorlevel 1 (
  set PYEXE=python
  set PYVER=
)

if "%1"=="-stop" goto :stop
if "%1"=="-prod" set PROD=1

echo.
echo === OpenNovel launcher ===
echo Backend : http://localhost:%BACKEND_PORT%   Frontend: http://localhost:%FRONTEND_PORT%
echo.

%PYEXE% %PYVER% --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python 3.10+ not found. Please install Python 3.10+ first.
  goto :fail
)
if not exist data mkdir data
if not exist data\logs mkdir data\logs

REM ---------- 1) backend ----------
%PYEXE% %PYVER% -m compileall -q src >nul 2>&1
netstat -an | findstr ":%BACKEND_PORT% " | findstr LISTENING >nul
if not errorlevel 1 goto :be_up
echo [1/4] Starting backend on port %BACKEND_PORT% ...
start "OpenNovel-Backend" /min cmd /c "%PYEXE% %PYVER% -m uvicorn src.api.main:app --host 127.0.0.1 --port %BACKEND_PORT% --timeout-keep-alive 300 > data\logs\backend.log 2>&1"
goto :be_done
:be_up
echo [1/4] Backend already running on %BACKEND_PORT% [skip]
:be_done

REM ---------- 2) frontend deps ----------
if exist web\node_modules goto :deps_ok
echo [2/4] Installing frontend dependencies ... this may take a while.
pushd web
call npm install --no-audit --no-fund
if errorlevel 1 (
  popd
  echo [ERROR] npm install failed. Check network / Node.js installation.
  goto :fail
)
popd
:deps_ok

REM ---------- 3) frontend ----------
netstat -an | findstr ":%FRONTEND_PORT% " | findstr LISTENING >nul
if not errorlevel 1 goto :fe_up
if "%PROD%"=="1" goto :fe_prod
echo [3/4] Starting frontend dev server on port %FRONTEND_PORT% ...
pushd web
start "OpenNovel-Frontend" /min cmd /c "call npm run dev -- -p %FRONTEND_PORT% > web-dev.log 2>&1"
popd
goto :fe_done
:fe_prod
echo [3/4] Production build + start on port %FRONTEND_PORT% ... this may take a few minutes.
pushd web
call npm run build
if errorlevel 1 (
  popd
  echo [ERROR] next build failed. See messages above.
  goto :fail
)
start "OpenNovel-Frontend" /min cmd /c "call npm run start -- -p %FRONTEND_PORT% > web-server.log 2>&1"
popd
goto :fe_done
:fe_up
echo [3/4] Frontend already running on %FRONTEND_PORT% [skip]
:fe_done

REM ---------- 4) health check + open browser ----------
echo [4/4] Waiting for backend health check ...
set /a tries=0
:health
%PYEXE% %PYVER% -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:%BACKEND_PORT%/health',timeout=2)" >nul 2>&1
if not errorlevel 1 goto :up
set /a tries+=1
if %tries% geq 20 goto :warn
timeout /t 2 /nobreak >nul
goto :health

:warn
echo [WARN] Backend not ready after 40s. Check data\logs\backend.log
goto :done

:up
echo Backend health OK. Opening browser ...
timeout /t 2 /nobreak >nul
start "" "http://localhost:%FRONTEND_PORT%"
echo.
echo =============================================
echo  OpenNovel is up:
echo    Frontend  http://localhost:%FRONTEND_PORT%
echo    Backend   http://localhost:%BACKEND_PORT%
echo  Stop:      start.bat -stop
echo =============================================
goto :done

:stop
echo Stopping OpenNovel services ...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%BACKEND_PORT% " ^| findstr LISTENING') do taskkill /PID %%p /F >nul 2>&1
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%FRONTEND_PORT% " ^| findstr LISTENING') do taskkill /PID %%p /F >nul 2>&1
echo Done. Ports %BACKEND_PORT% and %FRONTEND_PORT% released.
goto :done

:fail
echo [FAILED] OpenNovel failed to start. See messages above.
goto :done

:done
endlocal
