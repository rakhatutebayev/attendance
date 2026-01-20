"""
Timesheet endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional

from app.core.database import get_db
from app.models.timesheet import DailyTimesheet, MonthlyTimesheet
from app.api.v1.auth import get_current_user
from app.models.user import User
from app.services.export_service import PayrollExportService
from app.utils.storage import storage_manager

router = APIRouter()


@router.get("/daily")
async def get_daily_timesheets(
    employee_id: Optional[int] = None,
    employee_ids: Optional[str] = None,  # CSV: "1,2,3"
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get daily timesheets (UAE format)"""
    query = db.query(DailyTimesheet)
    
    # Multi-select support
    if employee_ids:
        try:
            ids = [int(x) for x in employee_ids.split(",") if x.strip()]
        except Exception:
            raise HTTPException(status_code=400, detail="employee_ids must be comma-separated integers")
        if ids:
            query = query.filter(DailyTimesheet.employee_id.in_(ids))
    elif employee_id:
        query = query.filter(DailyTimesheet.employee_id == employee_id)
    
    if start_date:
        query = query.filter(DailyTimesheet.date >= start_date)
    
    if end_date:
        query = query.filter(DailyTimesheet.date <= end_date)
    
    total = query.count()
    timesheets = query.order_by(DailyTimesheet.date.desc()).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": ts.id,
                "employee_id": ts.employee_id,
                "date": ts.date.isoformat(),
                "actual_check_in": ts.actual_check_in.isoformat() if ts.actual_check_in else None,
                "actual_check_out": ts.actual_check_out.isoformat() if ts.actual_check_out else None,
                "worked_hours": float(ts.worked_hours) if ts.worked_hours else None,
                "normal_hours": float(ts.normal_hours) if ts.normal_hours else None,
                "ot_regular_hours": float(ts.ot_regular_hours) if ts.ot_regular_hours else None,
                "ot_night_hours": float(ts.ot_night_hours) if ts.ot_night_hours else None,
                "ot_weekend_hours": float(ts.ot_weekend_hours) if ts.ot_weekend_hours else None,
                "leave_type": ts.leave_type,
                "late_minutes": ts.late_minutes,
                "early_leave_minutes": ts.early_leave_minutes,
                "status": ts.status
            }
            for ts in timesheets
        ]
    }


@router.get("/monthly")
async def get_monthly_timesheets(
    employee_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get monthly timesheet summary"""
    query = db.query(MonthlyTimesheet)
    
    if employee_id:
        query = query.filter(MonthlyTimesheet.employee_id == employee_id)
    
    if year:
        query = query.filter(MonthlyTimesheet.year == year)
    
    if month:
        query = query.filter(MonthlyTimesheet.month == month)
    
    timesheets = query.all()
    
    return [
        {
            "id": ts.id,
            "employee_id": ts.employee_id,
            "year": ts.year,
            "month": ts.month,
            "working_days": ts.working_days,
            "present_days": ts.present_days,
            "paid_leave_days": float(ts.paid_leave_days),
            "sick_days": float(ts.sick_days),
            "unpaid_days": float(ts.unpaid_days),
            "total_normal_hours": float(ts.total_normal_hours),
            "total_ot_regular_hours": float(ts.total_ot_regular_hours),
            "total_ot_night_hours": float(ts.total_ot_night_hours),
            "total_ot_weekend_hours": float(ts.total_ot_weekend_hours),
            "total_late_minutes": ts.total_late_minutes
        }
        for ts in timesheets
    ]


@router.post("/calculate/{employee_id}")
async def calculate_timesheet(
    employee_id: int,
    start_date: date,
    end_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Trigger timesheet calculation"""
    from app.services.timesheet_service import TimesheetCalculationService
    
    calc_service = TimesheetCalculationService(db)
    result = await calc_service.calculate_period(employee_id, start_date, end_date)
    
    return result


@router.get("/export/payroll")
async def export_payroll(
    period: str,  # Format: YYYY-MM
    format: str = "csv",  # csv or excel
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Export payroll data (CSV/Excel)
    CRITICAL: Only approved documents are counted
    """
    export_service = PayrollExportService(db)
    result = await export_service.export_payroll(period, format)
    
    return result


@router.get("/export/download/{relative_path:path}")
async def download_export(
    relative_path: str,
    current_user: User = Depends(get_current_user)
):
    """Download exported file"""
    file_path = storage_manager.get_file_path(relative_path)
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type="application/octet-stream"
    )
