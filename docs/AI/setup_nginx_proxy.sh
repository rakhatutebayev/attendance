#!/bin/bash
# Скрипт для настройки nginx на прокси-сервере (77.42.94.216)
# Использование: Выполнить на прокси-сервере (77.42.94.216)
# 
# ВАЖНО: Этот скрипт нужно выполнить НА ПРОКСИ-СЕРВЕРЕ, не на локальном!

set -e

echo "=== Настройка Nginx Reverse Proxy для Zenon Attendance ==="
echo "═══════════════════════════════════════════════════════════"
echo ""
echo "⚠️  ВАЖНО: Этот скрипт выполняется на ПРОКСИ-СЕРВЕРЕ (77.42.94.216)"
echo "   Локальный сервер: 192.168.11.148 (динамический IP)"
echo ""

# Проверка, что мы на прокси-сервере
CURRENT_IP=$(hostname -I | awk '{print $1}')
if [ "$CURRENT_IP" = "192.168.11.148" ]; then
    echo "❌ ОШИБКА: Вы находитесь на локальном сервере, а не на прокси!"
    echo "   Подключитесь к прокси-серверу: ssh root@77.42.94.216"
    exit 1
fi

# Запрос IP локального сервера (если изменился)
read -p "Введите IP локального сервера [192.168.11.148]: " LOCAL_IP
LOCAL_IP=${LOCAL_IP:-192.168.11.148}

echo ""
echo "Локальный сервер: $LOCAL_IP"
echo "Проверка доступности..."

# Проверка доступности локального сервера
if ! ping -c 1 -W 2 "$LOCAL_IP" &> /dev/null; then
    echo "⚠️  Предупреждение: Локальный сервер ($LOCAL_IP) недоступен по ping"
    read -p "Продолжить? (y/n): " CONTINUE
    if [ "$CONTINUE" != "y" ]; then
        exit 1
    fi
fi

# Проверка доступности сервисов
if ! curl -s --connect-timeout 2 "http://${LOCAL_IP}:8001/health" &> /dev/null; then
    echo "⚠️  Предупреждение: Backend ($LOCAL_IP:8001) недоступен"
fi

if ! curl -s --connect-timeout 2 "http://${LOCAL_IP}:5173" &> /dev/null; then
    echo "⚠️  Предупреждение: Frontend ($LOCAL_IP:5173) недоступен"
fi

echo ""
read -p "Продолжить настройку nginx? (y/n): " CONFIRM
if [ "$CONFIRM" != "y" ]; then
    echo "Отменено"
    exit 0
fi

# Установка nginx
echo ""
echo "1. Установка nginx..."
if ! command -v nginx &> /dev/null; then
    if command -v yum &> /dev/null; then
        yum install -y nginx
    elif command -v apt-get &> /dev/null; then
        apt-get update
        apt-get install -y nginx
    else
        echo "❌ Ошибка: Не найден пакетный менеджер (yum/apt-get)"
        exit 1
    fi
else
    echo "   ✓ nginx уже установлен"
fi

# Создание конфигурации
echo ""
echo "2. Создание конфигурации nginx..."

cat > /etc/nginx/conf.d/zenon-attendance.conf << EOF
# Zenon Attendance - Reverse Proxy Configuration
# Проксирование на локальный сервер
# ВАЖНО: Если IP локального сервера изменится, обновите upstream серверы

upstream zenon_backend {
    server ${LOCAL_IP}:8001 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

upstream zenon_frontend {
    server ${LOCAL_IP}:5173 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

server {
    listen 80;
    server_name 77.42.94.216;

    # Логирование
    access_log /var/log/nginx/zenon-access.log;
    error_log /var/log/nginx/zenon-error.log;

    # Frontend
    location / {
        proxy_pass http://zenon_frontend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_cache_bypass \$http_upgrade;
        proxy_read_timeout 300s;
        proxy_connect_timeout 10s;
    }

    # Backend API
    location /api/ {
        proxy_pass http://zenon_backend/api/;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_read_timeout 300s;
        proxy_connect_timeout 10s;
    }

    # API Docs
    location /docs {
        proxy_pass http://zenon_backend/docs;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # OpenAPI JSON
    location /openapi.json {
        proxy_pass http://zenon_backend/openapi.json;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
    }

    # Health check
    location /health {
        proxy_pass http://zenon_backend/health;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        access_log off;
    }
}
EOF

echo "   ✓ Конфигурация создана: /etc/nginx/conf.d/zenon-attendance.conf"

# Проверка конфигурации
echo ""
echo "3. Проверка конфигурации nginx..."
if nginx -t; then
    echo "   ✓ Конфигурация корректна"
else
    echo "   ❌ Ошибка в конфигурации!"
    exit 1
fi

# Запуск nginx
echo ""
echo "4. Запуск nginx..."
systemctl enable nginx
systemctl restart nginx

echo ""
echo "5. Проверка статуса..."
systemctl status nginx --no-pager | head -10

echo ""
echo "=== ✅ Настройка завершена! ==="
echo ""
echo "🌐 Доступ к системе:"
echo "   Frontend: http://77.42.94.216/"
echo "   API: http://77.42.94.216/api/v1/"
echo "   Docs: http://77.42.94.216/docs"
echo "   Health: http://77.42.94.216/health"
echo ""
echo "⚠️  ВАЖНО: Если IP локального сервера изменится, обновите:"
echo "   /etc/nginx/conf.d/zenon-attendance.conf"
echo "   Затем выполните: systemctl reload nginx"
echo ""
