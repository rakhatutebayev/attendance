"""
Attendance transaction model (immutable raw data)
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class AttendanceTransaction(Base):
    """
    Raw attendance transactions from biometric devices.
    IMMUTABLE - Never edited or deleted.
    """
    __tablename__ = "attendance_transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String(50), nullable=False, index=True)
    device_sn = Column(String(100), nullable=False, index=True)
    punch_time = Column(DateTime(timezone=True), nullable=False, index=True)
    verify_type = Column(Integer)  # 0=Fingerprint, 1=Card, 2=Face, etc.
    
    # Raw payload from device (JSON)
    raw_payload = Column(JSON)
    
    # Deduplication hash
    transaction_hash = Column(String(64), unique=True, nullable=False, index=True)
    
    # Ingestion metadata
    ingested_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ingestion_method = Column(String(20))  # PUSH / PULL
    
    # Relationships
    employee_id = Column(Integer, ForeignKey("employees.id"))
    device_id = Column(Integer, ForeignKey("devices.id"))
    
    employee = relationship("Employee", back_populates="attendance_transactions")
    device = relationship("Device", back_populates="attendance_transactions")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_employee_punch_time', 'employee_code', 'punch_time'),
        Index('idx_device_punch_time', 'device_sn', 'punch_time'),
    )
    
    def __repr__(self):
        return f"<AttendanceTransaction {self.employee_code} @ {self.punch_time}>"
