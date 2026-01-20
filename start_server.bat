@echo off
chcp 65001 >nul
title Zenon Attendance - Веб-сервер
color 0A

echo ================================================================================
echo   ZENON ATTENDANCE - ВЕБ-ПРИЛОЖЕНИЕ ДЛЯ ПРОСМОТРА ЛОГОВ
echo ================================================================================
echo.

REM Проверяем наличие Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ОШИБКА] Python не установлен!
    echo.
    echo Установите Python 3.7 или выше с https://www.python.org/downloads/
    echo При установке обязательно отметьте "Add Python to PATH"
    pause
    exit /b 1
)

echo [✓] Python найден
echo.

REM Проверяем наличие Flask
python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo [УСТАНОВКА] Устанавливаем зависимости...
    echo.
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [ОШИБКА] Не удалось установить зависимости
        pause
        exit /b 1
    )
    echo.
    echo [✓] Зависимости установлены
    echo.
)

echo [ЗАПУСК] Запуск веб-сервера...
echo.
echo ================================================================================
echo   Сервер запускается...
echo   Откройте в браузере: http://localhost:5000
echo.
echo   Для остановки нажмите Ctrl+C
echo ================================================================================
echo.

python app.py

pause
