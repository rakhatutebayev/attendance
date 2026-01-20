#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для обработки логов с автоматическим определением Check In/Check Out
на основе времени или последовательности событий
"""

import sys
import csv
import json
from datetime import datetime, time, timedelta
from collections import defaultdict

# Конфигурация подключения
HOST = "192.168.11.148"
PORT = 4370

# Настройки автоматического определения
MORNING_CHECKIN_TIME = time(6, 0)   # После 6:00 утра
AFTERNOON_CHECKOUT_TIME = time(12, 0)  # После 12:00 дня
EVENING_CHECKOUT_TIME = time(17, 0)    # После 17:00 вечера

try:
    from zk import ZK, const
except ImportError:
    print("ОШИБКА: Библиотека 'pyzk' не установлена")
    print("Установите: pip install pyzk")
    sys.exit(1)


def auto_detect_event_type(log, user_logs_today=None):
    """
    Автоматически определить тип события на основе времени
    
    Args:
        log: Объект лога
        user_logs_today: Список всех логов пользователя за сегодня
    
    Returns:
        str: 'Check In' или 'Check Out'
    """
    if not hasattr(log, 'timestamp'):
        return 'Unknown'
    
    event_time = log.timestamp.time()
    hour = event_time.hour
    
    # Метод 1: По времени суток
    if MORNING_CHECKIN_TIME <= event_time < AFTERNOON_CHECKOUT_TIME:
        # Утро - обычно Check In
        return 'Check In'
    elif AFTERNOON_CHECKOUT_TIME <= event_time < EVENING_CHECKOUT_TIME:
        # День - может быть и Check In и Check Out, смотрим последовательность
        if user_logs_today:
            # Если это первое событие пользователя сегодня - Check In
            # Если уже были события - Check Out
            return 'Check Out' if len(user_logs_today) > 0 else 'Check In'
        return 'Check Out'
    elif event_time >= EVENING_CHECKOUT_TIME:
        # Вечер - обычно Check Out
        return 'Check Out'
    else:
        # Ночь/раннее утро - обычно Check In (ночная смена)
        return 'Check In'


def process_logs_with_auto_detection(host, port):
    """Обработать логи с автоматическим определением типа события"""
    zk = ZK(host, port=port, timeout=30, force_udp=False, ommit_ping=False)
    conn = None
    
    try:
        print("="*80)
        print("ОБРАБОТКА ЛОГОВ С АВТОМАТИЧЕСКИМ ОПРЕДЕЛЕНИЕМ Check In/Check Out")
        print("="*80)
        
        print("\n[1] Подключение к устройству...")
        conn = zk.connect()
        print("✓ Подключено!")
        
        print("\n[2] Получение логов...")
        conn.disable_device()
        logs = conn.get_attendance()
        conn.enable_device()
        print(f"✓ Получено {len(logs)} записей")
        
        print("\n[3] Обработка логов...")
        # Группируем логи по пользователям и датам
        logs_by_user_date = defaultdict(lambda: defaultdict(list))
        
        for log in logs:
            if hasattr(log, 'user_id') and hasattr(log, 'timestamp'):
                user_id = log.user_id
                log_date = log.timestamp.date()
                logs_by_user_date[user_id][log_date].append(log)
        
        # Сортируем логи по времени
        for user_id in logs_by_user_date:
            for log_date in logs_by_user_date[user_id]:
                logs_by_user_date[user_id][log_date].sort(
                    key=lambda x: x.timestamp if hasattr(x, 'timestamp') else datetime.min
                )
        
        print(f"✓ Обработано {len(logs_by_user_date)} пользователей")
        
        print("\n[4] Автоматическое определение типа событий...")
        processed_logs = []
        
        for user_id, dates in logs_by_user_date.items():
            for log_date, user_logs in dates.items():
                for idx, log in enumerate(user_logs):
                    # Определяем тип события
                    previous_logs = user_logs[:idx]
                    auto_type = auto_detect_event_type(log, previous_logs)
                    
                    # Альтернативный метод: по порядку событий
                    if idx == 0:
                        # Первое событие дня - Check In
                        sequence_type = 'Check In'
                    elif idx == len(user_logs) - 1:
                        # Последнее событие дня - Check Out
                        sequence_type = 'Check Out'
                    else:
                        # Средние события - чередуем
                        sequence_type = 'Check Out' if idx % 2 == 1 else 'Check In'
                    
                    # Используем комбинированный подход
                    if auto_type == 'Unknown':
                        final_type = sequence_type
                    else:
                        final_type = auto_type
                    
                    processed_logs.append({
                        'user_id': user_id,
                        'timestamp': log.timestamp,
                        'original_status': getattr(log, 'status', 'N/A'),
                        'original_punch': getattr(log, 'punch', 'N/A'),
                        'auto_detected_type': final_type,
                        'time_based': auto_type,
                        'sequence_based': sequence_type,
                        'event_number': idx + 1,
                        'total_events_today': len(user_logs)
                    })
        
        print(f"✓ Обработано {len(processed_logs)} событий")
        
        print("\n[5] Сохранение обработанных логов...")
        # Сохраняем в CSV
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_filename = f"attendance_processed_{timestamp}.csv"
        
        with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = [
                '№', 'ID пользователя', 'Дата и время', 
                'Автоматически определенный тип', 
                'На основе времени', 'На основе последовательности',
                'Номер события за день', 'Всего событий за день',
                'Оригинальный статус', 'Оригинальный тип'
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            sorted_logs = sorted(processed_logs, key=lambda x: x['timestamp'], reverse=True)
            
            for idx, log_data in enumerate(sorted_logs, 1):
                writer.writerow({
                    '№': idx,
                    'ID пользователя': log_data['user_id'],
                    'Дата и время': log_data['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
                    'Автоматически определенный тип': log_data['auto_detected_type'],
                    'На основе времени': log_data['time_based'],
                    'На основе последовательности': log_data['sequence_based'],
                    'Номер события за день': log_data['event_number'],
                    'Всего событий за день': log_data['total_events_today'],
                    'Оригинальный статус': log_data['original_status'],
                    'Оригинальный тип': log_data['original_punch']
                })
        
        print(f"✓ Сохранено в файл: {csv_filename}")
        
        # Статистика
        print("\n[6] Статистика обработки:")
        checkin_count = sum(1 for log in processed_logs if log['auto_detected_type'] == 'Check In')
        checkout_count = sum(1 for log in processed_logs if log['auto_detected_type'] == 'Check Out')
        
        print(f"  Check In: {checkin_count}")
        print(f"  Check Out: {checkout_count}")
        print(f"  Всего: {len(processed_logs)}")
        
        print("\n" + "="*80)
        print("ГОТОВО!")
        print("="*80)
        print(f"\nОбработанные логи сохранены в: {csv_filename}")
        print("\nНастройки автоматического определения:")
        print(f"  Check In: до {AFTERNOON_CHECKOUT_TIME.strftime('%H:%M')}")
        print(f"  Check Out: после {AFTERNOON_CHECKOUT_TIME.strftime('%H:%M')}")
        print("\nВы можете изменить настройки в начале скрипта:")
        print("  MORNING_CHECKIN_TIME = time(6, 0)")
        print("  AFTERNOON_CHECKOUT_TIME = time(12, 0)")
        print("  EVENING_CHECKOUT_TIME = time(17, 0)")
        
        return csv_filename
        
    except Exception as e:
        print(f"\n✗ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        if conn:
            try:
                conn.enable_device()
                conn.disconnect()
            except:
                pass


if __name__ == "__main__":
    process_logs_with_auto_detection(HOST, PORT)
