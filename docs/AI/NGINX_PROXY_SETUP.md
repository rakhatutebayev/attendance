# Настройка Nginx на прокси-сервере (77.42.94.216)

## ⚠️ Важно
Этот файл нужно выполнить **на прокси-сервере (77.42.94.216)**, НЕ на локальном сервере!

## Шаги настройки

### 1. Установка Nginx (если не установлен)
```bash
# На прокси-сервере (77.42.94.216)
yum install -y nginx
```

### 2. Создание конфигурации прокси
```bash
# На прокси-сервере (77.42.94.216)
cat > /etc/nginx/conf.d/zenon-attendance.conf << 'EOF'
server {
    listen 80;
    server_name 77.42.94.216;

    # Frontend
    location / {
        proxy_pass http://192.168.11.148:5173;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # Backend API
    location /api/ {
        proxy_pass http://192.168.11.148:8001/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
    }

    # API Docs
    location /docs {
        proxy_pass http://192.168.11.148:8001/docs;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Health check
    location /health {
        proxy_pass http://192.168.11.148:8001/health;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
}
EOF
```

### 3. Проверка и запуск Nginx
```bash
# На прокси-сервере (77.42.94.216)
nginx -t
systemctl enable nginx
systemctl start nginx
systemctl status nginx
```

### 4. Проверка работы
```bash
# Проверка через прокси (должен работать)
curl http://77.42.94.216/health

# Должен вернуть: {"status":"healthy"}
```

## 🌐 Доступ после настройки

После настройки nginx система будет доступна:

- **Frontend:** `http://77.42.94.216/`
- **API:** `http://77.42.94.216/api/v1/`
- **API Docs:** `http://77.42.94.216/docs`
- **Health:** `http://77.42.94.216/health`

## 🔧 Управление

```bash
# Перезапуск nginx
systemctl restart nginx

# Просмотр логов
tail -f /var/log/nginx/access.log
tail -f /var/log/nginx/error.log
```

## ⚠️ Важные замечания

1. Убедитесь, что на прокси-сервере есть доступ к локальному серверу `192.168.11.148` (внутренняя сеть)
2. Если используются firewall, откройте порты:
   - Входящий: 80 (HTTP)
   - Исходящий: 5173, 8001 (к локальному серверу)
3. Для HTTPS потребуется дополнительная настройка SSL-сертификатов
