#!/bin/bash
# Скрипт проверки доступности системы после настройки nginx

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║  Проверка доступности Zenon Attendance System               ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

PROXY_IP="77.42.94.216"
LOCAL_IP="192.168.11.148"

echo "1️⃣  Проверка локального сервера ($LOCAL_IP)..."
echo ""

# Backend
if curl -s -m 5 http://${LOCAL_IP}:8001/health 2>/dev/null | grep -q "healthy"; then
    echo "   ✅ Backend (8001): работает"
else
    echo "   ❌ Backend (8001): не доступен"
fi

# Frontend
if curl -s -m 5 http://${LOCAL_IP}:5173 2>/dev/null | head -1 | grep -q "html"; then
    echo "   ✅ Frontend (5173): работает"
else
    echo "   ❌ Frontend (5173): не доступен"
fi

# Test Server
if curl -s -m 5 http://${LOCAL_IP}:8080/test 2>/dev/null | grep -q "Test Page"; then
    echo "   ✅ Test Server (8080): работает"
else
    echo "   ❌ Test Server (8080): не доступен"
fi

echo ""
echo "2️⃣  Проверка прокси-сервера ($PROXY_IP)..."
echo ""

# Health через прокси
HEALTH_RESPONSE=$(curl -s -m 5 -w "\n%{http_code}" http://${PROXY_IP}/health 2>/dev/null)
HTTP_CODE=$(echo "$HEALTH_RESPONSE" | tail -1)
BODY=$(echo "$HEALTH_RESPONSE" | head -1)

if [ "$HTTP_CODE" = "200" ] && echo "$BODY" | grep -q "healthy"; then
    echo "   ✅ /health: работает (HTTP $HTTP_CODE)"
    echo "      Ответ: $BODY"
else
    echo "   ❌ /health: не работает (HTTP $HTTP_CODE)"
    echo "      Возможно, nginx не настроен"
fi

# Test page через прокси
TEST_RESPONSE=$(curl -s -m 5 -w "\n%{http_code}" http://${PROXY_IP}/test 2>/dev/null)
TEST_CODE=$(echo "$TEST_RESPONSE" | tail -1)
TEST_BODY=$(echo "$TEST_RESPONSE" | head -1)

if [ "$TEST_CODE" = "200" ] && echo "$TEST_BODY" | grep -q "Test Page"; then
    echo "   ✅ /test: работает (HTTP $TEST_CODE)"
else
    echo "   ❌ /test: не работает (HTTP $TEST_CODE)"
fi

# Frontend через прокси
FRONTEND_RESPONSE=$(curl -s -m 5 -w "\n%{http_code}" http://${PROXY_IP}/ 2>/dev/null)
FRONTEND_CODE=$(echo "$FRONTEND_RESPONSE" | tail -1)
FRONTEND_BODY=$(echo "$FRONTEND_RESPONSE" | head -1)

if [ "$FRONTEND_CODE" = "200" ] && echo "$FRONTEND_BODY" | head -1 | grep -q "html"; then
    echo "   ✅ / (Frontend): работает (HTTP $FRONTEND_CODE)"
else
    echo "   ❌ / (Frontend): не работает (HTTP $FRONTEND_CODE)"
fi

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
if [ "$HTTP_CODE" = "200" ] && [ "$TEST_CODE" = "200" ]; then
    echo "║  ✅ СИСТЕМА РАБОТАЕТ!                                      ║"
    echo "║                                                           ║"
    echo "║  Доступные адреса:                                        ║"
    echo "║  • http://${PROXY_IP}/                                    ║"
    echo "║  • http://${PROXY_IP}/test                                ║"
    echo "║  • http://${PROXY_IP}/health                              ║"
else
    echo "║  ❌ СИСТЕМА НЕ ДОСТУПНА                                    ║"
    echo "║                                                           ║"
    echo "║  Выполните настройку nginx на прокси-сервере:            ║"
    echo "║  См. файл: SETUP_NGINX_NOW.txt                           ║"
fi
echo "╚══════════════════════════════════════════════════════════════╝"
