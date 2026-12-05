@echo off
setlocal EnableExtensions
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"

if not defined VAULT_ROOT (
  for %%I in ("%~dp0..\..\..\..") do set "VAULT_ROOT=%%~fI"
)

set "RUST_BIN=%VAULT_ROOT%\900.maintenance\910.codey\914.data\_runtime\vault-rs\vault-rs.exe"
if not "%VAULT_NO_RUST%"=="1" (
  if exist "%RUST_BIN%" (
    if /i "%~1"=="sha" (
      "%RUST_BIN%" %*
      exit /b %ERRORLEVEL%
    )
    if /i "%~1"=="id" (
      "%RUST_BIN%" %*
      exit /b %ERRORLEVEL%
    )
    if /i "%~1"=="links" (
      "%RUST_BIN%" %*
      exit /b %ERRORLEVEL%
    )
    if /i "%~1"=="skeleton" (
      "%RUST_BIN%" %*
      exit /b %ERRORLEVEL%
    )
    if /i "%~1"=="slice" (
      "%RUST_BIN%" %*
      exit /b %ERRORLEVEL%
    )
  )
)

set "TOOL_PY=%VAULT_ROOT%\900.maintenance\910.codey\912.vein\912-001.py\,.py.cli.token-tools.py"
if not exist "%TOOL_PY%" (
  echo [token-tools] ERROR: token-tools script not found: "%TOOL_PY%" 1>&2
  exit /b 1
)

if defined VAULT_PYTHON (
  set "PY_EXE=%VAULT_PYTHON%"
) else (
  set "PY_EXE=python"
)

"%PY_EXE%" -B -X utf8 "%TOOL_PY%" %*
exit /b %ERRORLEVEL%
