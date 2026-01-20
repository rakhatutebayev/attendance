"""
Document management endpoints (Leave)
CRITICAL: Only APPROVED documents affect timesheet
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, date
from pydantic import BaseModel

from app.core.database import get_db
from app.models.document import Document, DocumentAttachment
from app.api.v1.auth import get_current_user
from app.models.user import User
from app.utils.audit import get_audit_logger
from app.utils.storage import storage_manager
import structlog

logger = structlog.get_logger()
router = APIRouter()


class DocumentCreate(BaseModel):
    employee_id: int
    document_type: str  # ANNUAL_LEAVE, SICK_LEAVE, UNPAID_LEAVE, ATTENDANCE_ADJUSTMENT
    start_date: date
    end_date: date
    remarks: Optional[str] = None


class DocumentUpdate(BaseModel):
    employee_id: Optional[int] = None
    document_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    remarks: Optional[str] = None


class DocumentReject(BaseModel):
    rejection_reason: str


@router.get("/")
async def list_documents(
    employee_id: Optional[int] = None,
    status: Optional[str] = None,
    document_type: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List documents"""
    query = db.query(Document)
    
    if employee_id:
        query = query.filter(Document.employee_id == employee_id)
    
    if status:
        query = query.filter(Document.status == status)
    
    if document_type:
        query = query.filter(Document.document_type == document_type)
    
    total = query.count()
    documents = query.order_by(Document.created_at.desc()).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": doc.id,
                "employee_id": doc.employee_id,
                "document_type": doc.document_type,
                "start_date": doc.start_date.isoformat() if doc.start_date else None,
                "end_date": doc.end_date.isoformat() if doc.end_date else None,
                "status": doc.status,
                "duration_days": float(doc.duration_days) if doc.duration_days else None,
                "remarks": doc.remarks,
                "rejection_reason": doc.rejection_reason,
                "approved_at": doc.approved_at.isoformat() if doc.approved_at else None
            }
            for doc in documents
        ]
    }


