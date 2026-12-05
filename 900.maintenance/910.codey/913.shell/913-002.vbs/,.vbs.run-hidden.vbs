' ,.vbs.run-hidden.vbs -- Generic Windows Zero-Console-Flash Launcher
' Usage: wscript.exe //nologo ,.vbs.run-hidden.vbs <executable> [args...]
Option Explicit

Dim sh, fso, envProc, i, arg, cmd, scriptDir, vaultRoot
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

If WScript.Arguments.Count < 1 Then
    WScript.Quit 1
End If

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
vaultRoot = fso.GetAbsolutePathName(scriptDir & "\..\..\..\..")

Set envProc = sh.Environment("PROCESS")
If Len(Trim(envProc("VAULT_ROOT"))) = 0 Then
    envProc("VAULT_ROOT") = vaultRoot
End If
envProc("PYTHONUTF8") = "1"
envProc("PYTHONDONTWRITEBYTECODE") = "1"

cmd = ""
For i = 0 To WScript.Arguments.Count - 1
    arg = WScript.Arguments(i)
    If InStr(arg, " ") > 0 Or InStr(arg, vbTab) > 0 Or Len(arg) = 0 Then
        arg = Chr(34) & Replace(arg, Chr(34), Chr(34) & Chr(34)) & Chr(34)
    End If
    If i > 0 Then cmd = cmd & " "
    cmd = cmd & arg
Next

' WindowStyle = 0 (Hidden), WaitOnReturn = False (Non-blocking background)
sh.Run cmd, 0, False
