# Автоматическая настройка Nginx

## ⚠️ Проблема доступа

Прямой SSH доступ к прокси-серверу (77.42.94.216) недоступен с предоставленными учетными данными.

## 🔧 Решение: Настройка через локальный сервер

Скрипт для настройки nginx уже создан на локальном сервере. 

### Вариант 1: Если у вас есть доступ к прокси-серверу

Выполните на прокси-сервере (77.42.94.216):

```bash
ssh root@77.42.94.216

# Скопируйте и выполните:
yum install -y nginx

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

nginx -t && systemctl enable nginx && systemctl start nginx
firewall-cmd --permanent --add-service=http && firewall-cmd --reload
```

### Вариант 2: Через веб-интерфейс или другой доступ

Если у вас есть другой способ доступа к прокси-серверу (веб-панель, другой SSH ключ), используйте команды выше.

## ✅ После настройки

Запустите проверку:
```bash
bash verify_access.sh
```

Или проверьте вручную:
```bash
curl http://77.42.94.216/health
curl http://77.42.94.216/test
```

