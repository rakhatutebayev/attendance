# Решение проблемы: http://77.42.94.216/ не открывается

## 🔍 Диагностика

### Шаг 1: Проверка на прокси-сервере

Выполните на прокси-сервере (77.42.94.216):

```bash
# Скопируйте скрипт диагностики
scp docs/AI/check_nginx_status.sh root@77.42.94.216:/root/

# Подключитесь к прокси-серверу
ssh root@77.42.94.216

# Выполните диагностику
chmod +x /root/check_nginx_status.sh
/root/check_nginx_status.sh
```

### Шаг 2: Быстрая проверка

На прокси-сервере выполните:

```bash
# Проверка nginx
systemctl status nginx
nginx -t

# Проверка порта
netstat -tlnp | grep :80
# или
ss -tlnp | grep :80

# Проверка firewall
firewall-cmd --list-ports
```

## 🔧 Возможные проблемы и решения

### Проблема 1: Nginx не установлен

```bash
# На прокси-сервере
yum install -y nginx
systemctl enable nginx
systemctl start nginx
```

### Проблема 2: Nginx не запущен

```bash
# На прокси-сервере
systemctl start nginx
systemctl status nginx
```

### Проблема 3: Конфигурация отсутствует или неверна

```bash
# На прокси-сервере
# Используйте скрипт настройки:
/root/setup_nginx_proxy.sh
```

### Проблема 4: Порт 80 закрыт в firewall

```bash
# На прокси-сервере
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --reload

# Или для iptables:
iptables -A INPUT -p tcp --dport 80 -j ACCEPT
iptables-save
```

### Проблема 5: Локальный сервер недоступен с прокси

Проверьте с прокси-сервера:

```bash
# На прокси-сервере
ping 192.168.11.148
curl http://192.168.11.148:8001/health
curl http://192.168.11.148:5173
```

Если не работает - проверьте сетевую связность между серверами.

### Проблема 6: IP локального сервера изменился

```bash
# На прокси-сервере
/root/update_local_ip.sh
# Или вручную обновите /etc/nginx/conf.d/zenon-attendance.conf
```

## ✅ Быстрое решение

Если nginx не настроен, выполните на прокси-сервере:

```bash
# 1. Установка и настройка
yum install -y nginx
/root/setup_nginx_proxy.sh

# 2. Открытие порта
firewall-cmd --permanent --add-service=http
firewall-cmd --reload

# 3. Проверка
systemctl status nginx
curl http://localhost/health
```

