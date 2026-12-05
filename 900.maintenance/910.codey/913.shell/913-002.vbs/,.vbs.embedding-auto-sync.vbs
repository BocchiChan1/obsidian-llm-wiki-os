' ,.vbs.embedding-auto-sync.vbs -- Windowless Vector DB & LLM-Wiki Auto-Sync
' Triggered by Windows Task Scheduler with zero console flash.
Option Explicit

Dim sh, fso, envProc, scriptDir, vaultRoot, pyExe, enginePy, cmd
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
vaultRoot = fso.GetAbsolutePathName(scriptDir & "\..\..\..\..")

Set envProc = sh.Environment("PROCESS")
If Len(Trim(envProc("VAULT_ROOT"))) = 0 Then
    envProc("VAULT_ROOT") = vaultRoot
End If
envProc("PYTHONUTF8") = "1"
envProc("PYTHONDONTWRITEBYTECODE") = "1"

pyExe = Trim(envProc("VAULT_PYTHONW"))
If Len(pyExe) = 0 Then
    pyExe = "pythonw.exe"
End If

enginePy = vaultRoot & "\900.maintenance\910.codey\912.vein\912-001.py\,.py.llm-wiki.engine.py"
If Not fso.FileExists(enginePy) Then
    WScript.Quit 0
End If

cmd = Chr(34) & pyExe & Chr(34) & " -B -X utf8 " & Chr(34) & enginePy & Chr(34) & " sync --quiet"
sh.Run cmd, 0, False
