"""
Audit log model
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class AuditLog(Base):
    """Audit trail for all critical actions"""
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    action = Column(String(100), nullable=False, index=True)  # CREATE, UPDATE, DELETE, APPROVE, etc.
    entity_type = Column(String(50), nullable=False, index=True)  # Employee, Document, etc.
    entity_id = Column(Integer, nullable=True, index=True)
    
    # Change tracking
    before_state = Column(JSON)  # State before change
    after_state = Column(JSON)   # State after change
    
    # Metadata
    ip_address = Column(String(50))
    user_agent = Column(String(500))
    remarks = Column(Text)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    # Relationships
    user = relationship("User")
    
    def __repr__(self):
        return f"<AuditLog {self.action} {self.entity_type} by {self.user_id}>"
