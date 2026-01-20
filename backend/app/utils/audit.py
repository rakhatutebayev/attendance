"""
Audit logging utilities
All critical actions must be logged
"""
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from fastapi import Request
import structlog

from app.models.audit import AuditLog
from app.models.user import User

logger = structlog.get_logger()


class AuditLogger:
    """Audit logging service"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def log_action(
        self,
        user_id: int,
        action: str,
        entity_type: str,
        entity_id: Optional[int] = None,
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        remarks: Optional[str] = None
    ) -> AuditLog:
        """
        Log an action to audit trail
        """
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_state,
            after_state=after_state,
            ip_address=ip_address,
            user_agent=user_agent,
            remarks=remarks
        )
        
        self.db.add(audit_log)
        self.db.commit()
        self.db.refresh(audit_log)
        
        logger.info(
            "Audit log created",
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            user_id=user_id
        )
        
        return audit_log
    
    def log_create(
        self,
        user_id: int,
        entity_type: str,
        entity_id: int,
        entity_data: Dict[str, Any],
        request: Optional[Request] = None
    ) -> AuditLog:
        """Log entity creation"""
        return self.log_action(
            user_id=user_id,
            action="CREATE",
            entity_type=entity_type,
            entity_id=entity_id,
            after_state=entity_data,
            ip_address=self._get_client_ip(request),
            user_agent=self._get_user_agent(request)
        )
    
    def log_update(
        self,
        user_id: int,
        entity_type: str,
        entity_id: int,
        before_state: Dict[str, Any],
        after_state: Dict[str, Any],
        request: Optional[Request] = None
    ) -> AuditLog:
        """Log entity update"""
        return self.log_action(
            user_id=user_id,
            action="UPDATE",
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_state,
            after_state=after_state,
            ip_address=self._get_client_ip(request),
            user_agent=self._get_user_agent(request)
        )
    
    def log_delete(
        self,
        user_id: int,
        entity_type: str,
        entity_id: int,
        entity_data: Dict[str, Any],
        request: Optional[Request] = None
    ) -> AuditLog:
        """Log entity deletion (soft delete)"""
        return self.log_action(
            user_id=user_id,
            action="DELETE",
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=entity_data,
            ip_address=self._get_client_ip(request),
            user_agent=self._get_user_agent(request)
        )
    
    def log_approve(
        self,
        user_id: int,
        entity_type: str,
        entity_id: int,
        entity_data: Dict[str, Any],
        remarks: Optional[str] = None,
        request: Optional[Request] = None
    ) -> AuditLog:
        """Log document approval"""
        return self.log_action(
            user_id=user_id,
            action="APPROVE",
            entity_type=entity_type,
            entity_id=entity_id,
            after_state=entity_data,
            remarks=remarks,
            ip_address=self._get_client_ip(request),
            user_agent=self._get_user_agent(request)
        )
    
    def log_reject(
        self,
        user_id: int,
        entity_type: str,
        entity_id: int,
        entity_data: Dict[str, Any],
        rejection_reason: str,
        request: Optional[Request] = None
    ) -> AuditLog:
        """Log document rejection"""
        return self.log_action(
            user_id=user_id,
            action="REJECT",
            entity_type=entity_type,
            entity_id=entity_id,
            after_state=entity_data,
            remarks=rejection_reason,
            ip_address=self._get_client_ip(request),
            user_agent=self._get_user_agent(request)
        )
    
    @staticmethod
    def _get_client_ip(request: Optional[Request]) -> Optional[str]:
        """Get client IP from request"""
        if not request:
            return None
        
        # Try X-Forwarded-For first (for reverse proxy)
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        
        # Fallback to direct client
        if request.client:
            return request.client.host
        
        return None
    
    @staticmethod
    def _get_user_agent(request: Optional[Request]) -> Optional[str]:
        """Get user agent from request"""
        if not request:
            return None
        return request.headers.get("User-Agent")


def get_audit_logger(db: Session) -> AuditLogger:
    """Get audit logger instance"""
    return AuditLogger(db)
