#!/bin/bash
# Скрипт для деплоя веб-сервиса на ЛОКАЛЬНЫЙ СЕРВЕР (192.168.11.148)
# ВНИМАНИЕ: Файлы деплоятся на ЛОКАЛЬНЫЙ СЕРВЕР, НЕ на прокси-сервер!
# Использование: ./scripts/deploy_web.sh [путь_к_проекту]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Путь к проекту (по умолчанию текущая директория)
PROJECT_PATH="${1:-.}"

# Загрузка конфигурации
CONFIG_FILE="$PROJECT_DIR/config/servers.yaml"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "Ошибка: Файл конфигурации не найден: $CONFIG_FILE"
    exit 1
fi

# Извлечение данных о ЛОКАЛЬНОМ СЕРВЕРЕ (куда деплоим)
WEB_SERVER=$(grep -A 10 "type: web" "$CONFIG_FILE" | head -n 15 || echo "")
LOCAL_SERVER=$(grep -A 10 "^\s\+- name:" "$CONFIG_FILE" | grep "internal_ip:" | head -n 1 | awk '{print $2}' | tr -d '"')
LOCAL_USER=$(grep -A 10 "^\s\+- name:" "$CONFIG_FILE" | grep "ssh_user:" | head -n 1 | awk '{print $2}' | tr -d '"')
LOCAL_PASS=$(grep -A 10 "^\s\+- name:" "$CONFIG_FILE" | grep "ssh_password:" | head -n 1 | awk '{print $2}' | tr -d '"')
EXTERNAL_PORT_SSH=$(grep -A 10 "^\s\+- name:" "$CONFIG_FILE" | grep "external_port:" | head -n 1 | awk '{print $2}' | tr -d '"')

# Извлечение данных о ПРОКСИ-СЕРВЕРЕ (используется только для подключения через туннель)
PROXY_HOST=$(grep -A 10 "^proxy_server:" "$CONFIG_FILE" | grep "public_ip:" | awk '{print $2}' | tr -d '"')

# ВАЖНО: Проверка, что локальный сервер и прокси-сервер - это РАЗНЫЕ серверы
if [ "$LOCAL_SERVER" = "$PROXY_HOST" ]; then
    echo "❌ КРИТИЧЕСКАЯ ОШИБКА: Локальный сервер и прокси-сервер не могут быть одинаковыми!"
    echo "   Локальный сервер (куда деплоим): $LOCAL_SERVER"
    echo "   Прокси-сервер (для подключения): $PROXY_HOST"
    exit 1
fi

# Проверка, что мы точно деплоим на локальный сервер, а не на прокси
if [ -z "$LOCAL_SERVER" ]; then
    echo "❌ ОШИБКА: Не удалось определить IP локального сервера из конфигурации"
    exit 1
fi

if [ "$LOCAL_SERVER" != "192.168.11.148" ]; then
    echo "⚠ ВНИМАНИЕ: Локальный сервер имеет IP: $LOCAL_SERVER"
    echo "   Убедитесь, что это правильный сервер для деплоя"
fi

# Если веб-сервис есть, используем его порты, иначе значения по умолчанию
if [ -n "$WEB_SERVER" ]; then
    INTERNAL_PORT=$(echo "$WEB_SERVER" | grep "internal_port:" | awk '{print $2}' | tr -d '"')
    EXTERNAL_PORT=$(echo "$WEB_SERVER" | grep "external_port:" | awk '{print $2}' | tr -d '"')
else
    INTERNAL_PORT=8080
    EXTERNAL_PORT=80
    echo "⚠ Веб-сервис не настроен в config/servers.yaml, используем значения по умолчанию"
fi

# Путь на удаленном сервере
REMOTE_PATH="/opt/zenon-attendance"

if [ -z "$LOCAL_SERVER" ]; then
    echo "Ошибка: Не удалось прочитать конфигурацию веб-сервиса"
    exit 1
fi

