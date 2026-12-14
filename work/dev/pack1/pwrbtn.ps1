cmd /c 'powercfg /q SCHEME_CURRENT SUB_BUTTONS 2>&1' | Select-String 'Power Setting GUID|Current AC|Current DC|Кнопк|Текущ'
cmd /c 'powercfg /q SCHEME_CURRENT SUB_SLEEP 2>&1' | Select-String 'GUID|Current|Текущ' | Select-Object -First 20
