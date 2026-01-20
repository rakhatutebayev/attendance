#!/bin/bash
# Полная настройка nginx на прокси-сервере одной командой
# Выполнить на прокси-сервере (77.42.94.216): bash <(curl -s ...) или скопировать и выполнить

set -e

LOCAL_IP="${1:-192.168.11.148}"

echo "=== Настройка Nginx Reverse Proxy ==="
echo "Локальный сервер: $LOCAL_IP"
echo ""

# Установка nginx
if ! command -v nginx &> /dev/null; then
    echo "1. Установка nginx..."
    if command -v yum &> /dev/null; then
        yum install -y nginx
    elif command -v apt-get &> /dev/null; then
        apt-get update
        apt-get install -y nginx
    else
        echo "❌ Ошибка: Не найден пакетный менеджер"
        exit 1
    fi
else
    echo "✓ nginx уже установлен"
fi

# Создание конфигурации
echo ""
echo "2. Создание конфигурации..."
mkdir -p /etc/nginx/conf.d

cat > /etc/nginx/conf.d/zenon-attendance.conf << EOF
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

echo "✓ Конфигурация создана"

# Проверка конфигурации
echo ""
echo "3. Проверка конфигурации..."
if nginx -t; then
    echo "✓ Конфигурация корректна"
else
    echo "❌ Ошибка в конфигурации!"
    exit 1
fi

# Firewall
echo ""
echo "4. Настройка firewall..."
if command -v firewall-cmd &> /dev/null; then
    firewall-cmd --permanent --add-service=http 2>/dev/null || true
    firewall-cmd --permanent --add-service=https 2>/dev/null || true
    firewall-cmd --reload 2>/dev/null || true
    echo "✓ Firewall настроен"
elif command -v iptables &> /dev/null; then
    iptables -A INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null || true
    iptables -A INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null || true
    iptables-save > /etc/iptables/rules.v4 2>/dev/null || true
    echo "✓ iptables настроен"
else
    echo "⚠️  Firewall не найден, проверьте вручную"
fi

# Запуск nginx
echo ""
echo "5. Запуск nginx..."
systemctl enable nginx
systemctl restart nginx

echo ""
echo "6. Проверка статуса..."
systemctl status nginx --no-pager | head -8

echo ""
echo "7. Тест доступности..."
sleep 2
if curl -s http://localhost/health | grep -q "healthy"; then
    echo "✓ Nginx работает и проксирует запросы!"
else
    echo "⚠️  Nginx запущен, но проксирование может не работать"
    echo "   Проверьте доступность локального сервера: curl http://${LOCAL_IP}:8001/health"
fi

echo ""
echo "=== ✅ Настройка завершена! ==="
echo ""
echo "🌐 Система должна быть доступна:"
echo "   http://77.42.94.216/"
echo "   http://77.42.94.216/health"
echo ""
echo "⚠️  Если IP локального сервера изменился, обновите:"
echo "   /etc/nginx/conf.d/zenon-attendance.conf"
echo "   systemctl reload nginx"
echo ""
