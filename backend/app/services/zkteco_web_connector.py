"""
ZKTeco Web Connector - Integration via device web interface (HTTP)
More stable than pyzk protocol for SA40 devices
Based on experience from docs/zkteco_web_connector.py
"""
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import requests
import structlog

logger = structlog.get_logger()


@dataclass
class AttendanceLog:
    pin: str
    timestamp: str  # YYYY-MM-DD HH:MM:SS
    name: str = ""
    status: Optional[str] = None
    verification: Optional[str] = None
    device_sn: str = ""


class ZktecoWebConnector:
    """
    Connector via device built-in web server (port 80)
    More stable than pyzk protocol for SA40 devices
    
    Workflow:
      1) GET / (get SessionID cookie)
      2) GET /csl/login
      3) POST /csl/check (username/userpwd)
      4) GET /csl/download (get user list, paginated)
      5) POST /csl/query?action=run (get attendance logs)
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
        """Login to device web interface"""
        try:
            # 1) Get SessionID cookie
            self.session.get(self._url("/"), timeout=self.timeout)
            # 2) Login page
            self.session.get(self._url("/csl/login"), timeout=self.timeout)
            # 3) Login POST
            r = self.session.post(
                self._url("/csl/check"),
                data={"username": self.username, "userpwd": self.password},
                timeout=self.timeout,
            )
            if r.status_code != 200:
                return False, f"HTTP login failed: {r.status_code}"
            return True, None
        except Exception as e:
            logger.error("Web login error", error=str(e))
            return False, f"Web login error: {str(e)}"
    
    def list_uids(self) -> Tuple[List[str], Optional[str]]:
        """
        Get list of user UIDs (paginated, usually 20 per page)
        CRITICAL: Must iterate through all pages to get complete list
        """
        try:
            seen = set()
            ordered: List[str] = []
            
            first = 0
            page_size = 20
            for _ in range(50):  # Protection against infinite loop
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
                
                # If no new UIDs on page, stop
                if new_on_page == 0:
                    break
                
                first += page_size
            
            logger.info("Listed UIDs", count=len(ordered))
            return ordered, None
        except Exception as e:
            logger.error("UID list error", error=str(e))
            return [], f"UID list error: {str(e)}"
    
    def list_users_overview(self) -> Tuple[List[Dict[str, str]], Optional[str]]:
        """
        Get user list with details (paginated)
        Returns: [{uid, pin, name}, ...]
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
                    # Expected: [checkbox, ID Number, Name, Card, Group, Privilege]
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
            logger.error("User list parse error", error=str(e))
            return [], f"User list parse error: {str(e)}"
    
    def get_next_pin(self) -> Tuple[Optional[str], Optional[str]]:
        """Calculate next PIN (ID Number) = max(pin)+1"""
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
        Fetch attendance logs from /csl/query?action=run
        Table: Date | ID Number | Name | Time | Status | Verification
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
                    "uid": uids,  # requests will send as repeated uid=...
                },
                timeout=max(self.timeout, 20),
            )
            if r.status_code != 200:
                return [], f"Query failed: HTTP {r.status_code}"
            
            html = r.text
            # Find <tr ...> ... </tr> rows except header
            rows = re.findall(r"<tr[^>]*>\s*(.*?)\s*</tr>", html, flags=re.IGNORECASE | re.DOTALL)
            logs: List[AttendanceLog] = []
            for row in rows:
                cols = re.findall(r"<td[^>]*>\s*(.*?)\s*</td>", row, flags=re.IGNORECASE | re.DOTALL)
                # Header row has 6 columns but with names; skip
                if len(cols) != 6:
                    continue
                # Clean HTML entities/tags
                cols = [re.sub(r"<[^>]+>", "", c).replace("&nbsp;", " ").strip() for c in cols]
                if cols[0].lower() == "date":
                    continue
                
                date_s, pin, name, time_s, status_s, ver_s = cols
                # Time can be HH:MM:SS or HH:MM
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
            
            logger.info("Fetched attendance logs", count=len(logs), sdate=sdate, edate=edate)
            return logs, None
        except Exception as e:
            logger.error("Query parse error", error=str(e))
            return [], f"Query parse error: {str(e)}"
    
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
        Create user on device via /csl/user?action=save&id=add
        Returns (ok, message)
        """
        try:
            # Add page (sometimes needed for state initialization)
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
            
            # Response usually: <script>alert(' Set Successfully!');...</script>
            txt = r.text or ""
            m = re.search(r"alert\\('([^']*)'\\)", txt, flags=re.IGNORECASE)
            if m:
                msg = m.group(1).strip()
                # Variants: "  Set Successfully!" or "Failed:Error Input!"
                if "success" in msg.lower():
                    logger.info("User created successfully", pin=pin, name=name)
                    return True, msg
                return False, msg
            
            # Fallback by content
            if "Set Successfully" in txt:
                return True, "Set Successfully!"
            if "Failed" in txt or "Error" in txt:
                return False, "Failed"
            
            return False, "Unknown device response when creating user"
        except Exception as e:
            logger.error("Create user error", error=str(e))
            return False, f"Create user error: {str(e)}"
    
    def start_realtime_monitor(self) -> Tuple[bool, Optional[str]]:
        """Start realtime monitor on device (some firmware requires this before reading RTData)"""
        try:
            r = self.session.get(self._url("/form/RealTime"), timeout=self.timeout)
            if r.status_code != 200:
                return False, f"Realtime start failed: HTTP {r.status_code}"
            return True, None
        except Exception as e:
            return False, f"Realtime start error: {str(e)}"
    
    def fetch_realtime_events(self) -> Tuple[List[AttendanceLog], Optional[str]]:
        """
        Read /form/RTData - latest events (real "differential" option)
        Table: ID Number | Name | Date | Time | Verification | Status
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
                # Header row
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
            logger.error("RTData parse error", error=str(e))
            return [], f"RTData parse error: {str(e)}"
