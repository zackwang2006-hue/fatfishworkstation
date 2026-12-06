Unicode true
!ifndef APPVERSION
!define APPVERSION "0.2.0"
!endif
!ifndef UNINSTALL_MANIFEST
!error "An explicit application-owned file manifest is required"
!endif
Name "鲸鲸工作台 · 开发版"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\JingjingWorkbenchDev"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Function ValidateInstallDirectory
  ; This development installer has one fixed, per-user installation directory.
  ; GetFullPathName returns an empty string for missing paths: do not compare two failures.
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\JingjingWorkbenchDev" directory_ok
  MessageBox MB_OK "此开发版只支持当前用户的固定安装目录，已停止安装。" /SD IDOK
  SetErrorLevel 2
  Abort
directory_ok:
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\JingjingWorkbenchDev"
FunctionEnd
Function .onInit
  Call ValidateInstallDirectory
FunctionEnd
Section
  Call ValidateInstallDirectory
  ClearErrors
  SetOutPath "$INSTDIR"
  File /r "${APPDIR}\*"
  IfErrors install_failed
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteINIStr "$INSTDIR\jingjing-install.ini" "installation" "product" "JingjingWorkbenchDev"
  WriteINIStr "$INSTDIR\jingjing-install.ini" "installation" "version" "${APPVERSION}"
  CreateDirectory "$SMPROGRAMS\鲸鲸工作台开发版"
  CreateShortCut "$SMPROGRAMS\鲸鲸工作台开发版\鲸鲸工作台.lnk" "$INSTDIR\WhaleWorkbench.exe"
  CreateShortCut "$SMPROGRAMS\鲸鲸工作台开发版\卸载.lnk" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev" "DisplayName" "鲸鲸工作台 · 开发版"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev" "DisplayVersion" "${APPVERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev" "QuietUninstallString" '$\"$INSTDIR\Uninstall.exe$\" /S'
  IfErrors install_failed
  Goto install_done
install_failed:
  MessageBox MB_OK "程序文件复制失败，请退出正在运行的鲸鲸工作台后重新安装。用户数据已保留。" /SD IDOK
  SetErrorLevel 3
  Abort
install_done:
SectionEnd
Section "Uninstall"
  ClearErrors
  GetFullPathName $0 "$INSTDIR"
  IfErrors unsafe
  StrCmp $0 "" unsafe
  GetFullPathName $1 "$LOCALAPPDATA\Programs\JingjingWorkbenchDev"
  IfErrors unsafe
  StrCmp $1 "" unsafe
  StrCmp $0 $1 0 unsafe
  ReadINIStr $2 "$INSTDIR\jingjing-install.ini" "installation" "product"
  StrCmp $2 "JingjingWorkbenchDev" 0 unsafe
  Delete "$SMPROGRAMS\鲸鲸工作台开发版\鲸鲸工作台.lnk"
  Delete "$SMPROGRAMS\鲸鲸工作台开发版\卸载.lnk"
  RMDir "$SMPROGRAMS\鲸鲸工作台开发版"
  !include "${UNINSTALL_MANIFEST}"
  ClearErrors
  Delete "$INSTDIR\jingjing-install.ini"
  IfErrors uninstall_files_failed
  Delete "$INSTDIR\Uninstall.exe"
  SetOutPath "$TEMP"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JingjingWorkbenchDev"
  Goto done
uninstall_files_failed:
  MessageBox MB_OK "部分程序文件仍被占用或无法删除。已保留卸载入口，请退出鲸鲸工作台后重新卸载。用户数据已保留。" /SD IDOK
  SetErrorLevel 3
  Goto done
unsafe:
  MessageBox MB_OK "安装目录或标记与预期不一致，已停止卸载。" /SD IDOK
  SetErrorLevel 2
done:
SectionEnd
