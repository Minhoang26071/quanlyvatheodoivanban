' ==============================================================================
' KHOI DONG PHAN MEM TRA CUU VAN BAN QUY PHAM PHAP LUAT (LEXMASTER PRO)
' Giao dien chuan goc da tab - Hoan toan an cua so console den
' ==============================================================================
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptsDir = fso.GetParentFolderName(WScript.ScriptFullName)
currentDir = fso.GetParentFolderName(scriptsDir)
WshShell.CurrentDirectory = currentDir

Dim pyw
pyw = ""

Dim localApp, progFiles, progFiles86
localApp = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
progFiles = WshShell.ExpandEnvironmentStrings("%ProgramFiles%")
progFiles86 = WshShell.ExpandEnvironmentStrings("%ProgramFiles(x86)%")

If fso.FileExists(localApp & "\Programs\Python\Python312\pythonw.exe") Then
    pyw = localApp & "\Programs\Python\Python312\pythonw.exe"
ElseIf fso.FileExists(progFiles & "\Python312\pythonw.exe") Then
    pyw = progFiles & "\Python312\pythonw.exe"
End If

' 1. Tim trong LocalAppData Programs Python
If pyw = "" And fso.FolderExists(localApp & "\Programs\Python") Then
    Set folder = fso.GetFolder(localApp & "\Programs\Python")
    For Each subFolder in folder.SubFolders
        If fso.FileExists(subFolder.Path & "\pythonw.exe") Then
            pyw = subFolder.Path & "\pythonw.exe"
            Exit For
        End If
    Next
End If

' 2. Tim trong ProgramFiles
If pyw = "" And fso.FolderExists(progFiles) Then
    Set folder = fso.GetFolder(progFiles)
    For Each subFolder in folder.SubFolders
        If InStr(1, subFolder.Name, "Python", 1) = 1 Then
            If fso.FileExists(subFolder.Path & "\pythonw.exe") Then
                pyw = subFolder.Path & "\pythonw.exe"
                Exit For
            End If
        End If
    Next
End If

' 3. Tim trong C:\
If pyw = "" Then
    For i = 38 To 315
        If fso.FileExists("C:\Python" & i & "\pythonw.exe") Then
            pyw = "C:\Python" & i & "\pythonw.exe"
            Exit For
        End If
    Next
End If

' 4. Fallback pythonw trong PATH
If pyw = "" Then pyw = "pythonw.exe"

' 5. Khoi chay - Style 0 = An cua so console hoan toan
cmd = """" & pyw & """ -X utf8 """ & currentDir & "\app\main.py"" --lexmaster"
WshShell.Run cmd, 0, False
