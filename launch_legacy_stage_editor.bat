@echo off
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
py -3 -m arika.editor.stage_editor --legacy %*
exit /b %errorlevel%
