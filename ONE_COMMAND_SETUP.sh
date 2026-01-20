#!/bin/bash
# Одна команда для настройки nginx на прокси-сервере
# ВАЖНО: Выполнить НА ПРОКСИ-СЕРВЕРЕ (77.42.94.216)

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║  Автоматическая настройка Nginx                              ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# Установка
yum install -y nginx 2>/dev/null || (apt-get update && apt-get install -y nginx) 2>/dev/null

# Конфигурация
mkdir -p /etc/nginx/conf.d
cat > /etc/nginx/conf.d/zenon.conf << 'NGINX'
upstream backend { server 192.168.11.148:8001; }
upstream frontend { server 192.168.11.148:5173; }
upstream test { server 192.168.11.148:8080; }

server {
    listen 80;
    server_name _;
    location /test { proxy_pass http://test/test; proxy_set_header Host $host; }
    location / { proxy_pass http://frontend; proxy_set_header Host $host; proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade"; }
    location /api/ { proxy_pass http://backend/api/; proxy_set_header Host $host; }
    location /health { proxy_pass http://backend/health; }
}
NGINX

# Запуск
nginx -t && systemctl enable nginx && systemctl restart nginx

# Firewall
firewall-cmd --permanent --add-service=http 2>/dev/null && firewall-cmd --reload 2>/dev/null || \
iptables -A INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null || true

# Проверка
sleep 2
if curl -s http://localhost/health | grep -q "healthy"; then
    echo "✅ Nginx настроен и работает!"
    echo "🌐 Система доступна:"
    echo "   http://77.42.94.216/"
    echo "   http://77.42.94.216/test"
    echo "   http://77.42.94.216/health"
else
    echo "⚠️  Nginx запущен, но проверьте доступность локального сервера"
fi
