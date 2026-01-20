#!/bin/bash
# Скрипт для деплоя Zenon Attendance на локальный сервер
# Использование: ./scripts/deploy_web.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=== Деплой Zenon Attendance на ЛОКАЛЬНЫЙ СЕРВЕР ==="
echo "════════════════════════════════════════════════"
echo "📦 Проект: $PROJECT_DIR"
echo ""
echo "🎯 ЦЕЛЕВОЙ СЕРВЕР:"
echo "   Локальный сервер: root@192.168.11.148"
echo "   Через прокси: 77.42.94.216:22001 (reverse tunnel)"
echo "   Удаленный путь: /opt/zenon-attendance"
echo "════════════════════════════════════════════════"
echo ""

# Параметры подключения
PROXY_HOST="77.42.94.216"
LOCAL_SERVER="192.168.11.148"
SSH_PORT="22001"
SSH_USER="root"
SSH_PASS="Ituae.true"
REMOTE_PATH="/opt/zenon-attendance"

# Проверка доступности
if command -v sshpass &> /dev/null; then
    SSH_CMD="sshpass -p '${SSH_PASS}' ssh -p ${SSH_PORT} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -T"
    SCP_CMD="sshpass -p '${SSH_PASS}' scp -P ${SSH_PORT} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
    RSYNC_SSH_OPTS="-e \"sshpass -p '${SSH_PASS}' ssh -p ${SSH_PORT} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null\""
else
    echo "⚠️  sshpass не найден, потребуется ввод пароля вручную"
    SSH_CMD="ssh -p ${SSH_PORT} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -T"
    SCP_CMD="scp -P ${SSH_PORT} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
    RSYNC_SSH_OPTS="-e \"ssh -p ${SSH_PORT} -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null\""
fi

SSH_TARGET="${SSH_USER}@${PROXY_HOST}"

cd "$PROJECT_DIR"

echo "1. Копирование файлов на ЛОКАЛЬНЫЙ СЕРВЕР (${LOCAL_SERVER})..."

# Копирование backend через scp
echo "   → Backend..."
eval "${SCP_CMD} -r backend/ \"${SSH_TARGET}:${REMOTE_PATH}/backend/\"" 2>&1 | grep -vE "(Warning:|Permission denied)" || echo "   ⚠️  Некоторые файлы не скопированы, продолжим..."

# Копирование frontend через scp
echo "   → Frontend..."
eval "${SCP_CMD} -r frontend/ \"${SSH_TARGET}:${REMOTE_PATH}/frontend/\"" 2>&1 | grep -vE "(Warning:|Permission denied)" || echo "   ⚠️  Некоторые файлы не скопированы, продолжим..."

# Копирование конфигурационных файлов
if [ -d "config" ]; then
    echo "   → Config..."
    eval "${SCP_CMD} -r config/ \"${SSH_TARGET}:${REMOTE_PATH}/config/\"" 2>&1 | grep -vE "(Warning:|Permission denied)" || true
fi

echo "   ✓ Файлы скопированы"

echo ""
echo "2. Обновление зависимостей и перезапуск сервисов на ЛОКАЛЬНОМ СЕРВЕРЕ..."

# Выполнение команд на локальном сервере
eval "${SSH_CMD}" "${SSH_TARGET}" <<ENDSSH
    echo "   Текущий сервер: \$(hostname -I)"
    
    cd ${REMOTE_PATH}
    
    # Backend
    echo "   → Backend: установка зависимостей..."
    cd backend
    if [ ! -d "venv" ]; then
        python3 -m venv venv
    fi
    source venv/bin/activate
    export PYTHONPATH=${REMOTE_PATH}/backend
    pip install -q --upgrade pip
    pip install -q -r requirements.txt
    
    echo "   → Backend: создание таблиц БД..."
    python -c "from app.models import *; from app.core.database import Base, engine; Base.metadata.create_all(bind=engine)" 2>/dev/null || true
    
    echo "   → Backend: перезапуск сервиса..."
    systemctl restart zenon-backend || echo "   ⚠️  Systemd сервис не найден, запустите вручную"
    
    # Frontend
    echo "   → Frontend: установка зависимостей..."
    cd ../frontend
    export PATH=/opt/nodejs/node/bin:\$PATH
    if command -v npm &> /dev/null; then
        npm install
        npm run build
        systemctl restart zenon-frontend || echo "   ⚠️  Systemd сервис не найден, запустите вручную"
    else
        echo "   ⚠️  Node.js не найден, установите вручную"
    fi
    
    echo "   ✓ Деплой завершен"
ENDSSH

echo ""
echo "=== ✅ Деплой завершен успешно! ==="
echo ""
echo "📋 ИТОГИ:"
echo "   ✓ Файлы загружены на ЛОКАЛЬНЫЙ СЕРВЕР: ${LOCAL_SERVER}"
echo "   ✓ Путь на локальном сервере: ${REMOTE_PATH}"
echo ""
echo "🌐 Доступ:"
echo "   Frontend: http://${LOCAL_SERVER}:5173"
echo "   Backend API: http://${LOCAL_SERVER}:8001/api/v1"
echo "   API Docs: http://${LOCAL_SERVER}:8001/docs"
echo ""
echo "🔍 Проверка:"
echo "   ssh -p ${SSH_PORT} ${SSH_USER}@${PROXY_HOST} 'systemctl status zenon-backend zenon-frontend'"
echo ""
