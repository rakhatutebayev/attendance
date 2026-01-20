#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для чтения логов посещения с устройства Hikvision DS-K1T804AMF через ISAPI
"""

import requests
from requests.auth import HTTPDigestAuth
import json
import xml.etree.ElementTree as ET
from datetime import datetime
import time

# Конфигурация подключения
HOST = "192.168.11.151"
USER = "admin"
PASSWORD = "Nash1971"
BASE_URL = f"http://{HOST}"

class HikvisionAttendanceReader:
    def __init__(self, host, user, password):
        self.host = host
        self.user = user
        self.password = password
        self.base_url = f"http://{host}"
        self.session = requests.Session()
        self.session.auth = HTTPDigestAuth(user, password)
        self.session.timeout = 10
        
    def get_device_info(self):
        """Получить информацию об устройстве"""
        try:
            response = self.session.get(f"{self.base_url}/ISAPI/System/deviceInfo")
            if response.status_code == 200:
                print("✓ Успешное подключение к устройству")
                # Парсим XML ответ
                try:
                    root = ET.fromstring(response.text)
                    device_name = root.find('.//deviceName')
                    firmware_version = root.find('.//firmwareVersion')
                    print(f"Устройство: {device_name.text if device_name is not None else 'N/A'}")
                    print(f"Прошивка: {firmware_version.text if firmware_version is not None else 'N/A'}")
                except:
                    print(f"Информация: {response.text[:200]}")
                return True
            else:
                print(f"✗ Ошибка подключения: {response.status_code}")
                return False
        except Exception as e:
            print(f"✗ Ошибка: {e}")
            return False
    
    def get_attendance_events(self, start_time=None, end_time=None, max_results=100):
        """
        Получить события посещения (вход/выход)
        
        Args:
            start_time: Начальное время в формате YYYY-MM-DDTHH:mm:ss
            end_time: Конечное время в формате YYYY-MM-DDTHH:mm:ss
            max_results: Максимальное количество результатов
        """
        # По умолчанию берем события за последние 7 дней
        if not start_time:
            from datetime import timedelta
            start_time = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%dT00:00:00")
        if not end_time:
            end_time = datetime.now().strftime("%Y-%m-%dT23:59:59")
        
        events = []
        
        # Для Hikvision ISAPI нужен POST запрос с XML телом
        xml_body = f"""<?xml version="1.0" encoding="UTF-8"?>
<CMSearchDescription>
    <searchID>1</searchID>
    <searchResultPosition>0</searchResultPosition>
    <maxResults>{max_results}</maxResults>
    <timeSpanList>
        <timeSpan>
            <startTime>{start_time}</startTime>
            <endTime>{end_time}</endTime>
        </timeSpan>
    </timeSpanList>
    <maxMatches>{max_results}</maxMatches>