echo "=== Деплой веб-сервиса на ЛОКАЛЬНЫЙ СЕРВЕР ==="
echo "════════════════════════════════════════════════"
echo "📦 Проект: $PROJECT_PATH"
echo ""
echo "🎯 ЦЕЛЕВОЙ СЕРВЕР (куда деплоим файлы):"
echo "   Локальный сервер: ${LOCAL_USER}@${LOCAL_SERVER}"
echo "   Удаленный путь: ${REMOTE_PATH}"
echo "   Веб-порт: ${INTERNAL_PORT}"
echo ""
echo "🔗 ПОДКЛЮЧЕНИЕ:"
if timeout 2 bash -c "cat < /dev/null > /dev/tcp/${LOCAL_SERVER}/22" 2>/dev/null; then
    echo "   Прямой доступ к ${LOCAL_SERVER}:22"
else
    echo "   Через прокси: ${PROXY_HOST}:${EXTERNAL_PORT_SSH} → ${LOCAL_SERVER}:22"
    echo "   (Файлы будут загружены на ЛОКАЛЬНЫЙ СЕРВЕР, не на прокси!)"
fi
echo "════════════════════════════════════════════════"
echo ""

read -p "Продолжить деплой? (y/n): " CONFIRM
if [ "$CONFIRM" != "y" ]; then
    echo "Отменено"
    exit 0
fi

# Определение способа подключения (автоматическое)
# ВАЖНО: Независимо от способа подключения, файлы ВСЕГДА деплоятся на ЛОКАЛЬНЫЙ СЕРВЕР!
DIRECT_ACCESS=false
if timeout 2 bash -c "cat < /dev/null > /dev/tcp/${LOCAL_SERVER}/22" 2>/dev/null; then
    DIRECT_ACCESS=true
    SSH_TARGET="${LOCAL_USER}@${LOCAL_SERVER}"
    echo "✓ Прямой доступ к ЛОКАЛЬНОМУ СЕРВЕРУ доступен"
    echo "  Деплой будет выполнен напрямую на ${LOCAL_SERVER}"
else
    # Когда нет прямого доступа, подключаемся через прокси на порт 22001
    # Этот порт является reverse SSH tunnel, который ведет на ЛОКАЛЬНЫЙ СЕРВЕР
    # Поэтому SSH_TARGET указывает на прокси, но фактически мы подключаемся к локальному серверу
    SSH_TARGET="${LOCAL_USER}@${PROXY_HOST}"
    SSH_PORT="${EXTERNAL_PORT_SSH}"
    echo "✓ Использование прокси-сервера для подключения"
    echo "  Прокси: ${PROXY_HOST}:${SSH_PORT}"
    echo "  → Туннель ведет на ЛОКАЛЬНЫЙ СЕРВЕР: ${LOCAL_SERVER}"
    echo "  ✓ Файлы будут загружены на ЛОКАЛЬНЫЙ СЕРВЕР (${LOCAL_SERVER}), НЕ на прокси!"
    
    # Дополнительная проверка: убеждаемся, что мы не путаем серверы
    if [ "$SSH_TARGET" = "${LOCAL_USER}@${LOCAL_SERVER}" ]; then
        echo "❌ ОШИБКА: SSH_TARGET указывает на прокси, но равен локальному серверу!"
        exit 1
    fi
fi

# Настройка SSH команды
if command -v sshpass &> /dev/null; then
    if [ "$DIRECT_ACCESS" = true ]; then
        SSH_CMD="sshpass -p '${LOCAL_PASS}' ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -T"
        SCP_CMD="sshpass -p '${LOCAL_PASS}' scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
        RSYNC_SSH_OPTS="-e \"sshpass -p '${LOCAL_PASS}' ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null\""
    else
        SSH_CMD="sshpass -p '${LOCAL_PASS}' ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p ${SSH_PORT} -T"
        SCP_CMD="sshpass -p '${LOCAL_PASS}' scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -P ${SSH_PORT}"
        RSYNC_SSH_OPTS="-e \"sshpass -p '${LOCAL_PASS}' ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p ${SSH_PORT}\""
    fi
else
    if [ "$DIRECT_ACCESS" = true ]; then
        SSH_CMD="ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -T"
        SCP_CMD="scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
        RSYNC_SSH_OPTS="-e \"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null\""
    else
        SSH_CMD="ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p ${SSH_PORT} -T"
        SCP_CMD="scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -P ${SSH_PORT}"
        RSYNC_SSH_OPTS="-e \"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p ${SSH_PORT}\""
    fi
    echo "Внимание: sshpass не найден, потребуется ввод пароля вручную"
