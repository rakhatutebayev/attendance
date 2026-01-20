@echo off
chcp 65001 >nul
title Zenon Attendance - Веб-сервер (Альтернативный порт)
color 0A

echo ================================================================================
echo   ZENON ATTENDANCE - ВЕБ-ПРИЛОЖЕНИЕ (АЛЬТЕРНАТИВНЫЙ ПОРТ)
echo ================================================================================
echo.

REM Проверяем наличие Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ОШИБКА] Python не установлен!
    pause
    exit /b 1
)

echo [ЗАПУСК] Запуск на порту 8080...
echo.
echo ================================================================================
echo   Откройте в браузере: http://127.0.0.1:8080
echo   Или: http://localhost:8080
echo.
echo   Для остановки нажмите Ctrl+C
echo ================================================================================
echo.

REM Временно изменяем порт через переменную окружения
set FLASK_RUN_PORT=8080
set FLASK_RUN_HOST=127.0.0.1
python -c "import app; app.app.run(host='127.0.0.1', port=8080, debug=False, threaded=True, use_reloader=False)"

pause
