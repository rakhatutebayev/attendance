"""
Document models (Leave)
"""
from sqlalchemy import Column, Integer, String, DateTime, Date, Text, ForeignKey, Boolean, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Document(Base):
    """
    Leave documents (date-based)
    CRITICAL: Only APPROVED documents affect timesheet
    """
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    
    # Document type
    document_type = Column(String(50), nullable=False, index=True)
    # Types: ANNUAL_LEAVE, SICK_LEAVE, UNPAID_LEAVE, ATTENDANCE_ADJUSTMENT
    
    # Date range (inclusive)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    
    # Duration (days, inclusive). Stored for quick reporting.
    duration_days = Column(Numeric(5, 2))
    
    # Status workflow: Draft -> Submitted -> Approved/Rejected
    status = Column(String(20), nullable=False, default="Draft", index=True)
    # Statuses: Draft, Submitted, Approved, Rejected, Cancelled
    
    # Approval workflow
    submitted_at = Column(DateTime(timezone=True))
    approved_by = Column(Integer, ForeignKey("users.id"))
    approved_at = Column(DateTime(timezone=True))
    rejected_by = Column(Integer, ForeignKey("users.id"))
    rejected_at = Column(DateTime(timezone=True))
    rejection_reason = Column(Text)
    
    # Metadata
    remarks = Column(Text)
    is_locked = Column(Boolean, default=False)  # Locked when approved
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    employee = relationship("Employee", back_populates="documents")
    attachments = relationship("DocumentAttachment", back_populates="document", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Document {self.document_type} - {self.status}>"
    
    @property
    def is_approved(self) -> bool:
        """Check if document is approved (affects timesheet)"""
        return self.status == "Approved"
    
    @property
    def affects_timesheet(self) -> bool:
        """Only approved documents affect timesheet"""
        return self.is_approved


class DocumentAttachment(Base):
    """Document attachments (stored locally)"""
    __tablename__ = "document_attachments"
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    
    # File stored locally, path in DB
    file_path = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size = Column(Integer)
    mime_type = Column(String(100))
    
    # Timestamps
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
    uploaded_by = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    document = relationship("Document", back_populates="attachments")
    
    def __repr__(self):
        return f"<DocumentAttachment {self.file_name}>"
