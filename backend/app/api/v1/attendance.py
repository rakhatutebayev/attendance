"""
Attendance endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, date
from typing import Optional

from sqlalchemy import func

from app.core.database import get_db
from app.models.attendance import AttendanceTransaction
from app.models.employee import Employee
from app.api.v1.auth import get_current_user
from app.models.user import User

router = APIRouter()


@router.get("/transactions")
async def list_transactions(
    employee_code: Optional[str] = None,
    device_sn: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List attendance transactions (immutable raw data)"""
    query = db.query(AttendanceTransaction)
    
    if employee_code:
        query = query.filter(AttendanceTransaction.employee_code == employee_code)
    
    if device_sn:
        query = query.filter(AttendanceTransaction.device_sn == device_sn)
    
    if start_date:
        query = query.filter(AttendanceTransaction.punch_time >= datetime.combine(start_date, datetime.min.time()))
    
    if end_date:
        query = query.filter(AttendanceTransaction.punch_time <= datetime.combine(end_date, datetime.max.time()))
    
    total = query.count()
    transactions = query.order_by(AttendanceTransaction.punch_time.desc()).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": txn.id,
                "employee_code": txn.employee_code,
                "punch_time": txn.punch_time.isoformat(),
                # For UI (required columns): ID | Name | Date/Time | Status | Device
                "name": (
                    (txn.employee.display_name if txn.employee else None)
                    or (txn.raw_payload.get("name") if isinstance(txn.raw_payload, dict) else None)
                    or txn.employee_code
                ),
                "status": (
                    (txn.raw_payload.get("status") if isinstance(txn.raw_payload, dict) else None)
                    or txn.verify_type
                ),
                "device": (
                    (txn.device.device_name if txn.device and txn.device.device_name else None)
                    or txn.device_sn
                ),
                # Keep raw identifiers for filtering/debug
                "device_sn": txn.device_sn,
                "verify_type": txn.verify_type,
                "ingested_at": txn.ingested_at.isoformat()
            }
            for txn in transactions
        ]
    }


@router.get("/employee-logs")
async def list_employee_logs(
    employee_code: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 100,
    order_by: str = "date",  # id | name | date
    order: str = "desc",  # asc | desc
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Employee attendance logs (aggregated per employee per day).
    Output columns for UI: Id | Name | Date | Check-In | Check-Out
    """
    # SQLite/Postgres compatible "date" extraction
    day_expr = func.date(AttendanceTransaction.punch_time)
    name_expr = (Employee.first_name + " " + Employee.last_name)

    q = (
        db.query(
            AttendanceTransaction.employee_code.label("employee_code"),
            name_expr.label("name"),
            day_expr.label("day"),
            func.min(AttendanceTransaction.punch_time).label("check_in"),
            func.max(AttendanceTransaction.punch_time).label("check_out"),
        )
        .outerjoin(Employee, Employee.id == AttendanceTransaction.employee_id)
        .group_by(AttendanceTransaction.employee_code, Employee.first_name, Employee.last_name, day_expr)
    )

    if employee_code:
        q = q.filter(AttendanceTransaction.employee_code == employee_code)

    if start_date:
        q = q.filter(AttendanceTransaction.punch_time >= datetime.combine(start_date, datetime.min.time()))
    if end_date:
        q = q.filter(AttendanceTransaction.punch_time <= datetime.combine(end_date, datetime.max.time()))

    order_by = (order_by or "date").lower()
    order = (order or "desc").lower()
    is_desc = order != "asc"

    if order_by == "id":
        sort_expr = AttendanceTransaction.employee_code
    elif order_by == "name":
        sort_expr = name_expr
    else:
        sort_expr = day_expr

    q = q.order_by(sort_expr.desc() if is_desc else sort_expr.asc())

    total = q.count()
    rows = q.offset(skip).limit(limit).all()

    return {
        "total": total,
        "items": [
            {
                "id": r.employee_code,
                "name": (r.name or "").strip() or r.employee_code,
                "date": r.day,  # YYYY-MM-DD
                "check_in": r.check_in.isoformat() if r.check_in else None,
                "check_out": r.check_out.isoformat() if r.check_out else None,
            }
            for r in rows
        ],
    }
