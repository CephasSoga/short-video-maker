Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!include "FileFunc.nsh"
Var Update
!define APP "Short Video Maker"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ShortVideoMaker"
Name "${APP}"
OutFile "dist/Short Video Maker Setup.exe"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\ShortVideoMaker"
SetCompressor /SOLID lzma
BrandingText " "
VIProductVersion "2.1.0.0"
VIAddVersionKey ProductName "${APP}"
VIAddVersionKey FileDescription "${APP} Setup"
VIAddVersionKey FileVersion "2.1.0"
VIAddVersionKey LegalCopyright "See THIRD-PARTY.txt"
!define MUI_ICON "app/icon.ico"
!define MUI_UNICON "app/icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "installer-side.bmp"
!define MUI_WELCOMEPAGE_TITLE "$(T_WELCOME)"
!define MUI_WELCOMEPAGE_TEXT "$(T_WELCOME2)"
!define MUI_FINISHPAGE_TITLE "$(T_DONE)"
!define MUI_FINISHPAGE_TEXT "$(T_DONE2)"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "$(T_OPEN)"
!define MUI_FINISHPAGE_RUN_FUNCTION Launch
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipOnUpdate
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipOnUpdate
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "French"
!macro Say ID EN FR
  LangString ${ID} ${LANG_ENGLISH} "${EN}"
  LangString ${ID} ${LANG_FRENCH} "${FR}"
!macroend
!insertmacro Say T_WELCOME "Welcome to ${APP}" "Bienvenue dans ${APP}"
!insertmacro Say T_WELCOME2 "This takes a minute or two and does not need an administrator password.$\r$\n$\r$\nChoose Install to begin." "L’installation prend une minute ou deux et ne demande pas de mot de passe administrateur.$\r$\n$\r$\nChoisissez Installer pour commencer."
!insertmacro Say T_DONE "Ready to film" "Prêt à filmer"
!insertmacro Say T_DONE2 "You can open ${APP} any time from the desktop icon." "Vous pouvez ouvrir ${APP} à tout moment depuis l’icône du bureau."
!insertmacro Say T_OPEN "Open ${APP} now" "Ouvrir ${APP} maintenant"
!insertmacro Say T_64 "${APP} needs a 64-bit version of Windows 10 or 11." "${APP} nécessite une version 64 bits de Windows 10 ou 11."
!insertmacro Say T_BUSY "${APP} is still open. Close its window, wait about 20 seconds, then choose Retry." "${APP} est encore ouvert. Fermez sa fenêtre, attendez environ 20 secondes, puis choisissez Réessayer."
Function SkipOnUpdate
  StrCmp $Update "1" 0 +2
    Abort
FunctionEnd
Function .onInstSuccess
  StrCmp $Update "1" 0 +2
    Call Launch
FunctionEnd
Function .onInit
  ; started by the app itself: no questions, wait for the old version to close, open the new one
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/UPDATE" $R1
  ${IfNot} ${Errors}
    StrCpy $Update "1"
    SetAutoClose true
  ${EndIf}
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "$(T_64)" /SD IDOK
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "$(T_64)" /SD IDOK
    Abort
  ${EndIf}
FunctionEnd
Function Launch
  SetOutPath "$INSTDIR"
  Exec '"$INSTDIR\python\pythonw.exe" -I -X utf8 "$INSTDIR\app\main.py"'
FunctionEnd
Section
  StrCpy $R2 0
  again:
  ClearErrors
  Delete "$INSTDIR\python\pythonw.exe"
  IfErrors 0 free
  StrCmp $Update "1" 0 asknow
  IntOp $R2 $R2 + 1
  IntCmp $R2 120 asknow 0 asknow
    Sleep 500
    Goto again
  asknow:
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(T_BUSY)" /SD IDCANCEL IDRETRY again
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
  WriteRegStr HKCU "${KEY}" DisplayVersion "2.1.0"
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
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(T_BUSY)" /SD IDCANCEL IDRETRY uagain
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
