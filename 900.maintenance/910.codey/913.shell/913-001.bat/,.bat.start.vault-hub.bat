@echo off
setlocal EnableExtensions

if not defined VAULT_ROOT (
  for %%I in ("%~dp0..\..\..\..") do set "VAULT_ROOT=%%~fI"
)

set "VBS_HIDE=%VAULT_ROOT%\900.maintenance\910.codey\913.shell\913-002.vbs\,.vbs.run-hidden.vbs"
set "HUB_EXE=%VAULT_ROOT%\900.maintenance\910.codey\914.data\_runtime\vault-go\vault-hub.exe"
if not exist "%HUB_EXE%" (
  if exist "%LOCALAPPDATA%\VaultCli\bin\vault-hub.exe" (
    set "HUB_EXE=%LOCALAPPDATA%\VaultCli\bin\vault-hub.exe"
  )
)

if not exist "%HUB_EXE%" (
  echo [vault-hub] ERROR: vault-hub.exe not found. Build 912-003.go first. 1>&2
  exit /b 1
)

if exist "%VBS_HIDE%" (
  wscript.exe //nologo "%VBS_HIDE%" "%HUB_EXE%" serve --addr 127.0.0.1:17940 %*
  exit /b %ERRORLEVEL%
)

start "" /b "%HUB_EXE%" serve --addr 127.0.0.1:17940 %*
exit /b %ERRORLEVEL%
