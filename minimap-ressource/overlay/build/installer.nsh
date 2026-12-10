; Inscription lue par le Bworkshop Launcher (HKCU\...\Uninstall) :
; nom affiché = nom du catalogue (« Minimap Ressource »), icône = exécutable principal.
!macro customInstall
  WriteRegStr SHCTX "${UNINSTALL_REGISTRY_KEY}" "DisplayIcon" '"$INSTDIR\${APP_EXECUTABLE_FILENAME}",0'
  WriteRegStr SHCTX "${UNINSTALL_REGISTRY_KEY}" "InstallLocation" "$INSTDIR"
!macroend