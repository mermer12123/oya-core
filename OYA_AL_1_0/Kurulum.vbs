Option Explicit
Dim shell, fso, folder, command, result, logFile
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
logFile = folder & "\kurulum_sonucu.txt"

command = "cmd.exe /c ollama create oya-al:1.0 -f """ & folder & "\Modelfile"" > """ & logFile & """ 2>&1"
result = shell.Run(command, 0, True)

If result = 0 Then
  MsgBox "OYA AL 1.0 Ollama modeli oluşturuldu." & vbCrLf & _
         "Model etiketi: oya-al:1.0" & vbCrLf & _
         "Ayrıntı: kurulum_sonucu.txt", 64, "OYA AL 1.0"
Else
  MsgBox "Kurulum tamamlanamadı." & vbCrLf & _
         "Ollama'nın açık olduğunu ve qwen3.5:4b modelinin yüklü olduğunu kontrol et." & vbCrLf & _
         "Ayrıntı: kurulum_sonucu.txt", 16, "OYA AL 1.0"
End If
