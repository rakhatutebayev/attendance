#!/bin/bash
# Скрипт для обновления IP локального сервера в nginx конфигурации
# Использование: Выполнить на прокси-сервере (77.42.94.216)
# 
# Этот скрипт автоматически определяет текущий IP локального сервера
# и обновляет конфигурацию nginx

set -e

CONFIG_FILE="/etc/nginx/conf.d/zenon-attendance.conf"

if [ ! -f "$CONFIG_FILE" ]; then
    echo "❌ Ошибка: Конфигурация nginx не найдена: $CONFIG_FILE"
    echo "   Сначала выполните: ./setup_nginx_proxy.sh"
    exit 1
fi

echo "=== Обновление IP локального сервера в nginx ==="
echo ""

# Запрос нового IP
read -p "Введите новый IP локального сервера: " NEW_IP

if [ -z "$NEW_IP" ]; then
    echo "❌ Ошибка: IP не указан"
    exit 1
fi

# Проверка формата IP (базовая)
if ! [[ $NEW_IP =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
    echo "❌ Ошибка: Неверный формат IP адреса"
    exit 1
fi

echo ""
echo "Проверка доступности $NEW_IP..."

# Проверка доступности
if ! ping -c 1 -W 2 "$NEW_IP" &> /dev/null; then
    echo "⚠️  Предупреждение: Сервер недоступен по ping"
    read -p "Продолжить? (y/n): " CONTINUE
    if [ "$CONTINUE" != "y" ]; then
        exit 1
    fi
fi

# Обновление конфигурации
echo ""
echo "Обновление конфигурации..."

# Создаем резервную копию
cp "$CONFIG_FILE" "${CONFIG_FILE}.backup.$(date +%Y%m%d_%H%M%S)"

# Заменяем IP в upstream блоках
sed -i "s/server [0-9.]*:8001/server ${NEW_IP}:8001/g" "$CONFIG_FILE"
sed -i "s/server [0-9.]*:5173/server ${NEW_IP}:5173/g" "$CONFIG_FILE"

echo "   ✓ Конфигурация обновлена"

# Проверка конфигурации
echo ""
echo "Проверка конфигурации..."
if nginx -t; then
    echo "   ✓ Конфигурация корректна"
else
    echo "   ❌ Ошибка в конфигурации! Восстанавливаю резервную копию..."
    mv "${CONFIG_FILE}.backup."* "$CONFIG_FILE"
    exit 1
fi

# Перезагрузка nginx
echo ""
echo "Перезагрузка nginx..."
systemctl reload nginx

echo ""
echo "=== ✅ IP обновлен! ==="
echo ""
echo "Новый IP локального сервера: $NEW_IP"
echo "Nginx перезагружен"
echo ""
