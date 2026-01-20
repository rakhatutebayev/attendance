"""
Payroll export service (UAE format)
CRITICAL: Only approved documents are counted
"""
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta
from typing import Dict, List
from decimal import Decimal
import csv
import io
from app.core.config import get_storage_paths
from app.utils.storage import storage_manager
import os
import structlog

from app.models.timesheet import MonthlyTimesheet, DailyTimesheet
from app.models.employee import Employee
from app.models.document import Document

logger = structlog.get_logger()


class PayrollExportService:
    """Service for exporting payroll data"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def export_payroll(self, period: str, format: str = "csv") -> Dict:
        """
        Export payroll data for a period
        period format: YYYY-MM
        CRITICAL: Only approved documents are counted
        """
        year, month = map(int, period.split("-"))
        
        # Get all active employees
        employees = self.db.query(Employee).filter(Employee.status == "Active").all()
        
        # Prepare payroll data
        payroll_data = []
        for employee in employees:
            # Get monthly timesheet if exists
            monthly_ts = self.db.query(MonthlyTimesheet).filter(
                MonthlyTimesheet.employee_id == employee.id,
                MonthlyTimesheet.year == year,
                MonthlyTimesheet.month == month
            ).first()
            
            # Calculate leave days from approved documents
            annual_leave_days = self._calculate_approved_leave_days(
                employee.id,
                year,
                month,
                "ANNUAL_LEAVE"
            )
            sick_leave_days = self._calculate_approved_leave_days(
                employee.id,
                year,
                month,
                "SICK_LEAVE"
            )
            unpaid_days = self._calculate_approved_leave_days(
                employee.id,
                year,
                month,
                "UNPAID_LEAVE"
            )
            
            # Get hours from monthly timesheet or calculate from daily
            normal_hours = float(monthly_ts.total_normal_hours) if monthly_ts and monthly_ts.total_normal_hours else 0
            ot_regular = float(monthly_ts.total_ot_regular_hours) if monthly_ts and monthly_ts.total_ot_regular_hours else 0
            ot_night = float(monthly_ts.total_ot_night_hours) if monthly_ts and monthly_ts.total_ot_night_hours else 0
            ot_weekend = float(monthly_ts.total_ot_weekend_hours) if monthly_ts and monthly_ts.total_ot_weekend_hours else 0
            late_minutes = monthly_ts.total_late_minutes if monthly_ts and monthly_ts.total_late_minutes else 0
            
            payroll_data.append({
                "employee_code": employee.employee_code,
                "period": period,
                "normal_hours": normal_hours,
                "ot_regular_hours": ot_regular,
                "ot_night_hours": ot_night,
                "ot_weekend_hours": ot_weekend,
                "annual_leave_days": annual_leave_days,
                "sick_leave_days": sick_leave_days,
                "unpaid_days": unpaid_days,
                "late_minutes": late_minutes
            })
        
        if format == "csv":
            return await self._export_csv(payroll_data, period)
        elif format == "excel":
            return await self._export_excel(payroll_data, period)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def _calculate_approved_leave_days(
        self,
        employee_id: int,
        year: int,
        month: int,
        document_type: str
    ) -> float:
        """
        Calculate approved leave days for a month
        CRITICAL: Only approved documents are counted
        """
        # Calculate month date range
        start_date = date(year, month, 1)
        if month == 12:
            end_date = date(year + 1, 1, 1)
        else:
            end_date = date(year, month + 1, 1)
        month_end = end_date - timedelta(days=1)
        
        # Get approved documents overlapping this month
        approved_docs = self.db.query(Document).filter(
            Document.employee_id == employee_id,
            Document.document_type == document_type,
            Document.status == "Approved",  # CRITICAL: Only approved
            Document.start_date <= month_end,
            Document.end_date >= start_date
        ).all()
        
        total_days = Decimal("0")
        for doc in approved_docs:
            overlap_start = max(doc.start_date, start_date)
            overlap_end = min(doc.end_date, month_end)
            if overlap_end < overlap_start:
                continue
            total_days += Decimal(str((overlap_end - overlap_start).days + 1))
        
        return float(total_days)
    
    async def _export_csv(self, payroll_data: List[Dict], period: str) -> Dict:
        """Export to CSV"""
        filename = f"payroll_{period}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        # Generate CSV content
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            'employee_code',
            'period',
            'normal_hours',
            'ot_regular_hours',
            'ot_night_hours',
            'ot_weekend_hours',
            'annual_leave_days',
            'sick_leave_days',
            'unpaid_days',
            'late_minutes'
        ])
        
        writer.writeheader()
        writer.writerows(payroll_data)
        
        # Save using storage manager
        csv_content = output.getvalue().encode('utf-8-sig')  # BOM for Excel compatibility
        relative_path = storage_manager.save_export_file(filename, csv_content)
        full_path = storage_manager.get_file_path(relative_path)
        
        logger.info("Payroll CSV exported", period=period, records=len(payroll_data))
        
        return {
            "success": True,
            "file_path": str(full_path),
            "relative_path": relative_path,
            "filename": filename,
            "records": len(payroll_data)
        }
    
    async def _export_excel(self, payroll_data: List[Dict], period: str) -> Dict:
        """Export to Excel"""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment
        except ImportError:
            raise ValueError("openpyxl not installed. Install with: pip install openpyxl")
        
        filename = f"payroll_{period}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        wb = Workbook()
        ws = wb.active
        ws.title = f"Payroll {period}"
        
        # Headers
        headers = [
            'Employee Code', 'Period', 'Normal Hours', 'OT Regular Hours',
            'OT Night Hours', 'OT Weekend Hours', 'Annual Leave Days',
            'Sick Leave Days', 'Unpaid Days', 'Late Minutes'
        ]
        ws.append(headers)
        
        # Style header row
        header_font = Font(bold=True)
        for cell in ws[1]:
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
        
        # Data rows
        for row_data in payroll_data:
            ws.append([
                row_data['employee_code'],
                row_data['period'],
                row_data['normal_hours'],
                row_data['ot_regular_hours'],
                row_data['ot_night_hours'],
                row_data['ot_weekend_hours'],
                row_data['annual_leave_days'],
                row_data['sick_leave_days'],
                row_data['unpaid_days'],
                row_data['late_minutes']
            ])
        
        # Save to BytesIO
        from io import BytesIO
        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        
        # Save using storage manager
        relative_path = storage_manager.save_export_file(filename, buffer.read())
        full_path = storage_manager.get_file_path(relative_path)
        
        logger.info("Payroll Excel exported", period=period, records=len(payroll_data))
        
        return {
            "success": True,
            "file_path": str(full_path),
            "relative_path": relative_path,
            "filename": filename,
            "records": len(payroll_data)
        }