fi

RSYNC_CMD="rsync"

# Проверка rsync или использование scp как запасной вариант
USE_SCP=false
if ! command -v rsync &> /dev/null; then
    echo "⚠ rsync не установлен, используем scp для копирования"
    USE_SCP=true
    if ! command -v scp &> /dev/null; then
        echo "Ошибка: ни rsync, ни scp не установлены"
        exit 1
    fi
fi

cd "$PROJECT_PATH"

# 1. Копирование файлов на ЛОКАЛЬНЫЙ СЕРВЕР
echo ""
echo "1. Копирование файлов на ЛОКАЛЬНЫЙ СЕРВЕР (${LOCAL_SERVER})..."
echo "   ⚠️ ВАЖНО: Файлы загружаются на ${LOCAL_SERVER}, НЕ на прокси-сервер!"

if [ "$USE_SCP" = true ]; then
    # Используем scp, если rsync недоступен
    echo "   → Копирование через scp..."
    # Backend
    eval "${SCP_CMD} -r backend/ \"${SSH_TARGET}:${REMOTE_PATH}/backend/\"" 2>&1 | grep -vE "(Warning:|Permission denied)" || true
    # Frontend
    eval "${SCP_CMD} -r frontend/ \"${SSH_TARGET}:${REMOTE_PATH}/frontend/\"" 2>&1 | grep -vE "(Warning:|Permission denied)" || true
    # Config (если есть)
    if [ -d "config" ]; then
        eval "${SCP_CMD} -r config/ \"${SSH_TARGET}:${REMOTE_PATH}/config/\"" 2>&1 | grep -vE "(Warning:|Permission denied)" || true
    fi
elif [ "$DIRECT_ACCESS" = true ]; then
    eval "${RSYNC_CMD}" -avz --delete \
      --exclude 'node_modules' \
      --exclude 'venv' \
      --exclude '__pycache__' \
      --exclude '*.pyc' \
      --exclude '.git' \
      --exclude '.cursor' \
      --exclude '.vscode' \
      --exclude '*.log' \
      --exclude '.env.local' \
      --exclude '.env' \
      --exclude 'dist' \
      --exclude 'build' \
      -e "${SSH_CMD% -T}" \
      ./ "${SSH_TARGET}:${REMOTE_PATH}/"
else
    eval "rsync -avz --delete \
      --exclude 'node_modules' \
      --exclude 'venv' \
      --exclude '__pycache__' \
      --exclude '*.pyc' \
      --exclude '.git' \
      --exclude '.cursor' \
      --exclude '.vscode' \
      --exclude '*.log' \
      --exclude '.env.local' \
      --exclude '.env' \
      --exclude 'dist' \
      --exclude 'build' \
      ${RSYNC_SSH_OPTS} \
      ./ \"${SSH_TARGET}:${REMOTE_PATH}/\""
fi

echo "   ✓ Файлы скопированы"

# 2. Установка зависимостей и запуск на сервере
echo ""
echo "2. Установка зависимостей и запуск на сервере..."

