@echo off
rem Starts the dashboard from a source checkout (no installation needed).
setlocal
set "ROOT=%~dp0..\.."
set "PYTHONPATH=%ROOT%\src;%PYTHONPATH%"
python -m ios_update_helper dashboard %*
