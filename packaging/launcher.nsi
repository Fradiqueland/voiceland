Unicode true
Name "Voiceland"
OutFile "win\Voiceland.exe"
Icon "Voiceland.ico"
RequestExecutionLevel user
SilentInstall silent
AutoCloseWindow true
Section
  SetOutPath "$EXEDIR"
  StrCpy $0 "$EXEDIR\Data"
  IfFileExists "$EXEDIR\installed.flag" 0 +2
  StrCpy $0 "$LOCALAPPDATA\Voiceland\Data"
  IfFileExists "$0\ready" 0 setup
  StrCpy $1 "$0\Runtime\cpython-3.12.14-windows-x86_64-none\pythonw.exe"
  IfFileExists "$1" 0 setup
  System::Call 'kernel32::SetEnvironmentVariableW(w "VOICELAND_HOME", w r0)i.r2'
  ClearErrors
  Exec '"$1" -E -s -B -X utf8 "$EXEDIR\start.py"'
  IfErrors setup
  Goto done
setup:
  Exec '"$SYSDIR\cmd.exe" /d /c Voiceland.cmd'
done:
SectionEnd
