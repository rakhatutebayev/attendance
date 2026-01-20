# Быстрое исправление - настройка nginx

## ⚡ Быстрая команда для прокси-сервера

**Выполните на прокси-сервере (77.42.94.216):**

```bash
# 1. Установка nginx
yum install -y nginx || apt-get install -y nginx

# 2. Создание конфигурации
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
    location /health { proxy_pass http://backend/health; }
}
NGINX

# 3. Проверка и запуск
nginx -t && systemctl enable nginx && systemctl restart nginx

# 4. Firewall
firewall-cmd --permanent --add-service=http && firewall-cmd --reload || \
iptables -A INPUT -p tcp --dport 80 -j ACCEPT

# 5. Проверка
curl http://localhost/health
```

## ✅ После выполнения проверьте:

```bash
curl http://77.42.94.216/health
curl http://77.42.94.216/test
```

