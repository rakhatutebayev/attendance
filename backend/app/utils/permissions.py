"""
RBAC Permissions utilities
Role-based access control for endpoints
"""
from functools import wraps
from fastapi import HTTPException, Depends
from sqlalchemy.orm import Session

from app.models.user import User, Role
from app.api.v1.auth import get_current_user
from app.core.database import get_db
import structlog

logger = structlog.get_logger()

# Permission constants
PERMISSION_SYSTEM_ADMIN = "system.admin"
PERMISSION_HR_ADMIN = "hr.admin"
PERMISSION_MANAGER = "manager"
PERMISSION_PAYROLL = "payroll"
PERMISSION_AUDITOR = "auditor"

# Role to permission mapping
ROLE_PERMISSIONS = {
    "System Admin": [
        PERMISSION_SYSTEM_ADMIN,
        PERMISSION_HR_ADMIN,
        PERMISSION_MANAGER,
        PERMISSION_PAYROLL,
        PERMISSION_AUDITOR
    ],
    "HR Admin": [
        PERMISSION_HR_ADMIN,
        PERMISSION_MANAGER,
        PERMISSION_PAYROLL,
        PERMISSION_AUDITOR
    ],
    "Manager": [
        PERMISSION_MANAGER,
        PERMISSION_AUDITOR
    ],
    "Payroll": [
        PERMISSION_PAYROLL,
        PERMISSION_AUDITOR
    ],
    "Auditor": [
        PERMISSION_AUDITOR
    ]
}


def require_permission(permission: str):
    """
    Decorator to require specific permission for endpoint
    Usage: @require_permission(PERMISSION_HR_ADMIN)
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get current_user from kwargs (passed by Depends)
            current_user = None
            for key, value in kwargs.items():
                if isinstance(value, User):
                    current_user = value
                    break
            
            if not current_user:
                # Try to get from args
                for arg in args:
                    if isinstance(arg, User):
                        current_user = arg
                        break
            
            if not current_user:
                raise HTTPException(status_code=403, detail="Authentication required")
            
            # Check if superuser
            if current_user.is_superuser:
                return await func(*args, **kwargs)
            
            # Get user roles
            db = None
            for key, value in kwargs.items():
                if isinstance(value, Session):
                    db = value
                    break
            
            if not db:
                # Try to get from args
                for arg in args:
                    if isinstance(arg, Session):
                        db = arg
                        break
            
            if not db:
                raise HTTPException(status_code=500, detail="Database session not found")
            
            # Get user roles from database
            user = db.query(User).filter(User.id == current_user.id).first()
            if not user:
                raise HTTPException(status_code=403, detail="User not found")
            
            # Check if user has required permission via roles
            user_permissions = set()
            for role in user.roles:
                role_perms = ROLE_PERMISSIONS.get(role.name, [])
                user_permissions.update(role_perms)
            
            if permission not in user_permissions:
                logger.warning(
                    "Permission denied",
                    user_id=current_user.id,
                    username=current_user.username,
                    required_permission=permission,
                    user_permissions=list(user_permissions)
                )
                raise HTTPException(
                    status_code=403,
                    detail=f"Permission denied: {permission} required"
                )
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def require_role(role_name: str):
    """
    Decorator to require specific role
    Usage: @require_role("HR Admin")
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = None
            for key, value in kwargs.items():
                if isinstance(value, User):
                    current_user = value
                    break
            
            if not current_user:
                raise HTTPException(status_code=403, detail="Authentication required")
            
            if current_user.is_superuser:
                return await func(*args, **kwargs)
            
            # Get user roles
            db = None
            for key, value in kwargs.items():
                if isinstance(value, Session):
                    db = value
                    break
            
            if not db:
                raise HTTPException(status_code=500, detail="Database session not found")
            
            user = db.query(User).filter(User.id == current_user.id).first()
            if not user:
                raise HTTPException(status_code=403, detail="User not found")
            
            # Check if user has required role
            user_roles = {role.name for role in user.roles}
            if role_name not in user_roles:
                raise HTTPException(
                    status_code=403,
                    detail=f"Role required: {role_name}"
                )
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def get_user_permissions(user: User, db: Session) -> set:
    """Get all permissions for a user"""
    if user.is_superuser:
        # Superuser has all permissions
        all_perms = set()
        for perms in ROLE_PERMISSIONS.values():
            all_perms.update(perms)
        return all_perms
    
    user_permissions = set()
    db_user = db.query(User).filter(User.id == user.id).first()
    if db_user:
        for role in db_user.roles:
            role_perms = ROLE_PERMISSIONS.get(role.name, [])
            user_permissions.update(role_perms)
    
    return user_permissions


def has_permission(user: User, permission: str, db: Session) -> bool:
    """Check if user has specific permission"""
    return permission in get_user_permissions(user, db)


def has_role(user: User, role_name: str, db: Session) -> bool:
    """Check if user has specific role"""
    if user.is_superuser:
        return True
    
    db_user = db.query(User).filter(User.id == user.id).first()
    if not db_user:
        return False
    
    user_roles = {role.name for role in db_user.roles}
    return role_name in user_roles
