"""
Device models for ZKTeco BioPro SA40
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Device(Base):
    """ZKTeco device registry"""
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True)
    serial_number = Column(String(100), unique=True, nullable=False, index=True)
    device_name = Column(String(255))
    ip_address = Column(String(50), nullable=False)
    port = Column(Integer, default=4370)
    location = Column(String(255))
    timezone = Column(String(50), default="Asia/Dubai")
    
    # Connection settings
    password = Column(String(100))  # Encrypted in production
    connection_mode = Column(String(20), default="PULL")  # PUSH / PULL
    
    # Status
    is_online = Column(Boolean, default=False)
    last_seen = Column(DateTime(timezone=True))
    last_sync = Column(DateTime(timezone=True))
    
    # Device info
    firmware_version = Column(String(50))
    device_type = Column(String(50))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    sync_logs = relationship("DeviceSyncLog", back_populates="device")
    attendance_transactions = relationship("AttendanceTransaction", back_populates="device")
    
    def __repr__(self):
        return f"<Device {self.serial_number} @ {self.ip_address}>"


class DeviceSyncLog(Base):
    """Device synchronization log"""
    __tablename__ = "device_sync_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    sync_type = Column(String(20), nullable=False)  # PUSH / PULL
    sync_direction = Column(String(20))  # TO_DEVICE / FROM_DEVICE
    status = Column(String(20), nullable=False)  # SUCCESS / FAILED
    records_processed = Column(Integer, default=0)
    error_message = Column(Text)
    # NOTE: attribute name "metadata" is reserved by SQLAlchemy Declarative API
    sync_metadata = Column(JSON)
    
    # Timestamps
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    
    # Relationships
    device = relationship("Device", back_populates="sync_logs")
    
    def __repr__(self):
        return f"<DeviceSyncLog {self.sync_type} - {self.status}>"


class DeviceSyncState(Base):
    """Device synchronization state (for differential sync)"""
    __tablename__ = "device_sync_states"
    
    device_id = Column(Integer, ForeignKey("devices.id"), primary_key=True, nullable=False)
    last_timestamp = Column(String(50))  # Last synced timestamp (YYYY-MM-DD HH:MM:SS)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    device = relationship("Device")
    
    def __repr__(self):
        return f"<DeviceSyncState device_id={self.device_id} last_ts={self.last_timestamp}>"
