"""
Employee model
"""
from sqlalchemy import Column, Integer, String, Date, Boolean, DateTime, ForeignKey, Text, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import pytz


class Employee(Base):
    """Employee master data"""
    __tablename__ = "employees"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String(50), unique=True, nullable=False, index=True)
    first_name = Column(String(150), nullable=False)
    last_name = Column(String(150), nullable=False)
    department = Column(String(100))
    status = Column(String(20), default="Active", nullable=False)  # Active / Inactive
    joining_date = Column(Date)
    
    # Photo stored locally, path in DB
    photo_path = Column(String(500))
    
    # Work schedule reference
    shift_policy_id = Column(Integer, ForeignKey("policies.id"), nullable=True)

    # Organization position reference (job title catalog)
    position_id = Column(Integer, ForeignKey("positions.id"), nullable=True)

    # Lunch break duration (hours). Default 1 hour.
    lunch_break_hours = Column(Numeric(4, 2), default=1, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"))
    updated_by = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    shift_policy = relationship("Policy", foreign_keys=[shift_policy_id])
    position = relationship("Position", back_populates="employees", foreign_keys=[position_id])
    attendance_transactions = relationship("AttendanceTransaction", back_populates="employee")
    documents = relationship("Document", back_populates="employee")
    timesheets = relationship("DailyTimesheet", back_populates="employee")
    
    def __repr__(self):
        return f"<Employee {self.employee_code}: {self.display_name}>"

    @property
    def display_name(self) -> str:
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.employee_code
    
    @property
    def is_active(self) -> bool:
        return self.status == "Active"
