#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для чтения логов посещения с устройства Zkteco BioPro SA40
"""

import sys
import csv
import json
from datetime import datetime, timedelta

# Конфигурация подключения
HOST = "192.168.11.148"
PORT = 4370  # Стандартный порт протокола ZKTeco
USER = "3868"
PASSWORD = "3868"

try:
    from zk import ZK, const
except ImportError:
    print("="*80)
    print("ОШИБКА: Библиотека 'pyzk' не установлена")
    print("="*80)
    print("\nУстановите библиотеку командой:")
    print("  pip install pyzk")
    print("\nИли:")
    print("  pip3 install pyzk")
    sys.exit(1)


class ZktecoAttendanceReader:
    def __init__(self, host, port, user=None, password=None):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.zk = ZK(host, port=port, timeout=30, password=password, force_udp=False, ommit_ping=False)
        self.conn = None
        
    def connect(self):
        """Подключиться к устройству"""
        try:
            print(f"Подключение к устройству {self.host}:{self.port}...")
            # Пробуем подключиться с паролем, если указан
            if self.password:
                try:
                    self.conn = self.zk.connect()
                except Exception as e:
                    if "Unauthenticated" in str(e) or "authentication" in str(e).lower():
                        print("⚠ Подключение с паролем не удалось, пробуем без пароля...")
                        # Пробуем без пароля
                        self.zk = ZK(self.host, port=self.port, timeout=30, force_udp=False, ommit_ping=False)
                        self.conn = self.zk.connect()
                    else:
                        raise
            else:
                self.conn = self.zk.connect()
            
            print("✓ Успешное подключение!")
            
            # Получаем информацию об устройстве
            try:
                device_info = {
                    'firmware_version': self.conn.get_firmware_version(),
                    'serialnumber': self.conn.get_serialnumber(),
                    'platform': self.conn.get_platform(),
                    'device_name': self.conn.get_device_name(),
                    'face_version': self.conn.get_face_version(),
                    'fp_version': self.conn.get_fp_version(),
                    'extend_fmt': self.conn.get_extend_fmt(),
                    'user_extend_fmt': self.conn.get_user_extend_fmt(),
                    'face_fun_on': self.conn.get_face_fun_on(),
                    'compat_old_firmware': self.conn.get_compat_old_firmware(),
                }
                
                print(f"\nИнформация об устройстве:")
                print(f"  Версия прошивки: {device_info.get('firmware_version', 'N/A')}")
                print(f"  Серийный номер: {device_info.get('serialnumber', 'N/A')}")
                print(f"  Платформа: {device_info.get('platform', 'N/A')}")
                print(f"  Имя устройства: {device_info.get('device_name', 'N/A')}")
                
            except Exception as e:
                print(f"⚠ Не удалось получить полную информацию об устройстве: {e}")
                print("  (Это нормально для некоторых моделей)")
            
            return True
        except Exception as e:
            print(f"✗ Ошибка подключения: {e}")
            return False
    
    def get_attendance_logs(self, start_date=None, end_date=None):
        """
        Получить логи посещения
        
        Args:
            start_date: Начальная дата (datetime объект)
            end_date: Конечная дата (datetime объект)
        """
        if not self.conn:
            print("✗ Сначала нужно подключиться к устройству")
            return []
        
        try:
            print("\nПолучение логов посещения...")
            
            # Отключаем устройство на время чтения (рекомендуется)
            self.conn.disable_device()
            
            # Получаем все логи
            logs = self.conn.get_attendance()
            
            # Включаем устройство обратно
            self.conn.enable_device()
            
            print(f"✓ Получено {len(logs)} записей")
            
            # Фильтруем по датам, если указаны
            if start_date or end_date:
                filtered_logs = []
                for log in logs:
                    log_date = log.timestamp.date() if hasattr(log.timestamp, 'date') else log.timestamp
                    
                    if start_date and log_date < start_date.date():
                        continue
                    if end_date and log_date > end_date.date():
                        continue
                    
                    filtered_logs.append(log)
                
                print(f"  После фильтрации: {len(filtered_logs)} записей")
                return filtered_logs
            
            return logs
            
        except Exception as e:
            print(f"✗ Ошибка при получении логов: {e}")
            # Пытаемся включить устройство обратно в случае ошибки
            try:
                if self.conn:
                    self.conn.enable_device()
            except:
                pass
            return []
    
    def format_log(self, log):
        """Форматировать лог для вывода"""
        try:
            user_id = log.user_id if hasattr(log, 'user_id') else 'N/A'
            timestamp = log.timestamp if hasattr(log, 'timestamp') else 'N/A'
            status = log.status if hasattr(log, 'status') else 'N/A'
            punch = log.punch if hasattr(log, 'punch') else 'N/A'
            
            # Преобразуем статус в читаемый вид
            status_map = {
                0: 'Check In',
                1: 'Check Out',
                255: 'OVERTIME',
            }
            status_text = status_map.get(status, f'Unknown({status})')
            
            # Преобразуем punch в читаемый вид
            punch_map = {
                0: 'Normal',
                1: 'Check In',
                2: 'Check Out',
                3: 'Break Out',
                4: 'Break In',
                5: 'OT In',
                6: 'OT Out',
            }
            punch_text = punch_map.get(punch, f'Unknown({punch})')
            
            return {
                'user_id': str(user_id),
                'timestamp': timestamp.strftime('%Y-%m-%d %H:%M:%S') if hasattr(timestamp, 'strftime') else str(timestamp),
                'status': status_text,
                'punch': punch_text,
                'raw': log
            }
        except Exception as e:
            return {
                'user_id': 'Error',
                'timestamp': 'Error',
                'status': f'Error: {e}',
                'punch': 'N/A',
                'raw': log
            }
    
    def print_attendance_report(self, logs):
        """Вывести отчет о посещаемости"""
        if not logs:
            print("\n⚠ Логи не найдены")
            return
        
        print(f"\n{'='*100}")
        print(f"ОТЧЕТ О ПОСЕЩАЕМОСТИ - Всего записей: {len(logs)}")
        print(f"{'='*100}")
        print(f"{'№':<5} {'ID пользователя':<15} {'Дата и время':<20} {'Статус':<15} {'Тип':<15} {'Доп. информация'}")
        print(f"{'-'*100}")
        
        # Сортируем по времени (новые сначала)
        sorted_logs = sorted(logs, key=lambda x: x.timestamp if hasattr(x, 'timestamp') else datetime.min, reverse=True)
        
        for idx, log in enumerate(sorted_logs[:100], 1):  # Показываем первые 100
            formatted = self.format_log(log)
            print(f"{idx:<5} {formatted['user_id']:<15} {formatted['timestamp']:<20} "
                  f"{formatted['status']:<15} {formatted['punch']:<15}")
        
        if len(logs) > 100:
            print(f"\n... и еще {len(logs) - 100} записей")
    
    def save_logs_to_file(self, logs, filename=None, format='csv'):
        """
        Сохранить логи в файл
        
        Args:
            logs: Список логов
            filename: Имя файла (если None, генерируется автоматически)
            format: Формат файла ('csv' или 'json')
        """
        if not logs:
            print("\n⚠ Нет логов для сохранения")
            return None
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            if format == 'csv':
                filename = f"attendance_logs_{timestamp}.csv"
            else:
                filename = f"attendance_logs_{timestamp}.json"
        
        try:
            # Сортируем по времени (старые сначала)
            sorted_logs = sorted(logs, key=lambda x: x.timestamp if hasattr(x, 'timestamp') else datetime.min)
            
            if format == 'csv':
                # Сохраняем в CSV
                with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                    fieldnames = ['№', 'ID пользователя', 'Дата и время', 'Статус', 'Тип события']
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                    
                    writer.writeheader()
                    for idx, log in enumerate(sorted_logs, 1):
                        formatted = self.format_log(log)
                        writer.writerow({
                            '№': idx,
                            'ID пользователя': formatted['user_id'],
                            'Дата и время': formatted['timestamp'],
                            'Статус': formatted['status'],
                            'Тип события': formatted['punch']
                        })
                
                print(f"\n✓ Логи сохранены в файл: {filename}")
                print(f"  Формат: CSV")
                print(f"  Записей: {len(logs)}")
                
            elif format == 'json':
                # Сохраняем в JSON
                logs_data = []
                for idx, log in enumerate(sorted_logs, 1):
                    formatted = self.format_log(log)
                    logs_data.append({
                        '№': idx,
                        'user_id': formatted['user_id'],
                        'timestamp': formatted['timestamp'],
                        'status': formatted['status'],
                        'punch': formatted['punch']
                    })
                
                with open(filename, 'w', encoding='utf-8') as jsonfile:
                    json.dump({
                        'device': {
                            'host': self.host,
                            'port': self.port,
                            'model': 'Zkteco BioPro SA40'
                        },
                        'export_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'total_records': len(logs),
                        'logs': logs_data
                    }, jsonfile, ensure_ascii=False, indent=2)
                
                print(f"\n✓ Логи сохранены в файл: {filename}")
                print(f"  Формат: JSON")
                print(f"  Записей: {len(logs)}")
            
            return filename
            
        except Exception as e:
            print(f"\n✗ Ошибка при сохранении файла: {e}")
            return None
    
    def get_users(self):
        """Получить список пользователей"""
        if not self.conn:
            return []
        
        try:
            users = self.conn.get_users()
            return users
        except Exception as e:
            print(f"⚠ Не удалось получить список пользователей: {e}")
            return []
    
    def disconnect(self):
        """Отключиться от устройства"""
        if self.conn:
            try:
                self.conn.enable_device()  # Убедимся, что устройство включено
                self.conn.disconnect()
                print("\n✓ Отключено от устройства")
            except:
                pass


def main():
    print("="*100)
    print("Чтение логов посещения с устройства Zkteco BioPro SA40")
    print("="*100)
    
    reader = ZktecoAttendanceReader(HOST, PORT, password=PASSWORD)
    
    try:
        # Шаг 1: Подключение
        print("\n[1/3] Подключение к устройству...")
        if not reader.connect():
            print("\n✗ Не удалось подключиться к устройству. Проверьте:")
            print("  - IP адрес устройства доступен в сети")
            print("  - Порт 4370 открыт (не заблокирован файрволом)")
            print("  - Пароль администратора корректный")
            return
        
        # Шаг 2: Получение логов (все логи, без фильтрации по датам)
        print("\n[2/3] Получение логов посещения...")
        
        # Получаем все логи без фильтрации
        logs = reader.get_attendance_logs()
        
        # Шаг 3: Вывод отчета
        print("\n[3/4] Формирование отчета...")
        reader.print_attendance_report(logs)
        
        # Шаг 4: Сохранение в файл
        print("\n[4/4] Сохранение логов в файл...")
        csv_file = reader.save_logs_to_file(logs, format='csv')
        json_file = reader.save_logs_to_file(logs, format='json')
        
        # Дополнительно: показываем статистику
        if logs:
            print(f"\n{'='*100}")
            print("СТАТИСТИКА:")
            print(f"  Всего записей: {len(logs)}")
            
            # Группируем по пользователям
            user_stats = {}
            for log in logs:
                user_id = log.user_id if hasattr(log, 'user_id') else 'Unknown'
                if user_id not in user_stats:
                    user_stats[user_id] = 0
                user_stats[user_id] += 1
            
            print(f"  Уникальных пользователей: {len(user_stats)}")
            if len(user_stats) <= 10:
                print("\n  Записи по пользователям:")
                for user_id, count in sorted(user_stats.items(), key=lambda x: x[1], reverse=True):
                    print(f"    Пользователь {user_id}: {count} записей")
        
        print("\n" + "="*100)
        print("Готово!")
        print("="*100)
        
    except KeyboardInterrupt:
        print("\n\n⚠ Прервано пользователем")
    except Exception as e:
        print(f"\n✗ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        reader.disconnect()


if __name__ == "__main__":
    main()
