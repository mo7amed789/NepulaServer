Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = fso.BuildPath(baseDir, ".venv\Scripts\pythonw.exe")
mainPy = fso.BuildPath(baseDir, "desktop-py\main.py")
If fso.FileExists(pythonw) Then
    shell.Run """" & pythonw & """ """ & mainPy & """", 0, False
Else
    shell.Run "pythonw """ & mainPy & """", 0, False
End If
