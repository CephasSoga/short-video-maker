Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!define APP "Short Video Maker"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ShortVideoMaker"
Name "${APP}"
OutFile "dist/Short Video Maker Setup.exe"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\ShortVideoMaker"
SetCompressor /SOLID lzma
BrandingText " "
VIProductVersion "1.0.0.0"
VIAddVersionKey ProductName "${APP}"
VIAddVersionKey FileDescription "${APP} Setup"
VIAddVersionKey FileVersion "1.0.0"
VIAddVersionKey LegalCopyright "See THIRD-PARTY.txt"
!define MUI_ICON "app/icon.ico"
!define MUI_UNICON "app/icon.ico"
!define MUI_WELCOMEPAGE_TITLE "Install ${APP}"
!define MUI_WELCOMEPAGE_TEXT "This takes a minute or two and does not need an administrator password.$\r$\n$\r$\nChoose Install to begin."
!define MUI_FINISHPAGE_TITLE "Ready to go"
!define MUI_FINISHPAGE_TEXT "You can open ${APP} any time from the desktop icon."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Open ${APP} now"
!define MUI_FINISHPAGE_RUN_FUNCTION Launch
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "${APP} needs a 64-bit version of Windows 10 or 11." /SD IDOK
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "${APP} needs Windows 10 or 11." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd
Function Launch
  SetOutPath "$INSTDIR"
  Exec '"$INSTDIR\python\pythonw.exe" -I -X utf8 "$INSTDIR\app\main.py"'
FunctionEnd
Section
  again:
  ClearErrors
  Delete "$INSTDIR\python\pythonw.exe"
  IfErrors 0 free
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${APP} is still open. Close its window, wait about 20 seconds, then choose Retry." /SD IDCANCEL IDRETRY again
    Abort
  free:
  RMDir /r "$INSTDIR\app"
  SetOutPath "$INSTDIR"
  File /r "stage2/*"
  File THIRD-PARTY.txt
  SetOutPath "$INSTDIR\app"
  File /r /x "*.so" /x "__pycache__" "app/*"
  IfFileExists "$EXEDIR\picture-key.txt" 0 +2
    CopyFiles /SILENT "$EXEDIR\picture-key.txt" "$INSTDIR\picture-key.txt"
  SetOutPath "$INSTDIR"
  CreateShortcut "$DESKTOP\${APP}.lnk" "$INSTDIR\python\pythonw.exe" '-I -X utf8 "$INSTDIR\app\main.py"' "$INSTDIR\app\icon.ico"
  CreateShortcut "$SMPROGRAMS\${APP}.lnk" "$INSTDIR\python\pythonw.exe" '-I -X utf8 "$INSTDIR\app\main.py"' "$INSTDIR\app\icon.ico"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${KEY}" DisplayName "${APP}"
  WriteRegStr HKCU "${KEY}" DisplayVersion "1.0.0"
  WriteRegStr HKCU "${KEY}" DisplayIcon "$INSTDIR\app\icon.ico"
  WriteRegStr HKCU "${KEY}" UninstallString '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${KEY}" NoModify 1
  WriteRegDWORD HKCU "${KEY}" NoRepair 1
SectionEnd
Section Uninstall
  uagain:
  ClearErrors
  Delete "$INSTDIR\python\pythonw.exe"
  IfErrors 0 ufree
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${APP} is still open. Close its window, wait about 20 seconds, then choose Retry." /SD IDCANCEL IDRETRY uagain
    Abort
  ufree:
  ; finished videos stay in the Videos folder
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\models"
  RMDir /r "$INSTDIR\ffmpeg"
  Delete "$INSTDIR\picture-key.txt"
  Delete "$INSTDIR\THIRD-PARTY.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  RMDir /r "$LOCALAPPDATA\ShortVideoMakerData"
  Delete "$DESKTOP\${APP}.lnk"
  Delete "$SMPROGRAMS\${APP}.lnk"
  DeleteRegKey HKCU "${KEY}"
SectionEnd
