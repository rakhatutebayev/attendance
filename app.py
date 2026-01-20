#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Веб-приложение для просмотра логов посещаемости
Работает через веб-браузер на Windows 11
"""

from flask import Flask, render_template, jsonify, request, send_file
from datetime import datetime, timedelta
import json
import csv
import io
import os
from zk import ZK

# Создаем Flask приложение с явным указанием путей
app = Flask(__name__, 
            template_folder='templates',
            static_folder='static',
            static_url_path='/static')

# Отключаем строгую проверку слэшей
app.url_map.strict_slashes = False

# Обработчик ошибок
@app.errorhandler(403)
def forbidden(error):
    return jsonify({'error': 'Доступ запрещен. Проверьте настройки сервера.'}), 403

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Страница не найдена'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Внутренняя ошибка сервера'}), 500

# Конфигурация подключения к устройству
DEVICE_HOST = "192.168.11.148"
DEVICE_PORT = 4370
DEVICE_PASSWORD = "3868"

# Глобальная переменная для хранения последних логов
last_logs = []
last_logs_timestamp = None


def get_attendance_logs():
    """Получить логи посещения с устройства"""
    global last_logs, last_logs_timestamp
    
    try:
        zk = ZK(DEVICE_HOST, port=DEVICE_PORT, timeout=30, password=DEVICE_PASSWORD, 
                force_udp=False, ommit_ping=False)
        conn = None
        
        try:
            conn = zk.connect()
            conn.disable_device()
            logs = conn.get_attendance()
            conn.enable_device()
            
            # Преобразуем логи в словари
            formatted_logs = []
            for log in logs:
                formatted_logs.append({
                    'user_id': log.user_id if hasattr(log, 'user_id') else 'N/A',
                    'timestamp': log.timestamp.strftime('%Y-%m-%d %H:%M:%S') if hasattr(log, 'timestamp') else 'N/A',
                    'status': log.status if hasattr(log, 'status') else 'N/A',
                    'punch': log.punch if hasattr(log, 'punch') else 'N/A'
                })
            
            last_logs = formatted_logs
            last_logs_timestamp = datetime.now()
            
            return {
                'success': True,
                'logs': formatted_logs,
                'count': len(formatted_logs),
                'timestamp': last_logs_timestamp.strftime('%Y-%m-%d %H:%M:%S')
            }
            
        except Exception as e:
            # Пробуем без пароля
            try:
                zk = ZK(DEVICE_HOST, port=DEVICE_PORT, timeout=30, 
                        force_udp=False, ommit_ping=False)
                conn = zk.connect()
                conn.disable_device()
                logs = conn.get_attendance()
                conn.enable_device()
                
                formatted_logs = []
                for log in logs:
                    formatted_logs.append({
                        'user_id': log.user_id if hasattr(log, 'user_id') else 'N/A',
                        'timestamp': log.timestamp.strftime('%Y-%m-%d %H:%M:%S') if hasattr(log, 'timestamp') else 'N/A',
                        'status': log.status if hasattr(log, 'status') else 'N/A',
                        'punch': log.punch if hasattr(log, 'punch') else 'N/A'
                    })
                
                last_logs = formatted_logs
                last_logs_timestamp = datetime.now()
                
                return {
                    'success': True,
                    'logs': formatted_logs,
                    'count': len(formatted_logs),
                    'timestamp': last_logs_timestamp.strftime('%Y-%m-%d %H:%M:%S')
                }
            except Exception as e2:
                return {
                    'success': False,
                    'error': str(e2),
                    'logs': []
                }
        finally:
            if conn:
                try:
                    conn.enable_device()
                    conn.disconnect()
                except:
                    pass
                    
    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'logs': []
        }


@app.route('/')
def index():
    """Главная страница"""
    try:
        return render_template('index.html')
    except Exception as e:
        return f"Ошибка загрузки страницы: {str(e)}", 500


@app.route('/api/logs', methods=['GET'])
def api_get_logs():
    """API для получения логов"""
    result = get_attendance_logs()
    return jsonify(result)


@app.route('/api/export/csv', methods=['GET'])
def api_export_csv():
    """Экспорт логов в CSV"""
    global last_logs
    
    if not last_logs:
        result = get_attendance_logs()
        if not result['success']:
            return jsonify({'error': 'Не удалось получить логи'}), 500
        logs = result['logs']
    else:
        logs = last_logs
    
    # Создаем CSV в памяти
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=['№', 'ID пользователя', 'Дата и время', 'Статус', 'Тип события'])
    writer.writeheader()
    
    # Сортируем по времени (новые сначала)
    sorted_logs = sorted(logs, key=lambda x: x['timestamp'], reverse=True)
    
    for idx, log in enumerate(sorted_logs, 1):
        # Преобразуем статус
        status_map = {0: 'Check In', 1: 'Check Out', 255: 'OVERTIME'}
        status_text = status_map.get(log['status'], f'Unknown({log["status"]})')
        
        # Преобразуем punch
        punch_map = {0: 'Normal', 1: 'Check In', 2: 'Check Out', 3: 'Break Out', 4: 'Break In', 5: 'OT In', 6: 'OT Out'}
        punch_text = punch_map.get(log['punch'], f'Unknown({log["punch"]})')
        
        writer.writerow({
            '№': idx,
            'ID пользователя': log['user_id'],
            'Дата и время': log['timestamp'],
            'Статус': status_text,
            'Тип события': punch_text
        })
    
    # Создаем файл для отправки
    output.seek(0)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f'attendance_logs_{timestamp}.csv'
    
    mem = io.BytesIO()
    mem.write(output.getvalue().encode('utf-8-sig'))  # UTF-8 с BOM для Excel
    mem.seek(0)
    
    return send_file(
        mem,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )


@app.route('/api/status', methods=['GET'])
def api_status():
    """Проверка статуса подключения к устройству"""
    try:
        zk = ZK(DEVICE_HOST, port=DEVICE_PORT, timeout=5, 
                force_udp=False, ommit_ping=False)
        conn = zk.connect()
        device_info = {
            'connected': True,
            'firmware_version': conn.get_firmware_version(),
            'device_name': conn.get_device_name(),
            'serialnumber': conn.get_serialnumber()
        }
        conn.disconnect()
        return jsonify({'success': True, 'device': device_info})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


if __name__ == '__main__':
    # Проверяем наличие необходимых директорий
    if not os.path.exists('templates'):
        print("ОШИБКА: Папка 'templates' не найдена!")
        print("Убедитесь, что вы запускаете скрипт из правильной директории.")
        exit(1)
    
    if not os.path.exists('templates/index.html'):
        print("ОШИБКА: Файл 'templates/index.html' не найден!")
        exit(1)
    
    print("="*80)
    print("ВЕБ-ПРИЛОЖЕНИЕ ДЛЯ ПРОСМОТРА ЛОГОВ ПОСЕЩАЕМОСТИ")
    print("="*80)
    print(f"\nСервер запускается...")
    print(f"Откройте в браузере: http://127.0.0.1:5000")
    print(f"Или: http://localhost:5000")
    print(f"\nУстройство: {DEVICE_HOST}:{DEVICE_PORT}")
    print(f"Рабочая директория: {os.getcwd()}")
    print("\nДля остановки нажмите Ctrl+C")
    print("="*80)
    
    try:
        # Используем 127.0.0.1 для локального доступа (безопаснее)
        # Если нужен доступ из сети, измените на '0.0.0.0'
        app.run(host='127.0.0.1', port=5000, debug=False, threaded=True, use_reloader=False)
    except PermissionError:
        print("\nОШИБКА: Порт 5000 занят или нет прав доступа!")
        print("Попробуйте изменить порт в app.py или запустите от имени администратора")
    except Exception as e:
        print(f"\nОШИБКА при запуске сервера: {e}")
