"""
Timesheet calculation service (UAE format)
CRITICAL: Only approved documents affect timesheet
"""
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta, time
from typing import Dict, List, Optional, Tuple
from decimal import Decimal
import pytz
from calendar import monthrange

from app.models.attendance import AttendanceTransaction
from app.models.document import Document
from app.models.timesheet import DailyTimesheet, MonthlyTimesheet
from app.models.employee import Employee
from app.models.policy import Policy
import structlog

logger = structlog.get_logger()


class TimesheetCalculationService:
    """Service for calculating timesheets"""
    
    def __init__(self, db: Session):
        self.db = db
        self.dubai_tz = pytz.timezone("Asia/Dubai")
    
    async def calculate_period(self, employee_id: int, start_date: date, end_date: date) -> Dict:
        """
        Calculate timesheet for a period
        CRITICAL: Only approved documents affect timesheet
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        if not employee:
            raise ValueError(f"Employee {employee_id} not found")
        
        # Get policy
        policy = None
        if employee.shift_policy_id:
            policy = self.db.query(Policy).filter(Policy.id == employee.shift_policy_id).first()
        else:
            # Use default SHIFT policy if employee has none
            policy = (
                self.db.query(Policy)
                .filter(
                    Policy.policy_type == "SHIFT",
                    Policy.is_default == True,  # noqa: E712
                    Policy.is_active == True,  # noqa: E712
                )
                .first()
            )
        
        # Default policy config
        config = policy.config if policy else {
            "working_hours_per_day": 8,
            "weekend_days": ["Friday", "Saturday"],
            "rounding_minutes": 15,
            # Overtime should be whole hours (no minutes). If < 1 hour => 0.
            "overtime_rounding_minutes": 60,
            "overtime_rounding_mode": "floor",  # floor | nearest
            "overtime_min_minutes": 60,
            "work_start_time": "09:00",
            "work_end_time": "17:00"
        }
        
        calculated_days = []
        current_date = start_date
        
        # Calculate daily timesheets
        while current_date <= end_date:
            daily_ts = await self._calculate_daily(
                employee_id,
                current_date,
                config
            )
            calculated_days.append(daily_ts)
            current_date += timedelta(days=1)
        
        # Calculate monthly summaries if period spans complete months
        monthly_summaries = []
        current_month_start = date(start_date.year, start_date.month, 1)
        
        while current_month_start <= end_date:
            # Get month end
            last_day = monthrange(current_month_start.year, current_month_start.month)[1]
            month_end = date(current_month_start.year, current_month_start.month, last_day)
            
            # Only calculate if period covers full month or end of period
            if (current_month_start >= start_date and month_end <= end_date) or \
               (current_month_start.month == end_date.month and current_month_start.year == end_date.year):
                monthly_ts = await self._calculate_monthly(
                    employee_id,
                    current_month_start.year,
                    current_month_start.month,
                    config
                )
                if monthly_ts:
                    monthly_summaries.append(monthly_ts)
            
            # Move to next month
            if current_month_start.month == 12:
                current_month_start = date(current_month_start.year + 1, 1, 1)
            else:
                current_month_start = date(current_month_start.year, current_month_start.month + 1, 1)
        
        logger.info(
            "Period timesheet calculated",
            employee_id=employee_id,
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            days_calculated=len(calculated_days),
            months_calculated=len(monthly_summaries)
        )
        
        return {
            "employee_id": employee_id,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "calculated_days": len(calculated_days),
            "calculated_months": len(monthly_summaries)
        }
    
    async def _calculate_monthly(
        self,
        employee_id: int,
        year: int,
        month: int,
        policy_config: Dict
    ) -> Optional[MonthlyTimesheet]:
        """
        Calculate monthly timesheet summary
        CRITICAL: Only approved documents are counted
        """
        # Check if monthly timesheet exists
        existing = self.db.query(MonthlyTimesheet).filter(
            MonthlyTimesheet.employee_id == employee_id,
            MonthlyTimesheet.year == year,
            MonthlyTimesheet.month == month
        ).first()
        
        if existing:
            monthly_ts = existing
        else:
            monthly_ts = MonthlyTimesheet(
                employee_id=employee_id,
                year=year,
                month=month
            )
            self.db.add(monthly_ts)
        
        # Get all daily timesheets for this month
        month_start = date(year, month, 1)
        last_day = monthrange(year, month)[1]
        month_end = date(year, month, last_day)
        
        daily_ts_list = self.db.query(DailyTimesheet).filter(
            DailyTimesheet.employee_id == employee_id,
            DailyTimesheet.date >= month_start,
            DailyTimesheet.date <= month_end
        ).all()
        
        # Get approved documents overlapping this month (CRITICAL: Only approved)
        approved_docs = self.db.query(Document).filter(
            Document.employee_id == employee_id,
            Document.status == "Approved",  # CRITICAL: Only approved
            Document.start_date <= month_end,
            Document.end_date >= month_start,
        ).all()
        
        # Calculate working days (excluding weekends and holidays)
        working_days = 0
        present_days = 0
        current_date = month_start
        
        weekend_days = policy_config.get("weekend_days", ["Friday", "Saturday"])
        holidays = policy_config.get("public_holidays", [])
        
        while current_date <= month_end:
            day_name = current_date.strftime("%A")
            date_str = current_date.strftime("%Y-%m-%d")
            
            if day_name not in weekend_days and date_str not in holidays:
                working_days += 1
                # Check if present
                daily_ts = next((ts for ts in daily_ts_list if ts.date == current_date), None)
                if daily_ts and daily_ts.status in ["Present", "On Leave"]:
                    present_days += 1
            current_date += timedelta(days=1)
        
        # Calculate leave days from approved documents (within this month)
        paid_leave_days = Decimal("0")
        sick_days = Decimal("0")
        unpaid_days = Decimal("0")
        
        for doc in approved_docs:
            # overlap days within month
            overlap_start = max(doc.start_date, month_start)
            overlap_end = min(doc.end_date, month_end)
            if overlap_end < overlap_start:
                continue
            days = Decimal(str((overlap_end - overlap_start).days + 1))
            if doc.document_type == "ANNUAL_LEAVE":
                paid_leave_days += days
            elif doc.document_type == "SICK_LEAVE":
                sick_days += days
            elif doc.document_type == "UNPAID_LEAVE":
                unpaid_days += days
        
        # Sum up hours from daily timesheets
        total_normal_hours = Decimal("0")
        total_ot_regular = Decimal("0")
        total_ot_night = Decimal("0")
        total_ot_weekend = Decimal("0")
        total_late_minutes = 0
        
        for daily_ts in daily_ts_list:
            if daily_ts.normal_hours:
                total_normal_hours += daily_ts.normal_hours
            if daily_ts.ot_regular_hours:
                total_ot_regular += daily_ts.ot_regular_hours
            if daily_ts.ot_night_hours:
                total_ot_night += daily_ts.ot_night_hours
            if daily_ts.ot_weekend_hours:
                total_ot_weekend += daily_ts.ot_weekend_hours
            if daily_ts.late_minutes:
                total_late_minutes += daily_ts.late_minutes
        
        # Update monthly timesheet
        monthly_ts.working_days = working_days
        monthly_ts.present_days = present_days
        monthly_ts.paid_leave_days = paid_leave_days
        monthly_ts.sick_days = sick_days
        monthly_ts.unpaid_days = unpaid_days
        monthly_ts.total_normal_hours = total_normal_hours
        monthly_ts.total_ot_regular_hours = total_ot_regular
        monthly_ts.total_ot_night_hours = total_ot_night
        monthly_ts.total_ot_weekend_hours = total_ot_weekend
        monthly_ts.total_late_minutes = total_late_minutes
        monthly_ts.calculated_at = datetime.utcnow().replace(tzinfo=pytz.UTC)
        
        self.db.commit()
        return monthly_ts
    
    async def _calculate_daily(
        self,
        employee_id: int,
        target_date: date,
        policy_config: Dict
    ) -> DailyTimesheet:
        """
        Calculate daily timesheet (UAE format)
        CRITICAL: Only approved documents affect timesheet
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        if not employee:
            raise ValueError(f"Employee {employee_id} not found")
        
        # Check for existing timesheet
        existing = self.db.query(DailyTimesheet).filter(
            DailyTimesheet.employee_id == employee_id,
            DailyTimesheet.date == target_date
        ).first()
        
        if existing:
            timesheet = existing
        else:
            timesheet = DailyTimesheet(
                employee_id=employee_id,
                date=target_date
            )
            self.db.add(timesheet)
        
        # Get scheduled times from policy
        scheduled_start, scheduled_end = self._get_scheduled_times(
            target_date,
            policy_config,
            employee
        )
        timesheet.scheduled_in = scheduled_start
        timesheet.scheduled_out = scheduled_end
        
        # Check if weekend or holiday
        is_weekend = self._is_weekend(target_date, policy_config)
        is_holiday = self._is_holiday(target_date, policy_config)
        
        # Get approved documents covering this date (CRITICAL: Only approved affect timesheet)
        approved_docs = self.db.query(Document).filter(
            Document.employee_id == employee_id,
            Document.status == "Approved",  # CRITICAL: Only approved affect timesheet
            Document.start_date <= target_date,
            Document.end_date >= target_date,
        ).all()
        
        # Handle approved leave (date-based)
        if approved_docs:
            leave_doc = approved_docs[0]
            timesheet.leave_type = leave_doc.document_type

            # Full day leave - no attendance
            timesheet.worked_hours = Decimal("0")
            timesheet.normal_hours = Decimal("0")
            timesheet.ot_regular_hours = Decimal("0")
            timesheet.ot_night_hours = Decimal("0")
            timesheet.ot_weekend_hours = Decimal("0")
            timesheet.late_minutes = 0
            timesheet.early_leave_minutes = 0
            timesheet.status = "On Leave"
            timesheet.calculated_at = datetime.utcnow().replace(tzinfo=pytz.UTC)
            self.db.commit()
            return timesheet
        
        # Get attendance transactions for this date
        start_dt = datetime.combine(target_date, time.min).replace(tzinfo=self.dubai_tz)
        end_dt = datetime.combine(target_date, time.max).replace(tzinfo=self.dubai_tz)
        
        transactions = self.db.query(AttendanceTransaction).filter(
            AttendanceTransaction.employee_id == employee_id,
            AttendanceTransaction.punch_time >= start_dt,
            AttendanceTransaction.punch_time <= end_dt
        ).order_by(AttendanceTransaction.punch_time).all()
        
        if not transactions:
            timesheet.status = "Absent"
            timesheet.calculated_at = datetime.utcnow().replace(tzinfo=pytz.UTC)
            self.db.commit()
            return timesheet
        
        # Calculate check-in (first punch) and check-out (last punch)
        timesheet.actual_check_in = transactions[0].punch_time
        timesheet.actual_check_out = transactions[-1].punch_time

        # SQLite may return naive datetimes even when stored with tzinfo.
        # Normalize all inputs to Dubai timezone for consistent comparisons.
        if timesheet.actual_check_in and timesheet.actual_check_in.tzinfo is None:
            timesheet.actual_check_in = timesheet.actual_check_in.replace(tzinfo=self.dubai_tz)
        if timesheet.actual_check_out and timesheet.actual_check_out.tzinfo is None:
            timesheet.actual_check_out = timesheet.actual_check_out.replace(tzinfo=self.dubai_tz)
        if scheduled_start and scheduled_start.tzinfo is None:
            scheduled_start = scheduled_start.replace(tzinfo=self.dubai_tz)
        if scheduled_end and scheduled_end.tzinfo is None:
            scheduled_end = scheduled_end.replace(tzinfo=self.dubai_tz)
        
        # Calculate worked hours, overtime, late, early leave
        if timesheet.actual_check_in and timesheet.actual_check_out:
            worked_hours, normal_hours, ot_regular, ot_night, ot_weekend = self._calculate_hours(
                timesheet.actual_check_in,
                timesheet.actual_check_out,
                scheduled_start,
                scheduled_end,
                target_date,
                policy_config,
                is_weekend,
                is_holiday,
                Decimal(str(getattr(employee, "lunch_break_hours", 1) or 1))
            )
            
            # Apply rounding
            rounding = policy_config.get("rounding_minutes", 15)
            if rounding > 0:
                worked_hours = self._round_hours(worked_hours, rounding)
                normal_hours = self._round_hours(normal_hours, rounding)

            # Overtime policy: ignore incomplete hours and round down to whole hours
            ot_rounding = int(policy_config.get("overtime_rounding_minutes", 60) or 60)
            ot_mode = str(policy_config.get("overtime_rounding_mode", "floor") or "floor")
            ot_min_minutes = int(policy_config.get("overtime_min_minutes", 60) or 60)
            ot_regular = self._apply_overtime_rounding(ot_regular, ot_rounding, ot_min_minutes, ot_mode)
            ot_night = self._apply_overtime_rounding(ot_night, ot_rounding, ot_min_minutes, ot_mode)
            ot_weekend = self._apply_overtime_rounding(ot_weekend, ot_rounding, ot_min_minutes, ot_mode)
            
            timesheet.worked_hours = worked_hours
            timesheet.normal_hours = normal_hours
            timesheet.ot_regular_hours = ot_regular
            timesheet.ot_night_hours = ot_night
            timesheet.ot_weekend_hours = ot_weekend
            
            # Calculate late and early leave
            late_min, early_leave_min = self._calculate_late_early(
                timesheet.actual_check_in,
                timesheet.actual_check_out,
                scheduled_start,
                scheduled_end
            )
            timesheet.late_minutes = late_min
            timesheet.early_leave_minutes = early_leave_min
        
        timesheet.status = "Present" if transactions else "Absent"
        timesheet.calculated_at = datetime.utcnow().replace(tzinfo=pytz.UTC)
        
        self.db.commit()
        return timesheet
    
    def _get_scheduled_times(
        self,
        target_date: date,
        policy_config: Dict,
        employee: Employee
    ) -> Tuple[Optional[datetime], Optional[datetime]]:
        """Get scheduled start/end times for a date"""
        # Default work hours
        work_start = policy_config.get("work_start_time", "09:00")
        work_end = policy_config.get("work_end_time", "17:00")
        
        # Check for Ramadan hours
        is_ramadan = policy_config.get("ramadan_active", False)
        if is_ramadan:
            ramadan_start = policy_config.get("ramadan_start_time", "09:00")
            ramadan_end = policy_config.get("ramadan_end_time", "15:00")
            work_start = ramadan_start
            work_end = ramadan_end
        
        # Parse times
        start_hour, start_min = map(int, work_start.split(":"))
        end_hour, end_min = map(int, work_end.split(":"))
        
        scheduled_start = datetime.combine(
            target_date,
            time(start_hour, start_min)
        ).replace(tzinfo=self.dubai_tz)
        
        scheduled_end = datetime.combine(
            target_date,
            time(end_hour, end_min)
        ).replace(tzinfo=self.dubai_tz)
        
        return scheduled_start, scheduled_end
    
    def _is_weekend(self, target_date: date, policy_config: Dict) -> bool:
        """Check if date is weekend"""
        weekend_days = policy_config.get("weekend_days", ["Friday", "Saturday"])
        day_name = target_date.strftime("%A")
        return day_name in weekend_days
    
    def _is_holiday(self, target_date: date, policy_config: Dict) -> bool:
        """Check if date is UAE public holiday"""
        holidays = policy_config.get("public_holidays", [])
        # Format: ["YYYY-MM-DD", ...]
        date_str = target_date.strftime("%Y-%m-%d")
        return date_str in holidays
    
    def _calculate_hours(
        self,
        check_in: datetime,
        check_out: datetime,
        scheduled_start: Optional[datetime],
        scheduled_end: Optional[datetime],
        target_date: date,
        policy_config: Dict,
        is_weekend: bool,
        is_holiday: bool,
        lunch_break_hours: Decimal = Decimal("1")
    ) -> Tuple[Decimal, Decimal, Decimal, Decimal, Decimal]:
        """
        Calculate worked hours and overtime breakdown
        Returns: (worked_hours, normal_hours, ot_regular, ot_night, ot_weekend)
        """
        # Normalize potentially-naive datetimes (SQLite) to Dubai timezone
        if check_in.tzinfo is None:
            check_in = check_in.replace(tzinfo=self.dubai_tz)
        if check_out.tzinfo is None:
            check_out = check_out.replace(tzinfo=self.dubai_tz)

        # Total worked hours
        delta = check_out - check_in
        worked_hours = Decimal(str(delta.total_seconds() / 3600))

        # Deduct lunch break (fixed duration; no break punches available)
        try:
            lb = Decimal(str(lunch_break_hours)) if lunch_break_hours is not None else Decimal("0")
        except Exception:
            lb = Decimal("0")
        if lb > 0:
            worked_hours = max(Decimal("0"), worked_hours - lb)
        
        # Default work hours per day
        normal_hours_per_day = Decimal(str(policy_config.get("working_hours_per_day", 8)))
        
        # Night shift window
        night_start = policy_config.get("night_shift_start", "22:00")
        night_end = policy_config.get("night_shift_end", "06:00")
        night_start_hour, night_start_min = map(int, night_start.split(":"))
        night_end_hour, night_end_min = map(int, night_end.split(":"))
        
        # Initialize overtime
        ot_regular = Decimal("0")
        ot_night = Decimal("0")
        ot_weekend = Decimal("0")
        normal_hours = Decimal("0")
        
        # If weekend or holiday - all hours are overtime weekend
        if is_weekend or is_holiday:
            ot_weekend = worked_hours
            return worked_hours, normal_hours, ot_regular, ot_night, ot_weekend
        
        # Calculate night hours (hours between night_start and night_end)
        night_hours = self._calculate_night_hours(
            check_in,
            check_out,
            target_date,
            night_start_hour,
            night_start_min,
            night_end_hour,
            night_end_min
        )
        
        # Normal hours (up to normal_hours_per_day)
        if worked_hours <= normal_hours_per_day:
            normal_hours = worked_hours
            # All night hours within normal hours count as night OT
            ot_night = min(night_hours, worked_hours)
        else:
            normal_hours = normal_hours_per_day
            # Overtime = worked_hours - normal_hours
            total_ot = worked_hours - normal_hours
            
            # Night overtime (night hours in OT period)
            ot_night = min(night_hours, total_ot)
            
            # Regular overtime (remaining OT, not night)
            ot_regular = total_ot - ot_night
        
        return worked_hours, normal_hours, ot_regular, ot_night, ot_weekend
    
    def _calculate_night_hours(
        self,
        check_in: datetime,
        check_out: datetime,
        target_date: date,
        night_start_hour: int,
        night_start_min: int,
        night_end_hour: int,
        night_end_min: int
    ) -> Decimal:
        """Calculate hours worked during night shift window"""
        if check_in.tzinfo is None:
            check_in = check_in.replace(tzinfo=self.dubai_tz)
        if check_out.tzinfo is None:
            check_out = check_out.replace(tzinfo=self.dubai_tz)

        # Create night window times
        night_start_time = datetime.combine(target_date, time(night_start_hour, night_start_min)).replace(tzinfo=self.dubai_tz)
        night_end_time = datetime.combine(target_date, time(night_end_hour, night_end_min)).replace(tzinfo=self.dubai_tz)
        
        # If night end is next day, add 1 day
        if night_end_hour < night_start_hour:
            night_end_time += timedelta(days=1)
            # Also check next day for check_out
            next_day = target_date + timedelta(days=1)
            night_end_time_next = datetime.combine(next_day, time(night_end_hour, night_end_min)).replace(tzinfo=self.dubai_tz)
        
        # Calculate overlap
        overlap_start = max(check_in, night_start_time)
        overlap_end = min(check_out, night_end_time)
        
        if overlap_start < overlap_end:
            delta = overlap_end - overlap_start
            return Decimal(str(delta.total_seconds() / 3600))
        
        return Decimal("0")
    
    def _calculate_late_early(
        self,
        check_in: datetime,
        check_out: datetime,
        scheduled_start: Optional[datetime],
        scheduled_end: Optional[datetime]
    ) -> Tuple[int, int]:
        """Calculate late minutes and early leave minutes"""
        late_minutes = 0
        early_leave_minutes = 0

        if scheduled_start and scheduled_start.tzinfo is None:
            scheduled_start = scheduled_start.replace(tzinfo=self.dubai_tz)
        if scheduled_end and scheduled_end.tzinfo is None:
            scheduled_end = scheduled_end.replace(tzinfo=self.dubai_tz)
        if check_in and check_in.tzinfo is None:
            check_in = check_in.replace(tzinfo=self.dubai_tz)
        if check_out and check_out.tzinfo is None:
            check_out = check_out.replace(tzinfo=self.dubai_tz)
        
        if scheduled_start and check_in:
            if check_in > scheduled_start:
                delta = check_in - scheduled_start
                late_minutes = int(delta.total_seconds() / 60)
        
        if scheduled_end and check_out:
            if check_out < scheduled_end:
                delta = scheduled_end - check_out
                early_leave_minutes = int(delta.total_seconds() / 60)
        
        return late_minutes, early_leave_minutes
    
    def _round_hours(self, hours: Decimal, rounding_minutes: int) -> Decimal:
        """Round hours using a minute interval (nearest by default)."""
        return self._round_hours_mode(hours, rounding_minutes, mode="nearest")

    def _round_hours_mode(self, hours: Decimal, rounding_minutes: int, mode: str = "nearest") -> Decimal:
        """Round hours to a minute interval using a mode: nearest|floor."""
        if rounding_minutes <= 0:
            return hours
        minutes = hours * Decimal("60")
        if minutes <= 0:
            return Decimal("0")

        mode = (mode or "nearest").lower().strip()
        if mode == "floor":
            rounded_minutes = (minutes // Decimal(str(rounding_minutes))) * Decimal(str(rounding_minutes))
            return Decimal(str(rounded_minutes / Decimal("60")))

        # nearest
        rounded_minutes = round(float(minutes) / rounding_minutes) * rounding_minutes
        return Decimal(str(rounded_minutes / 60))

    def _apply_overtime_rounding(
        self,
        hours: Decimal,
        rounding_minutes: int,
        min_minutes: int,
        mode: str = "floor",
    ) -> Decimal:
        """Apply OT-only rounding: ignore partial hours and round in specified mode."""
        try:
            h = Decimal(str(hours))
        except Exception:
            return Decimal("0")

        if h <= 0:
            return Decimal("0")

        mins = h * Decimal("60")
        if min_minutes and mins < Decimal(str(int(min_minutes))):
            return Decimal("0")

        # Default: floor to whole hours (60 min)
        rounding_minutes = int(rounding_minutes or 60)
        if rounding_minutes <= 0:
            rounding_minutes = 60
        return self._round_hours_mode(h, rounding_minutes, mode=mode)