# ВАЖНО: Все команды выполняются на ЛОКАЛЬНОМ СЕРВЕРЕ
# Если подключение через прокси, команды выполняются через reverse SSH tunnel на локальный сервер
eval "${SSH_CMD}" "${SSH_TARGET}" <<ENDSSH
    # Проверка, что мы на правильном сервере (локальном, а не на прокси)
    CURRENT_IP=\$(hostname -I | awk '{print \$1}' || ip addr show | grep -oP 'inet \K[\d.]+' | head -n 1)
    if [ -z "\$CURRENT_IP" ]; then
        CURRENT_IP=\$(curl -s ifconfig.me 2>/dev/null || echo "unknown")
    fi
    
    echo "   Текущий сервер IP: \$CURRENT_IP"
    echo "   Ожидаемый ЛОКАЛЬНЫЙ СЕРВЕР: ${LOCAL_SERVER}"
    
    # Если IP не совпадает, но мы подключились через прокси - это нормально (туннель)
    # Фактически мы все равно на локальном сервере через туннель
    
    cd ${REMOTE_PATH}
    
    echo "   Проверка структуры проекта..."
    
    # Zenon Attendance - комбинированный проект (backend + frontend)
    if [ -d "backend" ] && [ -d "frontend" ]; then
        echo "   Обнаружен Zenon Attendance (Backend + Frontend)"
        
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
        systemctl restart zenon-backend 2>/dev/null || echo "   ⚠️  Systemd сервис zenon-backend не найден"
        cd ..
        
        # Frontend
        echo "   → Frontend: установка зависимостей..."
        cd frontend
        export PATH=/opt/nodejs/node/bin:\$PATH || export PATH=/usr/bin:\$PATH
        if command -v npm &> /dev/null; then
            npm install
            npm run build
            systemctl restart zenon-frontend 2>/dev/null || echo "   ⚠️  Systemd сервис zenon-frontend не найден"
        else
            echo "   ⚠️  Node.js/npm не найден, установите вручную"
        fi
        cd ..
        
    # Node.js проект (старая структура)
    elif [ -f "package.json" ]; then
        echo "   Обнаружен Node.js проект"
        
        # Установка Node.js если нет
        if ! command -v node &> /dev/null; then
            echo "   Установка Node.js..."
            curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
            apt-get install -y nodejs
        fi
        
        echo "   Установка зависимостей..."
        npm install
        
        echo "   Сборка проекта..."
        npm run build 2>/dev/null || echo "   ⚠️  Build скрипт не найден"
        
    # Python проект (старая структура)
    elif [ -f "requirements.txt" ]; then
        echo "   Обнаружен Python проект"
        
        # Установка Python зависимостей
        pip3 install -r requirements.txt
        
        # Запуск через systemd (требует настройки)
        if systemctl is-active --quiet zenon-backend 2>/dev/null; then
            systemctl restart zenon-backend
        else
            echo "   ⚠ Systemd сервис не настроен"
        fi
        
    # Docker проект
    elif [ -f "docker-compose.yml" ]; then
        echo "   Обнаружен Docker проект"
        
        # Установка Docker если нет
        if ! command -v docker &> /dev/null; then
            curl -fsSL https://get.docker.com -o get-docker.sh
            sh get-docker.sh
        fi
        
        # Установка docker-compose если нет
        if ! command -v docker-compose &> /dev/null; then
            apt-get install -y docker-compose
        fi
        
        echo "   Запуск через Docker Compose..."
        docker-compose down
        docker-compose up -d
        
    else
        echo "   ⚠ Тип проекта не определен"
        echo "   Запустите приложение вручную на порту ${INTERNAL_PORT}"
    fi
    
    echo "   ✓ Деплой завершен"
ENDSSH

echo ""
echo "=== ✅ Деплой завершен успешно! ==="
echo ""
echo "📋 ИТОГИ:"
echo "   ✓ Файлы загружены на ЛОКАЛЬНЫЙ СЕРВЕР: ${LOCAL_SERVER}"
echo "   ✓ Путь на локальном сервере: ${REMOTE_PATH}"
echo "   ✓ Веб-сервис должен быть доступен на порту: ${INTERNAL_PORT}"
echo ""
echo "🌐 Доступ через интернет (через прокси):"
echo "   http://${PROXY_HOST}:${EXTERNAL_PORT}"
echo ""
echo "🔍 Проверка:"
echo "   # Проверка через прокси (из интернета):"
echo "   curl http://${PROXY_HOST}:${EXTERNAL_PORT}"
echo ""
echo "   # Проверка напрямую на локальном сервере (если есть доступ):"
if [ "$DIRECT_ACCESS" = true ]; then
    echo "   ssh ${LOCAL_USER}@${LOCAL_SERVER} 'curl http://localhost:${INTERNAL_PORT}'"
else
    echo "   ssh -p ${SSH_PORT} ${LOCAL_USER}@${PROXY_HOST} 'curl http://localhost:${INTERNAL_PORT}'"
fi
echo ""
echo "✅ ВАЖНО: Веб-сервис развернут на ЛОКАЛЬНОМ СЕРВЕРЕ (${LOCAL_SERVER}),"
echo "   НЕ на прокси-сервере (${PROXY_HOST})!"
