#!/bin/bash
# Скрипт для настройки nginx на прокси-сервере
# Выполняется на ЛОКАЛЬНОМ СЕРВЕРЕ
# Пытается настроить nginx на прокси-сервере через доступные методы

set -e

PROXY_IP="77.42.94.216"
LOCAL_IP=$(hostname -I | awk '{print $1}')

echo "=== Настройка Nginx на прокси-сервере ==="
echo "═══════════════════════════════════════════"
echo "Локальный сервер IP: $LOCAL_IP"
echo "Прокси-сервер: $PROXY_IP"
echo ""

# Проверка, что мы на локальном сервере
if [ "$LOCAL_IP" != "192.168.11.148" ] && [[ ! "$LOCAL_IP" =~ ^192\.168\. ]]; then
    echo "⚠️  Внимание: Похоже, вы не на локальном сервере"
    read -p "Продолжить? (y/n): " CONTINUE
    if [ "$CONTINUE" != "y" ]; then
        exit 1
    fi
fi

echo "Создание конфигурации nginx..."

# Создаем конфигурацию локально
cat > /tmp/zenon-nginx.conf << EOF
# Zenon Attendance - Reverse Proxy Configuration
# Автоматически сгенерировано
# Локальный сервер IP: $LOCAL_IP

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
    server_name ${PROXY_IP};

    access_log /var/log/nginx/zenon-access.log;
    error_log /var/log/nginx/zenon-error.log;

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

    location /docs {
        proxy_pass http://zenon_backend/docs;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location /openapi.json {
        proxy_pass http://zenon_backend/openapi.json;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
    }

    location /health {
        proxy_pass http://zenon_backend/health;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        access_log off;
    }
}
EOF

echo "✓ Конфигурация создана: /tmp/zenon-nginx.conf"
echo ""
echo "═══════════════════════════════════════════"
echo "ИНСТРУКЦИЯ:"
echo "═══════════════════════════════════════════"
echo ""
echo "1. Скопируйте конфигурацию на прокси-сервер:"
echo "   scp /tmp/zenon-nginx.conf root@${PROXY_IP}:/etc/nginx/conf.d/zenon-attendance.conf"
echo ""
echo "2. На прокси-сервере выполните:"
echo "   nginx -t"
echo "   systemctl enable nginx"
echo "   systemctl restart nginx"
echo ""
echo "ИЛИ используйте готовый скрипт:"
echo "   scp docs/AI/setup_nginx_proxy.sh root@${PROXY_IP}:/root/"
echo "   ssh root@${PROXY_IP}"
echo "   /root/setup_nginx_proxy.sh"
echo ""
echo "═══════════════════════════════════════════"
echo "Текущий IP локального сервера: $LOCAL_IP"
echo "Если IP изменится, обновите конфигурацию на прокси-сервере"
echo ""
