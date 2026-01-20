# Настройка Nginx на прокси-сервере для доступа через 77.42.94.216

## ⚠️ ВАЖНО: Динамический IP локального сервера

Локальный сервер имеет IP `192.168.11.148`, но это **динамический адрес**, который может измениться.

## 📋 Шаги настройки

### Вариант 1: Автоматическая настройка (рекомендуется)

1. **Подключитесь к прокси-серверу** (нужен прямой доступ, не через туннель):
   ```bash
   ssh root@77.42.94.216
   # Используйте пароль для прокси-сервера (может отличаться от локального)
   ```

2. **Скопируйте скрипт на прокси-сервер**:
   ```bash
   # С вашего компьютера
   scp docs/AI/setup_nginx_proxy.sh root@77.42.94.216:/root/
   ```

3. **Выполните скрипт на прокси-сервере**:
   ```bash
   # На прокси-сервере
   chmod +x /root/setup_nginx_proxy.sh
   /root/setup_nginx_proxy.sh
   ```
   
   Скрипт спросит текущий IP локального сервера (по умолчанию 192.168.11.148)

4. **Готово!** Система доступна по адресу `http://77.42.94.216/`

### Вариант 2: Ручная настройка

Если нет доступа к прокси-серверу через SSH, выполните на прокси-сервере вручную:

```bash
# 1. Установка nginx
yum install -y nginx  # или apt-get install -y nginx

# 2. Создание конфигурации
cat > /etc/nginx/conf.d/zenon-attendance.conf << 'NGINXCONF'
upstream zenon_backend {
    server 192.168.11.148:8001 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

upstream zenon_frontend {
    server 192.168.11.148:5173 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

server {
    listen 80;
    server_name 77.42.94.216;

    location / {
        proxy_pass http://zenon_frontend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/ {
        proxy_pass http://zenon_backend/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /docs {
        proxy_pass http://zenon_backend/docs;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }

    location /health {
        proxy_pass http://zenon_backend/health;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
}
NGINXCONF

# 3. Проверка и запуск
nginx -t
systemctl enable nginx
systemctl start nginx
```

## 🔄 Обновление IP при изменении

Если IP локального сервера изменился:

### Автоматически:
```bash
# На прокси-сервере
/root/update_local_ip.sh
```

### Вручную:
```bash
# На прокси-сервере
nano /etc/nginx/conf.d/zenon-attendance.conf
# Замените 192.168.11.148 на новый IP в строках:
#   server 192.168.11.148:8001;
#   server 192.168.11.148:5173;

nginx -t
systemctl reload nginx
```

## 🌐 Доступ после настройки

- **Frontend:** http://77.42.94.216/
- **API:** http://77.42.94.216/api/v1/
- **Docs:** http://77.42.94.216/docs
- **Health:** http://77.42.94.216/health

## 💡 Рекомендации для динамического IP

1. **Настройте статический IP** на локальном сервере (лучший вариант)
2. **Используйте hostname** вместо IP (если есть локальный DNS)
3. **Автоматическое обновление** через cron (см. скрипт update_local_ip.sh)

