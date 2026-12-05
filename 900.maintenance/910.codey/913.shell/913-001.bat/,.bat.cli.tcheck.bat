@echo off
setlocal EnableExtensions
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"

if not defined VAULT_ROOT (
  for %%I in ("%~dp0..\..\..\..") do set "VAULT_ROOT=%%~fI"
)

set "GATE_PY=%VAULT_ROOT%\900.maintenance\910.codey\912.vein\912-001.py\,.py.test.protocol-gate.py"
if not exist "%GATE_PY%" (
  echo [tcheck] ERROR: protocol gate script not found: "%GATE_PY%" 1>&2
  exit /b 1
)

if defined VAULT_PYTHON (
  set "PY_EXE=%VAULT_PYTHON%"
) else (
  set "PY_EXE=python"
)

"%PY_EXE%" -B -X utf8 "%GATE_PY%" %*
exit /b %ERRORLEVEL%
