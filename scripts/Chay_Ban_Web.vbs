' ==============================================================================
' KHOI DONG BAN WEB SERVER PHAN MEM HIEN TAI (PORT 5000) - AN CMD DEN
' Quan ly va theo doi van ban - Le Minh Hoang (http://localhost:5000/)
' ==============================================================================
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptsDir = fso.GetParentFolderName(WScript.ScriptFullName)
currentDir = fso.GetParentFolderName(scriptsDir)
WshShell.CurrentDirectory = currentDir

' 1. Giai phong cong 5000 neu truoc do co tien trinh cu cua phan mem dang chiem
WshShell.Run "cmd /c for /f ""tokens=5"" %a in ('netstat -aon 2^>nul ^| findstr "":5000"" ^| findstr ""LISTENING""') do taskkill /f /pid %a >nul 2>&1", 0, True

' 2. Tim pythonw tren he thong
Dim pyw
pyw = ""

Dim localApp, progFiles
localApp = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
progFiles = WshShell.ExpandEnvironmentStrings("%ProgramFiles%")

If fso.FileExists(localApp & "\Programs\Python\Python312\pythonw.exe") Then
    pyw = localApp & "\Programs\Python\Python312\pythonw.exe"
ElseIf fso.FileExists(progFiles & "\Python312\pythonw.exe") Then
    pyw = progFiles & "\Python312\pythonw.exe"
End If

If pyw = "" And fso.FolderExists(localApp & "\Programs\Python") Then
    Set folder = fso.GetFolder(localApp & "\Programs\Python")
    For Each subFolder in folder.SubFolders
        If fso.FileExists(subFolder.Path & "\pythonw.exe") Then
            pyw = subFolder.Path & "\pythonw.exe"
            Exit For
        End If
    Next
End If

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

If pyw = "" Then
    For i = 38 To 315
        If fso.FileExists("C:\Python" & i & "\pythonw.exe") Then
            pyw = "C:\Python" & i & "\pythonw.exe"
            Exit For
        End If
    Next
End If

If pyw = "" Then pyw = "pythonw.exe"

' 4. Khoi chay Web Server phan mem hien tai - An console hoan toan
' (app\main.py --web tu dong mo dung 1 tab trinh duyet khi may chu san sang)
cmd = """" & pyw & """ -X utf8 """ & currentDir & "\app\main.py"" --web"
WshShell.Run cmd, 0, False
