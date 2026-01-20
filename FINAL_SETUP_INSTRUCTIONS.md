# Финальная настройка веб-сервиса

## ✅ Что уже сделано на локальном сервере (192.168.11.148):

1. ✅ Backend работает на порту 8001
2. ✅ Frontend работает на порту 5173  
3. ✅ Тестовый сервер запущен на порту 8080
4. ✅ Все сервисы настроены в systemd

## 🔧 Что нужно сделать на ПРОКСИ-СЕРВЕРЕ (77.42.94.216):

### Вариант 1: Автоматическая настройка (рекомендуется)

```bash
# 1. Скопируйте скрипт на прокси-сервер
scp docs/AI/setup_nginx_one_command.sh root@77.42.94.216:/root/

# 2. Подключитесь к прокси-серверу
ssh root@77.42.94.216

# 3. Выполните скрипт
chmod +x /root/setup_nginx_one_command.sh
/root/setup_nginx_one_command.sh
```

### Вариант 2: Ручная настройка

На прокси-сервере выполните:

```bash
# Установка
yum install -y nginx

# Конфигурация
cat > /etc/nginx/conf.d/zenon-attendance.conf << 'NGINXCONF'
upstream zenon_backend {
    server 192.168.11.148:8001 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

upstream zenon_frontend {
    server 192.168.11.148:5173 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

upstream zenon_test {
    server 192.168.11.148:8080 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

server {
    listen 80;
    server_name 77.42.94.216;

    access_log /var/log/nginx/zenon-access.log;
    error_log /var/log/nginx/zenon-error.log;

    # Test page
    location /test {
        proxy_pass http://zenon_test/test;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Frontend
    location / {
        proxy_pass http://zenon_frontend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # Backend API
    location /api/ {
        proxy_pass http://zenon_backend/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # Health check
    location /health {
        proxy_pass http://zenon_backend/health;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }

    # API Docs
    location /docs {
        proxy_pass http://zenon_backend/docs;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
}
NGINXCONF

# Проверка и запуск
nginx -t
firewall-cmd --permanent --add-service=http
firewall-cmd --reload
systemctl enable nginx
systemctl start nginx

# Проверка
curl http://localhost/health
curl http://localhost/test
```

## 🌐 Доступ после настройки:

- **Тестовая страница:** http://77.42.94.216/test
- **Frontend:** http://77.42.94.216/
- **API:** http://77.42.94.216/api/v1/
- **Health:** http://77.42.94.216/health
- **Docs:** http://77.42.94.216/docs

## 📍 Текущий статус локального сервера:

- Backend: http://192.168.11.148:8001 ✅
- Frontend: http://192.168.11.148:5173 ✅
- Test Server: http://192.168.11.148:8080 ✅

Все готово к работе после настройки nginx на прокси-сервере!
