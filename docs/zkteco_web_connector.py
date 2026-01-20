import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import requests


@dataclass
class AttendanceLog:
    pin: str
    timestamp: str  # YYYY-MM-DD HH:MM:SS (sec can be 00 if not provided)
    name: str = ""
    status: Optional[str] = None
    verification: Optional[str] = None
    device_sn: str = ""


class ZktecoWebConnector:
    """
    Коннектор через встроенный веб-сервер устройства (порт 80), когда pyzk не подходит/зависает.
    Логика:
      1) GET / (получить SessionID cookie)
      2) GET /csl/login
      3) POST /csl/check (username/userpwd)
      4) GET /csl/download (получить список uid)
      5) POST /csl/query?action=run (получить таблицу логов)
    """

    def __init__(self, base_url: str, username: str, password: str, timeout: int = 10):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout
        self.session = requests.Session()

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    def login(self) -> Tuple[bool, Optional[str]]:
        try:
            # 1) получить SessionID
            self.session.get(self._url("/"), timeout=self.timeout)
            # 2) login page
            self.session.get(self._url("/csl/login"), timeout=self.timeout)
            # 3) login post
            r = self.session.post(
                self._url("/csl/check"),
                data={"username": self.username, "userpwd": self.password},
                timeout=self.timeout,
            )
            if r.status_code != 200:
                return False, f"HTTP login failed: {r.status_code}"
            return True, None
        except Exception as e:
            return False, f"Web login error: {str(e)}"

    def create_user(
        self,
        pin: str,
        name: str,
        card: str = "0",
        password: str = "",
        privilege: str = "0",
        group: str = "1",
        use_group_tz: str = "0",
        tz1: str = "0",
        tz2: str = "0",
        tz3: str = "0",
        dpm: str = "0",
    ) -> Tuple[bool, str]:
        """
        Создаёт пользователя на устройстве через /csl/user?action=save&id=add.
        Возвращает (ok, message).
        """
        try:
            # Страница add (иногда нужна для инициализации состояния)
            self.session.get(self._url("/csl/user?action=add"), timeout=self.timeout)

            data = {
                "upin": "NULL",
                "upin2": str(pin),
                "uname": str(name),
                "ucard": str(card) if card is not None else "0",
                "upwd": str(password) if password is not None else "",
                "uprivilege": str(privilege),
                "ugroup": str(group),
                "usegrouptz": str(use_group_tz),
                "utz1": str(tz1),
                "utz2": str(tz2),
                "utz3": str(tz3),
                "udpm": str(dpm),
            }

            r = self.session.post(
                self._url("/csl/user?action=save&id=add"),
                data=data,
                timeout=max(self.timeout, 15),
            )

            # Ответ обычно: <script>alert(' Set Successfully!');...</script>
            txt = r.text or ""
            m = re.search(r"alert\\('([^']*)'\\)", txt, flags=re.IGNORECASE)
            if m:
                msg = m.group(1).strip()
                # Варианты: "  Set Successfully!" или "Failed:Error Input!"
                if "success" in msg.lower():
                    return True, msg
                return False, msg

            # Фоллбек по содержимому
            if "Set Successfully" in txt:
                return True, "Set Successfully!"
            if "Failed" in txt or "Error" in txt:
                return False, "Failed"

            return False, "Неизвестный ответ устройства при создании пользователя"
        except Exception as e:
            return False, f"Create user error: {str(e)}"

    def list_uids(self) -> Tuple[List[str], Optional[str]]:
        try:
            # Страница /csl/download постраничная (обычно по 20 пользователей).
            # Будем листать, пока не перестанут появляться новые uid.
            seen = set()
            ordered: List[str] = []

            first = 0
            page_size = 20
            for _ in range(50):  # защита от бесконечного цикла
                url = self._url("/csl/download") + f"?first={first}&last={first + page_size}"
                r = self.session.get(url, timeout=self.timeout)
                if r.status_code != 200:
                    return [], f"UID list failed: HTTP {r.status_code}"

                page_uids = re.findall(r"name=uid\s+value=(\d+)", r.text, flags=re.IGNORECASE)
                new_on_page = 0
                for u in page_uids:
                    if u not in seen:
                        seen.add(u)
                        ordered.append(u)
                        new_on_page += 1

                # если на странице нет новых uid — дальше смысла нет
                if new_on_page == 0:
                    break

                # следующая страница
                first += page_size

            return ordered, None
        except Exception as e:
            return [], f"UID list error: {str(e)}"

    def list_users_overview(self) -> Tuple[List[Dict[str, str]], Optional[str]]:
        """
        Возвращает список пользователей с /csl/download (постранично):
        [{uid, pin, name}, ...]
        где uid = внутренний id (value=...), pin = ID Number, name = Name.
        """
        try:
            users: List[Dict[str, str]] = []
            seen_uid = set()

            first = 0
            page_size = 20
            for _ in range(50):
                url = self._url("/csl/download") + f"?first={first}&last={first + page_size}"
                r = self.session.get(url, timeout=self.timeout)
                if r.status_code != 200:
                    return [], f"User list failed: HTTP {r.status_code}"

                html = r.text or ""
                rows = re.findall(r"<tr[^>]*>\s*(.*?)\s*</tr>", html, flags=re.IGNORECASE | re.DOTALL)
                new_on_page = 0

                for row in rows:
                    if "name=uid" not in row.lower():
                        continue
                    uid_m = re.search(r"name=uid\s+value=(\d+)", row, flags=re.IGNORECASE)
                    if not uid_m:
                        continue
                    uid = uid_m.group(1)
                    if uid in seen_uid:
                        continue

                    cols = re.findall(r"<td[^>]*>\s*(.*?)\s*</td>", row, flags=re.IGNORECASE | re.DOTALL)
                    cols = [re.sub(r"<[^>]+>", "", c).replace("&nbsp;", " ").strip() for c in cols]
                    # ожидаем: [checkbox, ID Number, Name, Card, Group, Privilege]
                    if len(cols) < 3:
                        continue
                    pin = cols[1]
                    name = cols[2]

                    users.append({"uid": uid, "pin": pin, "name": name})
                    seen_uid.add(uid)
                    new_on_page += 1

                if new_on_page == 0:
                    break
                first += page_size

            return users, None
        except Exception as e:
            return [], f"User list parse error: {str(e)}"

    def get_next_pin(self) -> Tuple[Optional[str], Optional[str]]:
        """Вычислить следующий PIN (ID Number) = max(pin)+1 по списку пользователей устройства."""
        users, err = self.list_users_overview()
        if err:
            return None, err
        max_pin = 0
        for u in users:
            p = (u.get("pin") or "").strip()
            if p.isdigit():
                max_pin = max(max_pin, int(p))
        return str(max_pin + 1), None

    def fetch_attendance(
        self,
        sdate: str,
        edate: str,
        uids: List[str],
    ) -> Tuple[List[AttendanceLog], Optional[str]]:
        """
        Возвращает логи из /csl/query?action=run
        Таблица: Date | ID Number | Name | Time | Status | Verification
        """
        try:
            if not uids:
                return [], "UID list is empty"

            r = self.session.post(
                self._url("/csl/query?action=run"),
                data={
                    "sdate": sdate,
                    "edate": edate,
                    "period": "0",
                    "uid": uids,  # requests отправит как повторяющиеся uid=...
                },
                timeout=max(self.timeout, 20),
            )
            if r.status_code != 200:
                return [], f"Query failed: HTTP {r.status_code}"

            html = r.text
            # Находим строки <tr ...> ... </tr> кроме заголовка
            rows = re.findall(r"<tr[^>]*>\s*(.*?)\s*</tr>", html, flags=re.IGNORECASE | re.DOTALL)
            logs: List[AttendanceLog] = []
            for row in rows:
                cols = re.findall(r"<td[^>]*>\s*(.*?)\s*</td>", row, flags=re.IGNORECASE | re.DOTALL)
                # header row имеет 6 колонок, но по названиям; пропускаем
                if len(cols) != 6:
                    continue
                # чистим html entities / теги
                cols = [re.sub(r"<[^>]+>", "", c).replace("&nbsp;", " ").strip() for c in cols]
                if cols[0].lower() == "date":
                    continue

                date_s, pin, name, time_s, status_s, ver_s = cols
                # time может быть HH:MM:SS или HH:MM
                if len(time_s) == 5:
                    time_s = time_s + ":00"
                ts = f"{date_s} {time_s}"
                logs.append(
                    AttendanceLog(
                        pin=str(pin),
                        name=str(name),
                        timestamp=ts,
                        status=status_s if status_s else None,
                        verification=ver_s if ver_s else None,
                        device_sn="",
                    )
                )

            return logs, None
        except Exception as e:
            return [], f"Query parse error: {str(e)}"

    def start_realtime_monitor(self) -> Tuple[bool, Optional[str]]:
        """Запускает realtime monitor на устройстве (некоторые прошивки требуют этого перед чтением RTData)."""
        try:
            r = self.session.get(self._url("/form/RealTime"), timeout=self.timeout)
            if r.status_code != 200:
                return False, f"Realtime start failed: HTTP {r.status_code}"
            return True, None
        except Exception as e:
            return False, f"Realtime start error: {str(e)}"

    def fetch_realtime_events(self) -> Tuple[List[AttendanceLog], Optional[str]]:
        """
        Читает /form/RTData — последние события (реальный “разностный” вариант).
        Таблица: ID Number | Name | Date | Time | Verification | Status
        """
        try:
            r = self.session.get(self._url("/form/RTData"), timeout=max(self.timeout, 10))
            if r.status_code != 200:
                return [], f"RTData failed: HTTP {r.status_code}"

            html = r.text
            rows = re.findall(r"<tr[^>]*>\s*(.*?)\s*</tr>", html, flags=re.IGNORECASE | re.DOTALL)
            logs: List[AttendanceLog] = []
            for row in rows:
                cols = re.findall(r"<td[^>]*>\s*(.*?)\s*</td>", row, flags=re.IGNORECASE | re.DOTALL)
                if len(cols) != 6:
                    continue
                cols = [re.sub(r"<[^>]+>", "", c).replace("&nbsp;", " ").strip() for c in cols]
                # header row
                if cols[0].lower().endswith("id number") or cols[0].lower() == "id number":
                    continue
                pin, name, date_s, time_s, ver_s, status_s = cols
                if not pin or not date_s or not time_s:
                    continue
                if len(time_s) == 5:
                    time_s = time_s + ":00"
                ts = f"{date_s} {time_s}"
                logs.append(
                    AttendanceLog(
                        pin=str(pin),
                        name=str(name),
                        timestamp=ts,
                        status=status_s if status_s else None,
                        verification=ver_s if ver_s else None,
                        device_sn="",
                    )
                )
            return logs, None
        except Exception as e:
            return [], f"RTData parse error: {str(e)}"


