@echo off
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
rem Cargo rebuilds only when Rust sources or dependencies have changed.
rem Checking only if the DLL exists can leave an incompatible binary.
py -3 "%~dp0native\build.py"
if errorlevel 1 exit /b 1
py -3 -m arika %*
exit /b %errorlevel%
