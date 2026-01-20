#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для обработки сохраненных CSV логов с автоматическим определением
Check In/Check Out на основе времени
"""

import csv
import sys
from datetime import datetime, time
from collections import defaultdict

# Настройки автоматического определения
MORNING_CHECKIN_TIME = time(6, 0)   # После 6:00 утра - Check In
AFTERNOON_CHECKOUT_TIME = time(12, 0)  # После 12:00 дня - Check Out
EVENING_CHECKOUT_TIME = time(17, 0)    # После 17:00 вечера - Check Out

# Или используйте простое правило:
# До 12:00 = Check In, После 12:00 = Check Out
USE_SIMPLE_RULE = True  # Если True, использует простое правило (до/после 12:00)


def parse_datetime(date_str):
    """Парсинг даты из строки"""
    try:
        return datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
    except:
        try:
            return datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S.%f')
        except:
            return None


def auto_detect_event_type(event_time, user_events_today=None, event_number=1):
    """
    Автоматически определить тип события на основе времени
    
    Args:
        event_time: datetime объект с временем события
        user_events_today: Список всех событий пользователя за сегодня
        event_number: Номер события пользователя за день (1, 2, 3...)
    
    Returns:
        str: 'Check In' или 'Check Out'
    """
    event_time_only = event_time.time()
    hour = event_time_only.hour
    
    if USE_SIMPLE_RULE:
        # Простое правило: до 12:00 = Check In, после 12:00 = Check Out
        if hour < 12:
            return 'Check In'
        else:
            return 'Check Out'
    else:
        # Более сложное правило с несколькими периодами
        if MORNING_CHECKIN_TIME <= event_time_only < AFTERNOON_CHECKOUT_TIME:
            # Утро (6:00 - 12:00) - обычно Check In
            return 'Check In'
        elif AFTERNOON_CHECKOUT_TIME <= event_time_only < EVENING_CHECKOUT_TIME:
            # День (12:00 - 17:00) - может быть Check Out или обеденный перерыв
            # Если это первое событие пользователя сегодня - Check In
            if user_events_today and len(user_events_today) == 0:
                return 'Check In'
            return 'Check Out'
        elif event_time_only >= EVENING_CHECKOUT_TIME:
            # Вечер (после 17:00) - обычно Check Out
            return 'Check Out'
        else:
            # Ночь/раннее утро (до 6:00) - обычно Check In (ночная смена)
            return 'Check In'


def process_csv_file(input_file, output_file=None):
    """Обработать CSV файл с логами"""
    
    if not output_file:
        # Создаем имя выходного файла
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = input_file.replace('.csv', f'_processed_{timestamp}.csv')
    
    print("="*80)
    print("ОБРАБОТКА CSV ЛОГОВ С АВТОМАТИЧЕСКИМ ОПРЕДЕЛЕНИЕМ")
    print("="*80)
    print(f"\nВходной файл: {input_file}")
    print(f"Выходной файл: {output_file}")
    
    # Читаем исходный файл
    logs = []
    with open(input_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Парсим дату и время
            date_str = row.get('Дата и время', '')
            dt = parse_datetime(date_str)
            if dt:
                logs.append({
                    'user_id': row.get('ID пользователя', ''),
                    'timestamp': dt,
                    'original_status': row.get('Статус', ''),
                    'original_type': row.get('Тип события', ''),
                    'row': row
                })
    
    print(f"\n✓ Прочитано {len(logs)} записей")
    
    # Группируем по пользователям и датам
    logs_by_user_date = defaultdict(lambda: defaultdict(list))
    
    for log in logs:
        user_id = log['user_id']
        log_date = log['timestamp'].date()
        logs_by_user_date[user_id][log_date].append(log)
    
    # Сортируем логи по времени
    for user_id in logs_by_user_date:
        for log_date in logs_by_user_date[user_id]:
            logs_by_user_date[user_id][log_date].sort(key=lambda x: x['timestamp'])
    
    print(f"✓ Обработано {len(logs_by_user_date)} пользователей")
    
    # Обрабатываем логи
    print("\n[Обработка] Автоматическое определение типа событий...")
    processed_logs = []
    
    for user_id, dates in logs_by_user_date.items():
        for log_date, user_logs in dates.items():
            for idx, log in enumerate(user_logs):
                # Определяем тип события
                previous_logs = user_logs[:idx]
                auto_type = auto_detect_event_type(
                    log['timestamp'], 
                    previous_logs, 
                    idx + 1
                )
                
                # Альтернативный метод: по порядку событий
                if idx == 0:
                    # Первое событие дня - Check In
                    sequence_type = 'Check In'
                elif idx == len(user_logs) - 1:
                    # Последнее событие дня - Check Out
                    sequence_type = 'Check Out'
                else:
                    # Средние события - чередуем (Check In, Check Out, Check In...)
                    sequence_type = 'Check Out' if idx % 2 == 1 else 'Check In'
                
                # Используем комбинированный подход
                # Если время четко указывает на тип - используем его
                # Иначе используем последовательность
                if USE_SIMPLE_RULE:
                    final_type = auto_type  # Используем простое правило
                else:
                    # Комбинируем оба метода
                    if auto_type != 'Unknown':
                        final_type = auto_type
                    else:
                        final_type = sequence_type
                
                processed_logs.append({
                    'user_id': user_id,
                    'timestamp': log['timestamp'],
                    'auto_detected_type': final_type,
                    'time_based': auto_type,
                    'sequence_based': sequence_type,
                    'event_number': idx + 1,
                    'total_events_today': len(user_logs),
                    'original_status': log['original_status'],
                    'original_type': log['original_type']
                })
    
    print(f"✓ Обработано {len(processed_logs)} событий")
    
    # Сохраняем обработанные логи
    print("\n[Сохранение] Запись обработанных логов в файл...")
    
    with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = [
            '№', 'ID пользователя', 'Дата и время', 
            'Автоматически определенный тип', 
            'На основе времени', 'На основе последовательности',
            'Номер события за день', 'Всего событий за день',
            'Оригинальный статус', 'Оригинальный тип'
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        
        # Сортируем по времени (новые сначала)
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
                'Оригинальный тип': log_data['original_type']
            })
    
    print(f"✓ Сохранено в файл: {output_file}")
    
    # Статистика
    print("\n[Статистика] Результаты обработки:")
    checkin_count = sum(1 for log in processed_logs if log['auto_detected_type'] == 'Check In')
    checkout_count = sum(1 for log in processed_logs if log['auto_detected_type'] == 'Check Out')
    
    print(f"  Check In: {checkin_count}")
    print(f"  Check Out: {checkout_count}")
    print(f"  Всего: {len(processed_logs)}")
    
    print("\n" + "="*80)
    print("ГОТОВО!")
    print("="*80)
    print(f"\nОбработанные логи сохранены в: {output_file}")
    
    if USE_SIMPLE_RULE:
        print("\nИспользовано простое правило:")
        print("  До 12:00 = Check In")
        print("  После 12:00 = Check Out")
    else:
        print("\nИспользованы настройки:")
        print(f"  Check In: до {AFTERNOON_CHECKOUT_TIME.strftime('%H:%M')}")
        print(f"  Check Out: после {AFTERNOON_CHECKOUT_TIME.strftime('%H:%M')}")
    
    print("\nВы можете изменить настройки в начале скрипта:")
    print("  USE_SIMPLE_RULE = True/False")
    print("  MORNING_CHECKIN_TIME = time(6, 0)")
    print("  AFTERNOON_CHECKOUT_TIME = time(12, 0)")
    print("  EVENING_CHECKOUT_TIME = time(17, 0)")
    
    return output_file


if __name__ == "__main__":
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
    else:
        # Используем последний созданный файл
        import glob
        csv_files = glob.glob("attendance_logs_*.csv")
        if csv_files:
            input_file = sorted(csv_files)[-1]  # Берем последний
            print(f"Используется файл: {input_file}")
        else:
            print("ОШИБКА: Не указан входной файл")
            print("Использование: python3 process_csv_with_auto_detection.py <input_file.csv>")
            sys.exit(1)
    
    process_csv_file(input_file)
