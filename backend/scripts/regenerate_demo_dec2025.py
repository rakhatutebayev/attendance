"""
Regenerate demo attendance transactions for December 2025 (more realistic).

What it does (DESTRUCTIVE):
 - Deletes ALL rows from attendance_transactions
 - Deletes ALL rows from daily_timesheets and monthly_timesheets (to avoid stale calculations)
 - Recreates punches for the first 3 employees for Dec 2025
   - "On-time" days: check-in/out varies by ±5/10/15 minutes
   - Late days: check-in later (30/45/60 minutes)
   - Overtime days: check-out later by +1h/+2h/+3h (and small jitter)
 - Recalculates timesheets for Dec 2025 for those employees

Run:
  cd backend
  source venv/bin/activate
  python scripts/regenerate_demo_dec2025.py
"""

from __future__ import annotations

import asyncio
import hashlib
import random
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pytz
from sqlalchemy import text

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.models.attendance import AttendanceTransaction  # noqa: E402
from app.models.device import Device  # noqa: E402
from app.models.employee import Employee  # noqa: E402
from app.models.policy import Policy  # noqa: E402
from app.models.timesheet import DailyTimesheet, MonthlyTimesheet  # noqa: E402
from app.services.timesheet_service import TimesheetCalculationService  # noqa: E402


DUBAI_TZ = pytz.timezone("Asia/Dubai")
START = date(2025, 12, 1)
END = date(2025, 12, 31)


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _parse_hhmm(s: Optional[str], default: str) -> Tuple[int, int]:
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
            "work_end_time": "18:00",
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


def _get_device(db) -> Tuple[str, Optional[int]]:
    dev = db.query(Device).order_by(Device.id.asc()).first()
    if dev:
        return dev.serial_number, dev.id
    return "DEMO-DEVICE", None


def _create_punch(
    db,
    employee: Employee,
    device_sn: str,
    device_id: Optional[int],
    punch_dt: datetime,
    punch_kind: str,
) -> None:
    h = _sha256(f"synthetic|{device_sn}|{employee.employee_code}|{punch_dt.isoformat()}|{punch_kind}")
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
        ingested_at=datetime.utcnow().replace(tzinfo=pytz.UTC),
        ingestion_method="SYNTH",
        employee_id=employee.id,
        device_id=device_id,
    )
    db.add(txn)


async def _recalculate_timesheets(db, employee_ids: List[int]) -> None:
    svc = TimesheetCalculationService(db)
    for emp_id in employee_ids:
        await svc.calculate_period(emp_id, START, END)


def main() -> None:
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        employees = db.query(Employee).order_by(Employee.id.asc()).limit(3).all()
        if len(employees) < 1:
            print("No employees found.")
            return

        shift_pol = _ensure_default_shift_policy(db)
        cfg = shift_pol.config if isinstance(shift_pol.config, dict) else {}
        sh, sm = _parse_hhmm(cfg.get("work_start_time"), "09:00")
        eh, em = _parse_hhmm(cfg.get("work_end_time"), "18:00")

        device_sn, device_id = _get_device(db)

        # DESTRUCTIVE cleanup
        deleted_txn = db.query(AttendanceTransaction).delete()
        deleted_daily = db.query(DailyTimesheet).delete()
        deleted_monthly = db.query(MonthlyTimesheet).delete()
        db.commit()

        created_txn = 0

        for emp_index, emp in enumerate(employees):
            rng = random.Random(20251200 + emp.id)  # deterministic per employee

            cur = START
            while cur <= END:
                day = cur.day

                # Base jitter for "normal" days: -15..+15 (step 5)
                jitter_options = [-15, -10, -5, 0, 5, 10, 15]
                in_jitter = rng.choice(jitter_options)
                out_jitter = rng.choice(jitter_options)

                # Some late days (strong late)
                strong_late_days = {4, 11, 18, 25}
                if day in strong_late_days:
                    in_jitter = rng.choice([30, 45, 60]) + emp_index * 5

                # Some overtime days
                overtime_days = {6, 13, 20, 27}
                overtime_hours = 0
                if day in overtime_days:
                    overtime_hours = rng.choice([1, 2, 3])
                    out_jitter = rng.choice([0, 5, 10, 15])

                check_in = datetime.combine(cur, time(sh, sm)).replace(tzinfo=DUBAI_TZ) + timedelta(minutes=in_jitter)
                check_out = (
                    datetime.combine(cur, time(eh, em)).replace(tzinfo=DUBAI_TZ)
                    + timedelta(minutes=out_jitter)
                    + timedelta(hours=overtime_hours)
                )

                # Safety: ensure checkout after checkin
                if check_out <= check_in:
                    check_out = check_in + timedelta(hours=8)

                _create_punch(db, emp, device_sn, device_id, check_in, "IN")
                _create_punch(db, emp, device_sn, device_id, check_out, "OUT")
                created_txn += 2

                cur += timedelta(days=1)

        db.commit()

        asyncio.run(_recalculate_timesheets(db, [e.id for e in employees]))

        print(
            "Regenerated demo data",
            {
                "employees": [e.employee_code for e in employees],
                "date_range": f"{START.isoformat()}..{END.isoformat()}",
                "device_sn": device_sn,
                "deleted": {
                    "attendance_transactions": deleted_txn,
                    "daily_timesheets": deleted_daily,
                    "monthly_timesheets": deleted_monthly,
                },
                "created": {"attendance_transactions": created_txn},
            },
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()

