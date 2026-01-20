#!/bin/bash
# Скрипт для проверки доступности системы

echo "=== Диагностика Zenon Attendance System ==="
echo ""

echo "1. Проверка локального сервера (192.168.11.148)..."
if curl -s -m 5 http://192.168.11.148:8001/health | grep -q "healthy"; then
    echo "   ✅ Backend работает"
else
    echo "   ❌ Backend не доступен"
fi

if curl -s -m 5 http://192.168.11.148:5173 | head -1 | grep -q "html"; then
    echo "   ✅ Frontend работает"
else
    echo "   ❌ Frontend не доступен"
fi

if curl -s -m 5 http://192.168.11.148:8080/test | grep -q "Test Page"; then
    echo "   ✅ Test Server работает"
else
    echo "   ❌ Test Server не доступен"
fi

echo ""
echo "2. Проверка прокси-сервера (77.42.94.216)..."
if curl -s -m 5 http://77.42.94.216/health | grep -q "healthy"; then
    echo "   ✅ Прокси работает (health)"
else
    echo "   ❌ Прокси не работает (health) - nginx не настроен"
fi

if curl -s -m 5 http://77.42.94.216/test | grep -q "Test Page"; then
    echo "   ✅ Тестовая страница доступна"
else
    echo "   ❌ Тестовая страница не доступна"
fi

if curl -s -m 5 http://77.42.94.216/ | head -1 | grep -q "html"; then
    echo "   ✅ Frontend доступен через прокси"
else
    echo "   ❌ Frontend не доступен через прокси"
fi

echo ""
echo "=== Диагностика завершена ==="
