"""
Policy management endpoints (configurable rules)
NO hardcoded rules allowed - all via policy config
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from pydantic import BaseModel

from app.core.database import get_db
from app.models.policy import Policy
from app.api.v1.auth import get_current_user
from app.models.user import User
from app.utils.audit import get_audit_logger

router = APIRouter()


class PolicyCreate(BaseModel):
    name: str
    policy_type: str  # SHIFT, OVERTIME, LEAVE, etc.
    config: Dict[str, Any]  # Policy configuration JSON
    is_default: bool = False


class PolicyUpdate(BaseModel):
    name: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None


@router.post("/")
async def create_policy(
    policy_data: PolicyCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create new policy"""
    # Check if name exists
    existing = db.query(Policy).filter(Policy.name == policy_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Policy with this name already exists")
    
    # If setting as default, unset other defaults of same type
    if policy_data.is_default:
        db.query(Policy).filter(
            Policy.policy_type == policy_data.policy_type,
            Policy.is_default == True
        ).update({"is_default": False})
    
    policy = Policy(
        name=policy_data.name,
        policy_type=policy_data.policy_type,
        config=policy_data.config,
        is_active=True,
        is_default=policy_data.is_default
    )
    
    db.add(policy)
    db.commit()
    db.refresh(policy)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_create(
        user_id=current_user.id,
        entity_type="Policy",
        entity_id=policy.id,
        entity_data={
            "name": policy.name,
            "policy_type": policy.policy_type,
            "is_default": policy.is_default
        },
        request=request
    )
    
    return {
        "id": policy.id,
        "name": policy.name,
        "policy_type": policy.policy_type,
        "config": policy.config,
        "is_default": policy.is_default
    }


@router.get("/")
async def list_policies(
    policy_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all policies"""
    query = db.query(Policy).filter(Policy.is_active == True)
    
    if policy_type:
        query = query.filter(Policy.policy_type == policy_type)
    
    policies = query.all()
    return [
        {
            "id": pol.id,
            "name": pol.name,
            "policy_type": pol.policy_type,
            "config": pol.config,
            "is_default": pol.is_default
        }
        for pol in policies
    ]


@router.get("/{policy_id}")
async def get_policy(
    policy_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get policy details"""
    policy = db.query(Policy).filter(Policy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    
    return {
        "id": policy.id,
        "name": policy.name,
        "policy_type": policy.policy_type,
        "config": policy.config,
        "is_active": policy.is_active,
        "is_default": policy.is_default,
        "created_at": policy.created_at.isoformat() if policy.created_at else None
    }


@router.put("/{policy_id}")
async def update_policy(
    policy_id: int,
    policy_data: PolicyUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update policy"""
    policy = db.query(Policy).filter(Policy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    
    # Store before state
    before_state = {
        "name": policy.name,
        "config": policy.config,
        "is_active": policy.is_active,
        "is_default": policy.is_default
    }
    
    # Update fields
    if policy_data.name is not None:
        policy.name = policy_data.name
    if policy_data.config is not None:
        policy.config = policy_data.config
    if policy_data.is_active is not None:
        policy.is_active = policy_data.is_active
    if policy_data.is_default is not None:
        # If setting as default, unset other defaults of same type
        if policy_data.is_default:
            db.query(Policy).filter(
                Policy.policy_type == policy.policy_type,
                Policy.id != policy_id,
                Policy.is_default == True
            ).update({"is_default": False})
        policy.is_default = policy_data.is_default
    
    db.commit()
    db.refresh(policy)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_update(
        user_id=current_user.id,
        entity_type="Policy",
        entity_id=policy.id,
        before_state=before_state,
        after_state={
            "name": policy.name,
            "config": policy.config,
            "is_active": policy.is_active,
            "is_default": policy.is_default
        },
        request=request
    )
    
    return {
        "id": policy.id,
        "name": policy.name,
        "policy_type": policy.policy_type,
        "config": policy.config,
        "is_default": policy.is_default
    }
