@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONPATH=src"
set "PYTHONUTF8=1"
".\.envs\asr\python.exe" -m scribu.web %*
set "SCRIBU_EXIT=%ERRORLEVEL%"
popd
exit /b %SCRIBU_EXIT%
