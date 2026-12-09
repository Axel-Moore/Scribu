@echo off
setlocal
set "PYTHONPATH=%~dp0src"
set "PYTHONUTF8=1"
"%~dp0.envs\asr\python.exe" -m scribu.cli %*
exit /b %ERRORLEVEL%
