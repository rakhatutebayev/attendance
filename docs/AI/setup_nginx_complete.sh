#!/bin/bash
# Полная настройка nginx на прокси-сервере
# ВАЖНО: Выполнить НА ПРОКСИ-СЕРВЕРЕ (77.42.94.216), НЕ на локальном!

set -e

LOCAL_IP="${1:-192.168.11.148}"

echo "=== Настройка Nginx Reverse Proxy ==="
echo "Прокси-сервер: $(hostname -I | awk '{print $1}')"
echo "Локальный сервер: $LOCAL_IP"
echo ""

# Проверка доступности локального сервера
echo "1. Проверка доступности локального сервера..."
if timeout 3 curl -s http://${LOCAL_IP}:8001/health > /dev/null 2>&1; then
    echo "✓ Локальный сервер доступен"
else
    echo "⚠️  Локальный сервер недоступен по $LOCAL_IP:8001"
    echo "   Проверьте IP адрес и доступность"
    read -p "Продолжить? (y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Установка nginx
if ! command -v nginx &> /dev/null; then
    echo ""
    echo "2. Установка nginx..."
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
echo "3. Создание конфигурации..."
mkdir -p /etc/nginx/conf.d

cat > /etc/nginx/conf.d/zenon-attendance.conf << NGINXCONF
upstream zenon_backend {
    server ${LOCAL_IP}:8001 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

upstream zenon_frontend {
    server ${LOCAL_IP}:5173 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

upstream zenon_test {
    server ${LOCAL_IP}:8080 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

server {
    listen 80;
    server_name 77.42.94.216 _;

    access_log /var/log/nginx/zenon-access.log;
    error_log /var/log/nginx/zenon-error.log;

    # Test page
    location /test {
        proxy_pass http://zenon_test/test;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_connect_timeout 5s;
        proxy_read_timeout 10s;
    }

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
        proxy_connect_timeout 10s;
        proxy_read_timeout 300s;
    }

    # Backend API
    location /api/ {
        proxy_pass http://zenon_backend/api/;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 10s;
        proxy_read_timeout 300s;
    }

    # Health check
    location /health {
        proxy_pass http://zenon_backend/health;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        access_log off;
        proxy_connect_timeout 5s;
        proxy_read_timeout 5s;
    }

    # API Docs
    location /docs {
        proxy_pass http://zenon_backend/docs;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
    }
}
NGINXCONF

echo "✓ Конфигурация создана: /etc/nginx/conf.d/zenon-attendance.conf"

# Проверка конфигурации
echo ""
echo "4. Проверка конфигурации..."
if nginx -t 2>&1; then
    echo "✓ Конфигурация корректна"
else
    echo "❌ Ошибка в конфигурации!"
    exit 1
fi

# Firewall
echo ""
echo "5. Настройка firewall..."
if command -v firewall-cmd &> /dev/null; then
    firewall-cmd --permanent --add-service=http 2>/dev/null || true
    firewall-cmd --permanent --add-service=https 2>/dev/null || true
    firewall-cmd --reload 2>/dev/null || true
    echo "✓ Firewall настроен (firewall-cmd)"
elif command -v ufw &> /dev/null; then
    ufw allow 80/tcp 2>/dev/null || true
    ufw allow 443/tcp 2>/dev/null || true
    echo "✓ Firewall настроен (ufw)"
elif command -v iptables &> /dev/null; then
    iptables -A INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null || true
    iptables -A INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null || true
    echo "✓ Firewall настроен (iptables)"
else
    echo "⚠️  Firewall не найден, проверьте вручную"
fi

# Запуск nginx
echo ""
echo "6. Запуск nginx..."
systemctl enable nginx
systemctl restart nginx
sleep 2

echo ""
echo "7. Проверка статуса nginx..."
systemctl status nginx --no-pager | head -10

echo ""
echo "8. Тест доступности..."
if curl -s -m 5 http://localhost/health | grep -q "healthy"; then
    echo "✓ Nginx работает и проксирует запросы!"
else
    echo "⚠️  Nginx запущен, но проксирование может не работать"
    echo "   Проверьте: curl http://${LOCAL_IP}:8001/health"
fi

echo ""
echo "=== ✅ Настройка завершена! ==="
echo ""
echo "🌐 Система должна быть доступна:"
echo "   http://77.42.94.216/"
echo "   http://77.42.94.216/test"
echo "   http://77.42.94.216/health"
echo ""
