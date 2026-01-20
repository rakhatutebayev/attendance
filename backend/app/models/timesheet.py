"""
Timesheet models (UAE format)
"""
from sqlalchemy import Column, Integer, String, DateTime, Date, Numeric, ForeignKey, Boolean, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class DailyTimesheet(Base):
    """Daily timesheet per employee"""
    __tablename__ = "daily_timesheets"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    
    # Scheduled times
    scheduled_in = Column(DateTime(timezone=True))
    scheduled_out = Column(DateTime(timezone=True))
    
    # Actual times
    actual_check_in = Column(DateTime(timezone=True))
    actual_check_out = Column(DateTime(timezone=True))
    
    # Calculated hours
    worked_hours = Column(Numeric(5, 2))
    normal_hours = Column(Numeric(5, 2))
    ot_regular_hours = Column(Numeric(5, 2))
    ot_night_hours = Column(Numeric(5, 2))
    ot_weekend_hours = Column(Numeric(5, 2))
    
    # Leave info
    leave_type = Column(String(50))  # ANNUAL_LEAVE, SICK_LEAVE, etc.
    
    # Late/Early
    late_minutes = Column(Integer, default=0)
    early_leave_minutes = Column(Integer, default=0)
    
    # Status
    status = Column(String(20), default="Pending")  # Pending, Approved, Rejected
    remarks = Column(Text)
    
    # Approval
    manager_approved = Column(Boolean, default=False)
    hr_approved = Column(Boolean, default=False)
    approved_by = Column(Integer, ForeignKey("users.id"))
    approved_at = Column(DateTime(timezone=True))
    
    # Timestamps
    calculated_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    employee = relationship("Employee", back_populates="timesheets")
    
    # Unique constraint
    __table_args__ = (
        {'extend_existing': True},
    )
    
    def __repr__(self):
        return f"<DailyTimesheet {self.employee_id} - {self.date}>"


class MonthlyTimesheet(Base):
    """Monthly summary timesheet"""
    __tablename__ = "monthly_timesheets"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    
    # Summary counts
    working_days = Column(Integer, default=0)
    present_days = Column(Integer, default=0)
    paid_leave_days = Column(Numeric(5, 2), default=0)
    sick_days = Column(Numeric(5, 2), default=0)
    unpaid_days = Column(Numeric(5, 2), default=0)
    
    # Total hours
    total_normal_hours = Column(Numeric(8, 2), default=0)
    total_ot_regular_hours = Column(Numeric(8, 2), default=0)
    total_ot_night_hours = Column(Numeric(8, 2), default=0)
    total_ot_weekend_hours = Column(Numeric(8, 2), default=0)
    
    # Late summary
    total_late_minutes = Column(Integer, default=0)
    
    # Approval
    manager_approved = Column(Boolean, default=False)
    hr_approved = Column(Boolean, default=False)
    approved_by = Column(Integer, ForeignKey("users.id"))
    approved_at = Column(DateTime(timezone=True))
    
    # Timestamps
    calculated_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    employee = relationship("Employee")
    
    # Unique constraint
    __table_args__ = (
        {'extend_existing': True},
    )
    
    def __repr__(self):
        return f"<MonthlyTimesheet {self.employee_id} - {self.year}/{self.month}>"
