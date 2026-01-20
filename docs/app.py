from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from datetime import datetime
import sqlite3
import os
import time
import uuid
import multiprocessing as mp

from zkteco_connector import ZktecoConnector
from zkteco_web_connector import ZktecoWebConnector

app = Flask(__name__)
CORS(app)

# Отключаем кеширование статики в dev, чтобы не мешало при правках
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

# Настройки устройства
DEVICE_IP = "192.168.11.148"
DEVICE_USER = "3868"
DEVICE_PASS = "3868"
DEVICE_PORT = 4370
DEVICE_WEB_URL = f"http://{DEVICE_IP}"

# Инициализация коннектора
zkteco = ZktecoConnector(DEVICE_IP, DEVICE_PORT, DEVICE_USER, DEVICE_PASS)

# =========================
# Background sync job state
# =========================
SYNC_TIMEOUT_SECONDS = 45
_sync_job = {
    "job_id": None,
    "status": "idle",  # idle|running|done|error
    "started_at": None,
    "started_at_mono": None,
    "finished_at": None,
    "result": None,  # dict
}
_sync_proc = None
_sync_queue = None


def _sync_worker(device_ip: str, device_port: int, device_user: str, device_pass: str, out_queue):
    """
    Отдельный процесс, чтобы синхронизация не могла "повесить" Flask.
    Возвращает результат через multiprocessing.Queue.
    """
    try:
        from zkteco_connector import ZktecoConnector
        import sqlite3

        device_id = f"{device_ip}:{device_port}"

        # Читаем маркер последней синхронизации (для разностного обновления)
        last_ts = None
        try:
            conn_state = sqlite3.connect("attendance.db")
            c_state = conn_state.cursor()
            c_state.execute("SELECT last_timestamp FROM sync_state WHERE device_id = ?", (device_id,))
            row = c_state.fetchone()
            last_ts = row[0] if row else None
            conn_state.close()
        except Exception:
            # если таблицы ещё нет или другая ошибка — считаем как первый запуск
            last_ts = None

        # 1) Сначала пробуем через веб-интерфейс (на практике для SA40 часто стабильнее).
        # Для "только новые" лучше использовать realtime-буфер RTData.
        web = ZktecoWebConnector(base_url=f"http://{device_ip}", username=device_user, password=device_pass, timeout=10)
        ok, web_err = web.login()

        device_logs = []
        error_msg = None

        if ok:
            # 1) История за сегодня/с last_ts (это то, что пользователь ожидает увидеть как "последние записи")
            uids, uid_err = web.list_uids()
            if uid_err:
                error_msg = uid_err
            else:
                if last_ts and len(last_ts) >= 10:
                    sdate = last_ts[:10]
                else:
                    sdate = datetime.now().strftime("%Y-%m-%d")
                edate = datetime.now().strftime("%Y-%m-%d")

                logs, q_err = web.fetch_attendance(sdate=sdate, edate=edate, uids=uids)
                if q_err:
                    error_msg = q_err
                else:
                    for x in logs:
                        device_logs.append(
                            {
                                "pin": x.pin,
                                "name": getattr(x, "name", ""),
                                "timestamp": x.timestamp,
                                "status": x.status,
                                "device_sn": x.device_sn,
                            }
                        )

            # 2) Если история пустая — fallback на realtime буфер
            if not error_msg and not device_logs:
                _ok_rt, _rt_err = web.start_realtime_monitor()
                collected = []
                rt_err = None
                for _ in range(10):  # ~20 секунд (10 * 2s)
                    logs, rt_err = web.fetch_realtime_events()
                    if rt_err:
                        break
                    if logs:
                        collected = logs
                        break
                    time.sleep(2)
                if rt_err:
                    error_msg = rt_err
                else:
                    for x in collected:
                        device_logs.append(
                            {
                                "pin": x.pin,
                                "name": getattr(x, "name", ""),
                                "timestamp": x.timestamp,
                                "status": x.status,
                                "device_sn": x.device_sn,
                            }
                        )
        else:
            # 2) Фоллбек на pyzk (если web login не работает)
            z = ZktecoConnector(device_ip, device_port, device_user, device_pass)
            device_logs, error_msg = z.get_attendance_logs()

        if error_msg:
            out_queue.put({"success": False, "error": error_msg})
            return

        if not device_logs:
            out_queue.put(
                {
                    "success": True,
                    "new_records": 0,
                    "skipped_records": 0,
                    "total_processed": 0,
                    "device_id": device_id,
                    "last_timestamp_before": last_ts,
                    "last_timestamp_after": last_ts,
                    "message": "На устройстве нет логов.",
                }
            )
            return

        # Максимальный timestamp на устройстве (чтобы сдвигать курсор даже если вставок не было)
        max_ts_all = None
        for x in device_logs:
            ts = x.get("timestamp")
            if ts and (max_ts_all is None or ts > max_ts_all):
                max_ts_all = ts

        # Разностная вставка: вставляем только записи >= last_ts (чтобы не пропустить одинаковые timestamps)
        # Но при этом можем ДОзаполнить имя для уже существующих строк за текущий день.
        logs_for_insert = device_logs
        if last_ts:
            logs_for_insert = [x for x in device_logs if x.get("timestamp") and x["timestamp"] >= last_ts]

        conn = sqlite3.connect("attendance.db")
        c = conn.cursor()

        new_records = 0
        skipped_records = 0
        updated_names = 0

        for log in logs_for_insert:
            try:
                c.execute(
                    """
                    INSERT OR IGNORE INTO logs (pin, name, timestamp, status, device_sn)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (log["pin"], log.get("name"), log["timestamp"], log.get("status"), log.get("device_sn", "")),
                )
                if c.rowcount == 1:
                    new_records += 1
                else:
                    skipped_records += 1
            except Exception:
                skipped_records += 1

        # Дозаполняем имя в уже существующих строках за этот диапазон (если было NULL/пусто)
        for log in device_logs:
            try:
                nm = (log.get("name") or "").strip()
                if not nm:
                    continue
                c.execute(
                    """
                    UPDATE logs
                    SET name = ?
                    WHERE pin = ? AND timestamp = ? AND (name IS NULL OR name = '')
                    """,
                    (nm, log["pin"], log["timestamp"]),
                )
                if c.rowcount == 1:
                    updated_names += 1
            except Exception:
                pass

        # Обновляем sync_state курсор до max_ts_all (если он определён)
        last_ts_after = last_ts
        try:
            if max_ts_all:
                c.execute(
                    """
                    INSERT INTO sync_state (device_id, last_timestamp)
                    VALUES (?, ?)
                    ON CONFLICT(device_id) DO UPDATE SET last_timestamp=excluded.last_timestamp, updated_at=CURRENT_TIMESTAMP
                    """,
                    (device_id, max_ts_all),
                )
                last_ts_after = max_ts_all
        except Exception:
            # не мешаем синхронизации, даже если state не удалось обновить
            last_ts_after = last_ts

        conn.commit()
        conn.close()

        out_queue.put(
            {
                "success": True,
                "new_records": new_records,
                "skipped_records": skipped_records,
                "total_processed": len(device_logs),
                "device_id": device_id,
                "last_timestamp_before": last_ts,
                "last_timestamp_after": last_ts_after,
                "updated_names": updated_names,
            }
        )
    except Exception as e:
        out_queue.put({"success": False, "error": f"Ошибка sync worker: {str(e)}"})


def _sync_poll_and_update_state():
    """Проверяет состояние фонового процесса, таймаут, читает результат из очереди."""
    global _sync_proc, _sync_queue

    if _sync_job["status"] != "running" or _sync_proc is None:
        return

    # Таймаут
    started_mono = _sync_job.get("started_at_mono")
    if started_mono is None:
        started_mono = time.monotonic()
        _sync_job["started_at_mono"] = started_mono

    if time.monotonic() - started_mono > SYNC_TIMEOUT_SECONDS:
        try:
            _sync_proc.terminate()
        except Exception:
            pass
        _sync_job["status"] = "error"
        _sync_job["finished_at"] = time.time()
        _sync_job["result"] = {
            "success": False,
            "error": f"Синхронизация превысила лимит {SYNC_TIMEOUT_SECONDS} сек и была остановлена. Возможно устройство отвечает слишком долго или несовместим протокол.",
        }
        _sync_proc = None
        _sync_queue = None
        return

    # Если процесс завершился — читаем результат
    if not _sync_proc.is_alive():
        try:
            if _sync_queue is not None and not _sync_queue.empty():
                res = _sync_queue.get_nowait()
            else:
                res = {"success": False, "error": "Синхронизация завершилась без результата."}
        except Exception:
            res = {"success": False, "error": "Не удалось прочитать результат синхронизации."}

        _sync_job["finished_at"] = time.time()
        _sync_job["result"] = res
        _sync_job["status"] = "done" if res.get("success") else "error"
        _sync_proc = None
        _sync_queue = None

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pin TEXT NOT NULL,
            name TEXT,
            timestamp TEXT NOT NULL,
            status INTEGER,
            device_sn TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(pin, timestamp)
        )
    ''')
    # Миграция для уже существующей БД (если колонка name отсутствует)
    try:
        c.execute("ALTER TABLE logs ADD COLUMN name TEXT")
    except Exception:
        pass

    c.execute('''
        CREATE TABLE IF NOT EXISTS sync_state (
            device_id TEXT PRIMARY KEY,
            last_timestamp TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/logs', methods=['GET'])
def get_logs():
    """Получить все логи из базы данных"""
    try:
        conn = sqlite3.connect('attendance.db')
        c = conn.cursor()
        
        # Параметры пагинации
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 100, type=int)
        offset = (page - 1) * per_page
        
        # Получить общее количество
        c.execute('SELECT COUNT(*) FROM logs')
        total = c.fetchone()[0]
        
        # Получить логи с сортировкой по дате (новые первыми)
        c.execute('''
            SELECT id, pin, name, timestamp, status, device_sn
            FROM logs
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        ''', (per_page, offset))
        
        logs = []
        for row in c.fetchall():
            logs.append({
                'id': row[0],
                'pin': row[1],
                'name': row[2],
                'timestamp': row[3],
                'status': row[4],
                'device_sn': row[5]
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'logs': logs,
            'total': total,
            'page': page,
            'per_page': per_page
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/logs', methods=['POST'])
def add_log():
    """Добавить запись вручную (для ручного ввода/коррекции)."""
    try:
        payload = request.get_json(force=True, silent=True) or {}
        pin = str(payload.get("pin", "")).strip()
        name = str(payload.get("name", "")).strip()
        timestamp = str(payload.get("timestamp", "")).strip()
        status = payload.get("status")

        if not pin:
            return jsonify({"success": False, "error": "Поле PIN обязательно."}), 400
        if not timestamp:
            return jsonify({"success": False, "error": "Поле Дата/время обязательно."}), 400

        # Валидация формата времени: 'YYYY-MM-DD HH:MM' или 'YYYY-MM-DD HH:MM:SS'
        try:
            dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            try:
                dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M")
                timestamp = dt.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                return jsonify(
                    {
                        "success": False,
                        "error": "Неверный формат даты. Нужно: YYYY-MM-DD HH:MM или YYYY-MM-DD HH:MM:SS",
                    }
                ), 400

        conn = sqlite3.connect("attendance.db")
        c = conn.cursor()
        c.execute(
            """
            INSERT OR IGNORE INTO logs (pin, name, timestamp, status, device_sn)
            VALUES (?, ?, ?, ?, ?)
            """,
            (pin, name if name else None, timestamp, status, "MANUAL"),
        )
        conn.commit()
        inserted = c.rowcount == 1
        conn.close()

        if not inserted:
            return jsonify(
                {
                    "success": False,
                    "error": "Запись не сохранена: дубликат (PIN + timestamp уже существует).",
                }
            ), 409

        return jsonify({"success": True, "message": "Сохранено"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/users', methods=['POST'])
def add_user_to_device():
    """Добавить нового пользователя на устройство (PIN/Имя), чтобы затем добавить отпечатки на терминале."""
    try:
        payload = request.get_json(force=True, silent=True) or {}
        pin = str(payload.get("pin", "")).strip()
        name = str(payload.get("name", "")).strip()
        card = str(payload.get("card", "")).strip() or "0"
        privilege = str(payload.get("privilege", "0")).strip() or "0"
        group = str(payload.get("group", "1")).strip() or "1"

        if not name:
            return jsonify({"success": False, "error": "Поле Имя обязательно."}), 400

        web = ZktecoWebConnector(base_url=DEVICE_WEB_URL, username=DEVICE_USER, password=DEVICE_PASS, timeout=10)
        ok, err = web.login()
        if not ok:
            return jsonify({"success": False, "error": err or "Не удалось войти в веб-интерфейс устройства"}), 500

        # Если PIN не задан — подбираем следующий (max+1)
        if not pin:
            next_pin, pin_err = web.get_next_pin()
            if pin_err:
                return jsonify({"success": False, "error": pin_err}), 500
            pin = next_pin or ""

        if not pin or not pin.isdigit():
            return jsonify({"success": False, "error": "PIN должен быть числом. Оставьте пустым для автоподбора."}), 400
        if len(pin) > 9:
            return jsonify({"success": False, "error": "PIN должен быть не длиннее 9 цифр."}), 400

        created, msg = web.create_user(
            pin=pin,
            name=name,
            card=card,
            password="",  # пароль не требуется по вашему сценарию
            privilege=privilege,
            group=group,
        )

        if created:
            return jsonify({"success": True, "message": f"Пользователь создан на устройстве: {msg}", "pin": pin, "name": name})
        return jsonify({"success": False, "error": msg}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/users/next-pin', methods=['GET'])
def get_next_pin():
    """Получить следующий PIN (max+1) с устройства."""
    try:
        web = ZktecoWebConnector(base_url=DEVICE_WEB_URL, username=DEVICE_USER, password=DEVICE_PASS, timeout=10)
        ok, err = web.login()
        if not ok:
            return jsonify({"success": False, "error": err or "Не удалось войти в веб-интерфейс устройства"}), 500
        pin, pin_err = web.get_next_pin()
        if pin_err:
            return jsonify({"success": False, "error": pin_err}), 500
        return jsonify({"success": True, "pin": pin})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/sync', methods=['POST'])
def sync_logs():
    """Запустить синхронизацию в фоне (быстрый ответ, без зависаний)."""
    global _sync_proc, _sync_queue

    # Обновим состояние, если прошлый job уже завершился
    _sync_poll_and_update_state()

    if _sync_job["status"] == "running":
        return jsonify(
            {
                "success": True,
                "status": "running",
                "job_id": _sync_job["job_id"],
                "message": "Синхронизация уже выполняется",
            }
        ), 202

    # Стартуем новый job
    _sync_job["job_id"] = str(uuid.uuid4())
    _sync_job["status"] = "running"
    _sync_job["started_at"] = time.time()
    _sync_job["started_at_mono"] = time.monotonic()
    _sync_job["finished_at"] = None
    _sync_job["result"] = None

    ctx = mp.get_context("spawn")
    _sync_queue = ctx.Queue()
    _sync_proc = ctx.Process(
        target=_sync_worker,
        args=(DEVICE_IP, DEVICE_PORT, DEVICE_USER, DEVICE_PASS, _sync_queue),
        daemon=True,
    )
    _sync_proc.start()

    return jsonify({"success": True, "status": "started", "job_id": _sync_job["job_id"]}), 202


@app.route('/api/sync/status', methods=['GET'])
def sync_status():
    """Статус синхронизации (polling)."""
    _sync_poll_and_update_state()

    payload = {
        "success": True,
        "job_id": _sync_job["job_id"],
        "status": _sync_job["status"],
        "started_at": _sync_job["started_at"],
        "started_at_mono": _sync_job.get("started_at_mono"),
        "finished_at": _sync_job["finished_at"],
        "timeout_seconds": SYNC_TIMEOUT_SECONDS,
    }
    if _sync_job["result"] is not None:
        payload["result"] = _sync_job["result"]
    return jsonify(payload)

if __name__ == '__main__':
    init_db()
    # Важно: без reloader, иначе на Windows multiprocessing + debug может запускать всё дважды
    mp.freeze_support()
    app.run(debug=False, host='0.0.0.0', port=5001, use_reloader=False)

