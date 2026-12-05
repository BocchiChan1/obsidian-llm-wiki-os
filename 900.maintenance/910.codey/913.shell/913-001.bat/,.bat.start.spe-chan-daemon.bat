@echo off
setlocal EnableExtensions
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"

if not defined VAULT_ROOT (
  for %%I in ("%~dp0..\..\..\..") do set "VAULT_ROOT=%%~fI"
)

set "VBS_HIDE=%VAULT_ROOT%\900.maintenance\910.codey\913.shell\913-002.vbs\,.vbs.run-hidden.vbs"
set "DAEMON_PY=%VAULT_ROOT%\900.maintenance\910.codey\912.vein\912-001.py\,.py.llm-wiki.engine.py"

if not exist "%DAEMON_PY%" (
  echo [spe-chan] ERROR: daemon script not found: "%DAEMON_PY%" 1>&2
  exit /b 1
)

set "PYW_EXE=pythonw.exe"
where pythonw.exe >nul 2>&1
if errorlevel 1 set "PYW_EXE=python.exe"

if exist "%VBS_HIDE%" (
  wscript.exe //nologo "%VBS_HIDE%" "%PYW_EXE%" -B -X utf8 "%DAEMON_PY%" watch %*
  exit /b %ERRORLEVEL%
)

start "" /b "%PYW_EXE%" -B -X utf8 "%DAEMON_PY%" watch %*
exit /b %ERRORLEVEL%
