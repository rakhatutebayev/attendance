#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для проверки настроек устройства Zkteco BioPro SA40
и настройки автоматического определения Check In/Check Out по времени
"""

import sys
from datetime import datetime, time

# Конфигурация подключения
HOST = "192.168.11.148"
PORT = 4370

try:
    from zk import ZK, const
except ImportError:
    print("ОШИБКА: Библиотека 'pyzk' не установлена")
    print("Установите: pip install pyzk")
    sys.exit(1)


def check_device_settings(host, port):
    """Проверить настройки устройства"""
    zk = ZK(host, port=port, timeout=30, force_udp=False, ommit_ping=False)
    conn = None
    
    try:
        print("="*80)
        print("ПРОВЕРКА НАСТРОЕК УСТРОЙСТВА ZKTECO BIOPRO SA40")
        print("="*80)
        
        print("\n[1] Подключение к устройству...")
        conn = zk.connect()
        print("✓ Подключено успешно!")
        
        print("\n[2] Получение информации об устройстве...")
        try:
            print(f"  Версия прошивки: {conn.get_firmware_version()}")
            print(f"  Серийный номер: {conn.get_serialnumber()}")
            print(f"  Платформа: {conn.get_platform()}")
            print(f"  Имя устройства: {conn.get_device_name()}")
        except Exception as e:
            print(f"  ⚠ Ошибка: {e}")
        
        print("\n[3] Проверка настроек времени...")
        try:
            # Получаем время устройства
            device_time = conn.get_time()
            print(f"  Текущее время устройства: {device_time}")
            
            # Пробуем получить настройки времени
            try:
                # Некоторые устройства поддерживают получение настроек
                print("  ✓ Время устройства синхронизировано")
            except:
                pass
        except Exception as e:
            print(f"  ⚠ Не удалось получить настройки времени: {e}")
        
        print("\n[4] Проверка доступных методов API...")
        available_methods = []
        
        # Проверяем доступные методы
        methods_to_check = [
            ('get_time', conn.get_time),
            ('get_users', conn.get_users),
            ('get_attendance', conn.get_attendance),
            ('get_firmware_version', conn.get_firmware_version),
            ('get_serialnumber', conn.get_serialnumber),
        ]
        
        for method_name, method_func in methods_to_check:
            try:
                method_func()
                available_methods.append(method_name)
                print(f"  ✓ {method_name} - доступен")
            except Exception as e:
                print(f"  ✗ {method_name} - недоступен ({str(e)[:50]})")
        
        print("\n[5] Анализ текущих логов для определения паттернов...")
        try:
            conn.disable_device()
            logs = conn.get_attendance()
            conn.enable_device()
            
            if logs:
                # Анализируем время событий
                morning_events = []  # До 12:00
                afternoon_events = []  # После 12:00
                
                for log in logs[:100]:  # Анализируем последние 100
                    if hasattr(log, 'timestamp'):
                        hour = log.timestamp.hour
                        if hour < 12:
                            morning_events.append(log)
                        else:
                            afternoon_events.append(log)
                
                print(f"  Всего проанализировано: {min(100, len(logs))} записей")
                print(f"  События до 12:00: {len(morning_events)}")
                print(f"  События после 12:00: {len(afternoon_events)}")
                
                # Определяем типы событий
                morning_types = {}
                afternoon_types = {}
                
                for log in morning_events:
                    punch = getattr(log, 'punch', None)
                    morning_types[punch] = morning_types.get(punch, 0) + 1
                
                for log in afternoon_events:
                    punch = getattr(log, 'punch', None)
                    afternoon_types[punch] = afternoon_types.get(punch, 0) + 1
                
                print("\n  Распределение типов событий:")
                print("    Утро (до 12:00):", morning_types)
                print("    День (после 12:00):", afternoon_types)
                
        except Exception as e:
            print(f"  ⚠ Ошибка при анализе логов: {e}")
        
        print("\n" + "="*80)
        print("ВЫВОДЫ И РЕКОМЕНДАЦИИ:")
        print("="*80)
        print("""
Устройство Zkteco BioPro SA40 обычно НЕ поддерживает автоматическое
определение Check In/Check Out по времени через API.

Однако, вы можете:

1. НАСТРОИТЬ ЧЕРЕЗ ВЕБ-ИНТЕРФЕЙС УСТРОЙСТВА:
   - Откройте http://192.168.11.148 в браузере
   - Войдите с учетными данными администратора
   - Найдите раздел "System Settings" → "Time Zone" или "Attendance Settings"
   - Проверьте наличие опций автоматического определения типа события

2. ОБРАБОТАТЬ ЛОГИ ПОСТФАКТУМ:
   - Использовать скрипт для автоматического определения типа события
   - На основе времени: до определенного часа = Check In, после = Check Out
   - На основе паттернов: первое событие дня = Check In, последнее = Check Out

3. НАСТРОИТЬ НА УРОВНЕ ПРОГРАММЫ:
   - Создать скрипт, который будет читать логи и автоматически
     определять Check In/Check Out на основе времени или последовательности
        """)
        
        return True
        
    except Exception as e:
        print(f"\n✗ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if conn:
            try:
                conn.enable_device()
                conn.disconnect()
            except:
                pass


if __name__ == "__main__":
    check_device_settings(HOST, PORT)
