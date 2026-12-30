@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "PYTHONPATH=%PROJECT_ROOT%."

:: ── Compilar el backend nativo de audio antes de iniciar Python ───
call "%PROJECT_ROOT%src\audio\compile_audio.bat"
if errorlevel 1 (
    if exist "%PROJECT_ROOT%src\audio\icaro_audio.dll" (
        del /f /q "%PROJECT_ROOT%src\audio\icaro_audio.dll"
        if exist "%PROJECT_ROOT%src\audio\icaro_audio.dll" (
            echo [ERROR] No se pudo eliminar icaro_audio.dll obsoleta.
            echo [ERROR] Cierra cualquier proceso que este usando la DLL e intenta de nuevo.
            endlocal & exit /b 1
        ) else (
            echo [AVISO] Se elimino icaro_audio.dll obsoleta para usar el backend de Python.
        )
    )
    echo.
    echo [AVISO] No se pudo compilar icaro_audio.dll ^(g++ no disponible o error de compilacion^).
    echo [AVISO] Continuando con el backend de audio en Python.
    echo.
)

:: Descomenta la siguiente linea si quieres forzar el modo terminal (sin micrófono)
:: set FORCE_TERMINAL=true

:: ── Lanzar widget UI en segundo plano (sin consola) ──────────────
start "" "%PROJECT_ROOT%.venv\Scripts\pythonw.exe" "%PROJECT_ROOT%ui\widget.py"

:: Pequeña pausa para que la UI arranque antes que el asistente
timeout /t 1 /nobreak > nul

:: ── Lanzar asistente principal ───────────────────────────────────
"%PROJECT_ROOT%.venv\Scripts\python.exe" -m src.main

pause