@router.post("/")
async def create_document(
    document_data: DocumentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create new document (status: Draft)"""
    from app.models.employee import Employee
    from decimal import Decimal
    
    # Validate employee exists
    employee = db.query(Employee).filter(Employee.id == document_data.employee_id).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    if document_data.document_type == "PERMISSION":
        raise HTTPException(status_code=400, detail="PERMISSION document type is not supported")
    if document_data.end_date < document_data.start_date:
        raise HTTPException(status_code=400, detail="end_date must be >= start_date")
    
    # Calculate duration
    duration_days = Decimal(str((document_data.end_date - document_data.start_date).days + 1))
    
    # Create document
    document = Document(
        employee_id=document_data.employee_id,
        document_type=document_data.document_type,
        start_date=document_data.start_date,
        end_date=document_data.end_date,
        duration_days=duration_days,
        status="Draft",
        remarks=document_data.remarks,
        created_by=current_user.id
    )
    
    db.add(document)
    db.commit()
    db.refresh(document)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_create(
        user_id=current_user.id,
        entity_type="Document",
        entity_id=document.id,
        entity_data={
            "document_type": document.document_type,
            "status": document.status,
            "employee_id": document.employee_id
        },
        request=request
    )
    
    return {
        "id": document.id,
        "status": document.status,
        "affects_timesheet": False  # Draft does not affect
    }


@router.put("/{document_id}")
async def update_document(
    document_id: int,
    document_data: DocumentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update document (only if status is Draft)"""
    from app.models.employee import Employee
    from decimal import Decimal

    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.status != "Draft":
        raise HTTPException(status_code=400, detail="Can only update documents in Draft status")
    
    if document.is_locked:
        raise HTTPException(status_code=400, detail="Document is locked")
    
    # Store before state for audit
    before_state = {
        "status": document.status,
        "employee_id": document.employee_id,
        "document_type": document.document_type,
        "start_date": document.start_date.isoformat() if document.start_date else None,
        "end_date": document.end_date.isoformat() if document.end_date else None
    }
    
    # Update fields
    if document_data.employee_id is not None:
        emp = db.query(Employee).filter(Employee.id == document_data.employee_id).first()
        if not emp:
            raise HTTPException(status_code=404, detail="Employee not found")
        document.employee_id = document_data.employee_id
    if document_data.document_type is not None:
        if document_data.document_type == "PERMISSION":
            raise HTTPException(status_code=400, detail="PERMISSION document type is not supported")
        document.document_type = document_data.document_type
    if document_data.start_date is not None:
        document.start_date = document_data.start_date
    if document_data.end_date is not None:
        document.end_date = document_data.end_date
    if document_data.remarks is not None:
        document.remarks = document_data.remarks

    if document.end_date < document.start_date:
        raise HTTPException(status_code=400, detail="end_date must be >= start_date")

    # Recalculate duration (inclusive days)
    duration_days = Decimal(str((document.end_date - document.start_date).days + 1))
    document.duration_days = duration_days
    
    db.commit()
    db.refresh(document)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_update(
        user_id=current_user.id,
        entity_type="Document",
        entity_id=document.id,
        before_state=before_state,
        after_state={
            "status": document.status,
            "employee_id": document.employee_id,
            "document_type": document.document_type,
            "start_date": document.start_date.isoformat() if document.start_date else None,
            "end_date": document.end_date.isoformat() if document.end_date else None
        },
        request=request
    )
    
    return {
        "id": document.id,
        "status": document.status
    }


@router.post("/{document_id}/submit")
async def submit_document(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Submit document (Draft -> Submitted)"""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.status != "Draft":
        raise HTTPException(status_code=400, detail="Can only submit documents in Draft status")
    
    # Update status
    document.status = "Submitted"
    document.submitted_at = datetime.utcnow()
    
    db.commit()
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_action(
        user_id=current_user.id,
        action="SUBMIT",
        entity_type="Document",
        entity_id=document.id,
        after_state={"status": "Submitted"},
        request=request
    )
    
    return {"status": "submitted", "affects_timesheet": False}


@router.post("/{document_id}/approve")
async def approve_document(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Approve document (Submitted -> Approved)
    CRITICAL: Only approved documents affect timesheet
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.status != "Submitted":
        raise HTTPException(status_code=400, detail="Document must be in Submitted status")
    
    # Store before state for audit
    before_state = {
        "status": document.status,
        "affects_timesheet": False
    }
    
    # Approve document
    document.status = "Approved"
    document.approved_by = current_user.id
    document.approved_at = datetime.utcnow()
    document.is_locked = True  # Lock approved documents
    
    db.commit()
    db.refresh(document)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_approve(
        user_id=current_user.id,
        entity_type="Document",
        entity_id=document.id,
        entity_data={
            "status": "Approved",
            "affects_timesheet": True  # CRITICAL: Approved affects timesheet
        },
        request=request
    )
    
    # TODO: Trigger timesheet recalculation via background job
    logger.info("Document approved - timesheet recalculation required", document_id=document_id)
    
    return {
        "status": "approved",
        "affects_timesheet": True,  # CRITICAL: Only approved affect timesheet
        "approved_at": document.approved_at.isoformat()
    }


@router.post("/{document_id}/reject")
async def reject_document(
    document_id: int,
    reject_data: DocumentReject,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Reject document (Submitted -> Rejected)
    CRITICAL: Rejected documents do NOT affect timesheet
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if document.status != "Submitted":
        raise HTTPException(status_code=400, detail="Document must be in Submitted status")
    
    # Store before state for audit
    before_state = {
        "status": document.status,
        "affects_timesheet": False
    }
    
    # Reject document
    document.status = "Rejected"
    document.rejected_by = current_user.id
    document.rejected_at = datetime.utcnow()
    document.rejection_reason = reject_data.rejection_reason
    
    db.commit()
    db.refresh(document)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_reject(
        user_id=current_user.id,
        entity_type="Document",
        entity_id=document.id,
        entity_data={
            "status": "Rejected",
            "affects_timesheet": False  # CRITICAL: Rejected does NOT affect
        },
        rejection_reason=reject_data.rejection_reason,
        request=request
    )
    
    return {
        "status": "rejected",
        "affects_timesheet": False,  # CRITICAL: Rejected does NOT affect timesheet
        "rejection_reason": document.rejection_reason
    }
