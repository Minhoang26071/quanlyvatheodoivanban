' ==============================================================================
' TAO HOAC KHOI PHUC LOI TAT TREN MAN HINH DESKTOP
' ==============================================================================
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptsDir = fso.GetParentFolderName(WScript.ScriptFullName)
rootDir = fso.GetParentFolderName(scriptsDir)

targetPath = rootDir & "\scripts\Chay_Phan_Mem.vbs"
If Not fso.FileExists(targetPath) Then
    targetPath = rootDir & "\Chay_Phan_Mem.bat"
End If
iconPath = rootDir & "\assets\app_icon.ico"

Sub SaveShortcut(deskDir)
    If fso.FolderExists(deskDir) Then
        Set lnk = WshShell.CreateShortcut(deskDir & "\Quan Ly Va Theo Doi Van Ban.lnk")
        lnk.TargetPath = targetPath
        lnk.WorkingDirectory = rootDir
        If fso.FileExists(iconPath) Then lnk.IconLocation = iconPath
        lnk.Description = "He thong Quan ly va Theo doi Van ban"
        lnk.Save
    End If
End Sub

desktopPath = WshShell.SpecialFolders("Desktop")
SaveShortcut desktopPath

userProfile = WshShell.ExpandEnvironmentStrings("%USERPROFILE%")
SaveShortcut userProfile & "\Desktop"
SaveShortcut userProfile & "\OneDrive\Desktop"

Set userFolder = fso.GetFolder(userProfile)
For Each subF In userFolder.SubFolders
    If InStr(1, subF.Name, "OneDrive", 1) = 1 Then
        SaveShortcut subF.Path & "\Desktop"
    End If
Next
