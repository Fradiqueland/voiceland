Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "Voiceland"
OutFile "Voiceland-Windows-x64-Setup.exe"
InstallDir "$LOCALAPPDATA\Voiceland"
RequestExecutionLevel user
SetCompressor lzma
!define MUI_ICON "Voiceland.ico"
!define MUI_WELCOMEPAGE_TEXT "A Voiceland processa as gravações neste PC. A velocidade depende da placa gráfica, do processador e da qualidade escolhida.$\r$\n$\r$\nA instalação usa a Internet para obter os modelos e verificar as dependências. Reserva 10 GB livres e mais 4 GB se usares NVIDIA. Em sistemas compatíveis será instalada e testada a aceleração gráfica.$\r$\n$\r$\nFecha outras instâncias da Voiceland antes de continuar."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\App\Voiceland.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Portuguese"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "Voiceland requer Windows x64."
    Abort
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR\App"
  File /r /x uv.exe "win\*"
  SetCompress off
  File "win\uv.exe"
  SetCompress auto
  FileOpen $0 "$INSTDIR\App\installed.flag" w
  FileClose $0
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Voiceland" "DisplayName" "Voiceland"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Voiceland" "DisplayVersion" "1.2.22"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Voiceland" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  DetailPrint "A verificar dependencias e modelos..."
  ExecWait '"$SYSDIR\cmd.exe" /d /c Voiceland.cmd --install' $1
  ${If} $1 != 0
    MessageBox MB_OK "A instalacao nao terminou. Verifique a ligacao a Internet e o espaco livre. Execute o instalador para retomar." /SD IDOK
    Abort
  ${EndIf}
  CreateShortcut "$DESKTOP\Voiceland.lnk" "$INSTDIR\App\Voiceland.exe"
  CreateShortcut "$SMPROGRAMS\Voiceland.lnk" "$INSTDIR\App\Voiceland.exe"
SectionEnd
Section "Uninstall"
  Delete "$DESKTOP\Voiceland.lnk"
  Delete "$SMPROGRAMS\Voiceland.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Voiceland"
  RMDir /r "$INSTDIR\App"
  MessageBox MB_YESNO "Remover tambem os modelos, as dependencias e as preferencias da Voiceland?" IDNO skip
  RMDir /r "$INSTDIR\Data"
  skip:
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
SectionEnd
