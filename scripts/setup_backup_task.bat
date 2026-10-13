@echo off
REM OpenNovel - 注册 Windows 计划任务：每日 03:30 备份 data/ 与 projects/
REM 用途：后端未长期运行时，作为应用内备份调度器的补充（应用内已有每日 03:00 备份）
REM 用法：右键 -> 以管理员身份运行（或普通权限亦可，仅对当前用户生效）

set "PY=C:\Users\Administrator\AppData\Local\Programs\Python\Python310\python.exe"
set "SCRIPT=%~dp0backup.py"

if not exist "%PY%" set "PY=py"

schtasks /create /tn "OpenNovel Daily Backup" /tr "\"%PY%\" \"%SCRIPT%\" --keep 14" /sc daily /st 03:30 /f

if %ERRORLEVEL%==0 (
  echo Registered: OpenNovel Daily Backup ^(daily 03:30^)
  schtasks /query /tn "OpenNovel Daily Backup" /fo list | findstr /i "TaskName Status"
) else (
  echo Failed to register scheduled task.
)

pause
