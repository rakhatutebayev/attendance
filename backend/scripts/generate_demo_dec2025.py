"""
Generate demo attendance transactions + permission documents for December 2025
for the first 3 employees (by id).

What it creates:
 - AttendanceTransaction punches (IN + OUT) for each day of Dec 2025
 - Some days with late check-in (Late minutes)
 - Runs timesheet calculation for Dec 2025 for those employees

Run:
  cd backend
  source venv/bin/activate
  python scripts/generate_demo_dec2025.py
"""

from __future__ import annotations

import asyncio
import hashlib
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

import pytz

from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import Base, SessionLocal, engine
from app.models.attendance import AttendanceTransaction
from app.models.device import Device
from app.models.employee import Employee
from app.models.policy import Policy
from app.models.user import User
from app.services.timesheet_service import TimesheetCalculationService


DUBAI_TZ = pytz.timezone("Asia/Dubai")
START = date(2025, 12, 1)
END = date(2025, 12, 31)


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _parse_hhmm(s: str, default: str) -> Tuple[int, int]:
    v = (s or "").strip() or default
    hh, mm = v.split(":")
    return int(hh), int(mm)


def _ensure_default_shift_policy(db) -> Policy:
    pol = (
        db.query(Policy)
        .filter(Policy.policy_type == "SHIFT", Policy.is_default == True, Policy.is_active == True)  # noqa: E712
        .first()
    )
    if pol:
        return pol

    pol = Policy(
        name="Default Shift Policy",
        policy_type="SHIFT",
        config={
            "working_hours_per_day": 8,
            "weekend_days": ["Friday", "Saturday"],
            "rounding_minutes": 15,
            "work_start_time": "09:00",
            "work_end_time": "17:00",
            "night_shift_start": "22:00",
            "night_shift_end": "06:00",
        },
        is_active=True,
        is_default=True,
    )
    db.add(pol)
    db.commit()
    db.refresh(pol)
    return pol


def _get_admin_user(db) -> Optional[User]:
    return db.query(User).filter(User.username == "admin").first()


def _get_device(db) -> Tuple[str, Optional[int]]:
    dev = db.query(Device).order_by(Device.id.asc()).first()
    if dev:
        return dev.serial_number, dev.id
    return "DEMO-DEVICE", None


@dataclass(frozen=True)
class DayPattern:
    late_minutes: int = 0


def _pattern_for_day(day: int, emp_index: int) -> DayPattern:
    """
    Deterministic pattern:
    - late: a few days per month (different per employee)
    - permission: some days 1h, some days 2h
    """
    # Late days
    late_days = {3, 8, 13, 18, 23, 28}
    late = 0
    if day in late_days:
        late = 10 + emp_index * 10  # 10/20/30 minutes
    return DayPattern(late_minutes=late)


def _create_punch(
    db,
    employee: Employee,
    device_sn: str,
    device_id: Optional[int],
    punch_dt: datetime,
    punch_kind: str,
) -> bool:
    # Deterministic hash to avoid duplicates on re-run
    h = _sha256(f"synthetic|{device_sn}|{employee.employee_code}|{punch_dt.isoformat()}|{punch_kind}")

    exists = db.query(AttendanceTransaction).filter(AttendanceTransaction.transaction_hash == h).first()
    if exists:
        return False

    txn = AttendanceTransaction(
        employee_code=employee.employee_code,
        device_sn=device_sn,
        punch_time=punch_dt,
        verify_type=0,
        raw_payload={
            "synthetic": True,
            "kind": punch_kind,
            "name": employee.display_name,
            "status": "OK",
        },
        transaction_hash=h,
        ingestion_method="SYNTH",
        employee_id=employee.id,
        device_id=device_id,
    )
    db.add(txn)
    return True


async def _recalculate_timesheets(db, employee_ids: List[int]) -> None:
    svc = TimesheetCalculationService(db)
    for emp_id in employee_ids:
        await svc.calculate_period(emp_id, START, END)


def main() -> None:
    # Ensure tables exist (dev/sqlite)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        employees = db.query(Employee).order_by(Employee.id.asc()).limit(3).all()
        if len(employees) < 1:
            print("No employees found.")
            return

        admin = _get_admin_user(db)
        admin_id = admin.id if admin else None

        shift_pol = _ensure_default_shift_policy(db)
        cfg = shift_pol.config if isinstance(shift_pol.config, dict) else {}
        sh, sm = _parse_hhmm(cfg.get("work_start_time"), "09:00")
        eh, em = _parse_hhmm(cfg.get("work_end_time"), "17:00")

        device_sn, device_id = _get_device(db)

        created_txn = 0
        for emp_index, emp in enumerate(employees):
            cur = START
            while cur <= END:
                pat = _pattern_for_day(cur.day, emp_index)

                check_in = datetime.combine(cur, time(sh, sm)).replace(tzinfo=DUBAI_TZ) + timedelta(
                    minutes=pat.late_minutes
                )
                check_out = datetime.combine(cur, time(eh, em)).replace(tzinfo=DUBAI_TZ)
                if check_out <= check_in:
                    check_out = check_in + timedelta(hours=8)

                if _create_punch(db, emp, device_sn, device_id, check_in, "IN"):
                    created_txn += 1
                if _create_punch(db, emp, device_sn, device_id, check_out, "OUT"):
                    created_txn += 1

                cur += timedelta(days=1)

        db.commit()

        # Recalculate timesheets so UI shows daily/monthly data
        asyncio.run(_recalculate_timesheets(db, [e.id for e in employees]))

        print(
            "Synthetic data generated",
            {
                "employees": [e.employee_code for e in employees],
                "date_range": f"{START.isoformat()}..{END.isoformat()}",
                "device_sn": device_sn,
                "transactions_created": created_txn,
            },
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()