</CMSearchDescription>"""
        
        # Пробуем разные варианты эндпоинтов и форматов
        endpoints = [
            ("/ISAPI/AccessControl/AcsEvent", "xml"),
            ("/ISAPI/AccessControl/AcsEvent?format=json", "json"),
            ("/ISAPI/AccessControl/AcsEvent?format=xml", "xml"),
        ]
        
        for endpoint, format_type in endpoints:
            try:
                print(f"\nПопытка подключения к: {endpoint} (POST)")
                
                headers = {'Content-Type': 'application/xml'}
                if format_type == 'json':
                    headers = {'Content-Type': 'application/json'}
                
                response = self.session.post(
                    f"{self.base_url}{endpoint}",
                    data=xml_body if format_type == 'xml' else json.dumps({
                        "CMSearchDescription": {
                            "searchID": 1,
                            "searchResultPosition": 0,
                            "maxResults": max_results,
                            "timeSpanList": {
                                "timeSpan": {
                                    "startTime": start_time,
                                    "endTime": end_time
                                }
                            },
                            "maxMatches": max_results
                        }
                    }),
                    headers=headers,
                    timeout=15
                )
                
                print(f"Статус ответа: {response.status_code}")
                
                if response.status_code == 200:
                    # Пробуем парсить JSON
                    if format_type == 'json' or 'json' in response.headers.get('Content-Type', '').lower():
                        try:
                            data = response.json()
                            # Разные возможные структуры ответа
                            if 'CMSearchResult' in data:
                                if 'matchList' in data['CMSearchResult']:
                                    events = data['CMSearchResult']['matchList'].get('AcsEvent', [])
                                    if not isinstance(events, list):
                                        events = [events] if events else []
                            elif 'AcsEvent' in data:
                                events = data['AcsEvent'] if isinstance(data['AcsEvent'], list) else [data['AcsEvent']]
                            elif isinstance(data, list):
                                events = data
                            if events:
                                print(f"✓ Получено {len(events)} событий (JSON)")
                                break
                        except (json.JSONDecodeError, KeyError, TypeError) as e:
                            print(f"Ошибка парсинга JSON: {e}")
                            print(f"Ответ: {response.text[:500]}")
                    
                    # Пробуем парсить XML
                    try:
                        root = ET.fromstring(response.text)
                        # Ищем события в разных возможных структурах
                        event_list = []
                        
                        # Вариант 1: CMSearchResult -> matchList -> AcsEvent
                        for event in root.findall('.//AcsEvent'):
                            event_data = {}
                            for child in event:
                                # Убираем namespace из тега
                                tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                                event_data[tag] = child.text
                            event_list.append(event_data)
                        
                        # Вариант 2: Прямо AcsEvent
                        if not event_list:
                            for event in root.findall('.//accessControlEvent'):
                                event_data = {}
                                for child in event:
                                    tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                                    event_data[tag] = child.text
                                event_list.append(event_data)
                        
                        if event_list:
                            events = event_list
                            print(f"✓ Получено {len(events)} событий (XML)")
                            break
                        else:
                            # Выводим структуру для анализа
                            print(f"XML структура (первые 1000 символов):")
                            print(response.text[:1000])
                    except ET.ParseError as e:
                        print(f"Ошибка парсинга XML: {e}")
                        print(f"Ответ: {response.text[:500]}")
                else:
                    print(f"Ответ устройства: {response.text[:500]}")
                        
            except requests.exceptions.Timeout:
                print(f"✗ Таймаут при подключении к {endpoint}")
                continue
            except Exception as e:
                print(f"✗ Ошибка при подключении к {endpoint}: {e}")
                continue
        
        return events
    
    def format_event(self, event):
        """Форматировать событие для вывода"""
        if isinstance(event, dict):
            # Пробуем разные возможные ключи
            employee_no = event.get('employeeNo') or event.get('employeeNoString') or event.get('userID', 'N/A')
            name = event.get('name') or event.get('userName', 'N/A')
            time_str = event.get('time') or event.get('timeLocal') or event.get('dateTime', 'N/A')
            event_type = event.get('eventType') or event.get('type', 'N/A')
            direction = event.get('direction') or event.get('inOut', 'N/A')
            
            return {
                'employee_no': employee_no,
                'name': name,
                'time': time_str,
                'event_type': event_type,
                'direction': direction
            }
        return event
    
    def print_attendance_report(self, events):
        """Вывести отчет о посещаемости"""
        if not events:
            print("\n⚠ События не найдены или формат ответа не распознан")
            return
        
        print(f"\n{'='*80}")
        print(f"ОТЧЕТ О ПОСЕЩАЕМОСТИ - Всего событий: {len(events)}")
        print(f"{'='*80}")
        print(f"{'№':<5} {'Сотрудник':<15} {'Имя':<20} {'Время':<20} {'Тип':<10} {'Направление'}")
        print(f"{'-'*80}")
        
        for idx, event in enumerate(events[:50], 1):  # Показываем первые 50
            formatted = self.format_event(event)
            print(f"{idx:<5} {formatted['employee_no']:<15} {formatted['name']:<20} "
                  f"{formatted['time']:<20} {formatted['event_type']:<10} {formatted['direction']}")
        
        if len(events) > 50:
            print(f"\n... и еще {len(events) - 50} событий")


def main():
    print("="*80)
    print("Чтение логов посещения с устройства Hikvision")
    print("="*80)
    
    reader = HikvisionAttendanceReader(HOST, USER, PASSWORD)
    
    # Шаг 1: Проверка подключения
    print("\n[1/2] Проверка подключения к устройству...")
    if not reader.get_device_info():
        print("\n✗ Не удалось подключиться к устройству. Проверьте:")
        print("  - IP адрес устройства доступен в сети")
        print("  - Логин и пароль корректны")
        print("  - ISAPI включен на устройстве")
        return
    
    # Шаг 2: Получение событий
    print("\n[2/2] Получение событий посещения...")
    events = reader.get_attendance_events()
    
    # Шаг 3: Вывод отчета
    reader.print_attendance_report(events)
    
    print("\n" + "="*80)
    print("Готово!")
    print("="*80)


if __name__ == "__main__":
    main()
