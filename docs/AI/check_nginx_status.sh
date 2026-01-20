#!/bin/bash
# Скрипт для проверки статуса nginx на прокси-сервере
# Выполнить на прокси-сервере (77.42.94.216)

echo "=== Диагностика Nginx на прокси-сервере ==="
echo ""

# Проверка nginx
echo "1. Проверка установки nginx..."
if command -v nginx &> /dev/null; then
    echo "   ✓ nginx установлен: $(nginx -v 2>&1)"
else
    echo "   ❌ nginx НЕ установлен"
    echo "   Установите: yum install -y nginx"
    exit 1
fi

# Проверка статуса сервиса
echo ""
echo "2. Проверка статуса сервиса nginx..."
if systemctl is-active --quiet nginx 2>/dev/null; then
    echo "   ✓ nginx запущен"
    systemctl status nginx --no-pager | head -5
else
    echo "   ❌ nginx НЕ запущен"
    echo "   Запустите: systemctl start nginx"
fi

# Проверка конфигурации
echo ""
echo "3. Проверка конфигурации..."
if [ -f /etc/nginx/conf.d/zenon-attendance.conf ]; then
    echo "   ✓ Конфигурация найдена: /etc/nginx/conf.d/zenon-attendance.conf"
    if nginx -t 2>&1 | grep -q "successful"; then
        echo "   ✓ Конфигурация корректна"
    else
        echo "   ❌ Ошибка в конфигурации:"
        nginx -t 2>&1 | grep -i error
    fi
else
    echo "   ❌ Конфигурация НЕ найдена"
    echo "   Создайте: /etc/nginx/conf.d/zenon-attendance.conf"
fi

# Проверка портов
echo ""
echo "4. Проверка открытых портов..."
if command -v netstat &> /dev/null; then
    netstat -tlnp | grep :80 || echo "   ⚠️  Порт 80 не слушается"
elif command -v ss &> /dev/null; then
    ss -tlnp | grep :80 || echo "   ⚠️  Порт 80 не слушается"
fi

# Проверка доступности локального сервера
echo ""
echo "5. Проверка доступности локального сервера..."
LOCAL_IP=$(grep -oP 'server \K[0-9.]+' /etc/nginx/conf.d/zenon-attendance.conf 2>/dev/null | head -1 || echo "192.168.11.148")
echo "   IP из конфигурации: $LOCAL_IP"

if ping -c 1 -W 2 "$LOCAL_IP" &> /dev/null; then
    echo "   ✓ Локальный сервер доступен по ping"
    
    if curl -s --connect-timeout 2 "http://${LOCAL_IP}:8001/health" &> /dev/null; then
        echo "   ✓ Backend доступен"
    else
        echo "   ❌ Backend недоступен на ${LOCAL_IP}:8001"
    fi
    
    if curl -s --connect-timeout 2 "http://${LOCAL_IP}:5173" &> /dev/null; then
        echo "   ✓ Frontend доступен"
    else
        echo "   ❌ Frontend недоступен на ${LOCAL_IP}:5173"
    fi
else
    echo "   ❌ Локальный сервер недоступен по ping"
fi

# Проверка firewall
echo ""
echo "6. Проверка firewall..."
if command -v firewall-cmd &> /dev/null; then
    if firewall-cmd --list-ports 2>/dev/null | grep -q "80/tcp"; then
        echo "   ✓ Порт 80 открыт в firewall"
    else
        echo "   ⚠️  Порт 80 может быть закрыт в firewall"
        echo "   Откройте: firewall-cmd --permanent --add-service=http && firewall-cmd --reload"
    fi
elif command -v iptables &> /dev/null; then
    if iptables -L -n | grep -q ":80"; then
        echo "   ⚠️  Проверьте правила iptables для порта 80"
    fi
fi

# Тест локального доступа
echo ""
echo "7. Тест локального доступа к nginx..."
if curl -s http://localhost/health 2>&1 | grep -q "healthy"; then
    echo "   ✓ Nginx отвечает локально"
elif curl -s http://localhost/ 2>&1 | head -1 | grep -q "html"; then
    echo "   ✓ Nginx отвечает локально (но не проксирует правильно)"
else
    echo "   ❌ Nginx не отвечает локально"
fi

echo ""
echo "=== Конец диагностики ==="
