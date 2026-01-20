"""
Policy and configuration models
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, Boolean, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Policy(Base):
    """Work policies and rules (configurable)"""
    __tablename__ = "policies"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    policy_type = Column(String(50), nullable=False)  # SHIFT, OVERTIME, LEAVE, etc.
    
    # Policy configuration (JSON)
    config = Column(JSON, nullable=False)
    
    # Example config structure:
    # {
    #   "working_hours_per_day": 8,
    #   "weekend_days": ["Friday", "Saturday"],
    #   "public_holidays": [...],
    #   "ramadan_hours": 6,
    #   "night_shift_start": "22:00",
    #   "night_shift_end": "06:00",
    #   "rounding_minutes": 15
    # }
    
    # Status
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    employees = relationship("Employee", foreign_keys="Employee.shift_policy_id")
    
    def __repr__(self):
        return f"<Policy {self.name}>"
