"""
Initialize default roles and admin user
Run this script after first migration
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.user import User, Role
from app.api.v1.auth import get_password_hash
import structlog

logger = structlog.get_logger()


def init_roles(db: Session):
    """Initialize default roles"""
    roles_data = [
        {
            "name": "System Admin",
            "description": "Full system access including settings, devices, and policies",
            "permissions": '["system.admin", "hr.admin", "manager", "payroll", "auditor"]'
        },
        {
            "name": "HR Admin",
            "description": "HR administration including employees, documents, and timesheets",
            "permissions": '["hr.admin", "manager", "payroll", "auditor"]'
        },
        {
            "name": "Manager",
            "description": "Approve/reject documents, view team timesheets",
            "permissions": '["manager", "auditor"]'
        },
        {
            "name": "Payroll",
            "description": "View timesheets and export payroll data",
            "permissions": '["payroll", "auditor"]'
        },
        {
            "name": "Auditor",
            "description": "Read-only access to audit logs",
            "permissions": '["auditor"]'
        }
    ]
    
    for role_data in roles_data:
        existing = db.query(Role).filter(Role.name == role_data["name"]).first()
        if not existing:
            role = Role(
                name=role_data["name"],
                description=role_data["description"],
                permissions=role_data["permissions"]
            )
            db.add(role)
            logger.info("Role created", role=role_data["name"])
        else:
            logger.info("Role already exists", role=role_data["name"])
    
    db.commit()


def create_admin_user(db: Session, username: str = "admin", password: str = "admin123"):
    """Create default admin user"""
    existing = db.query(User).filter(User.username == username).first()
    if existing:
        logger.info("Admin user already exists", username=username)
        return existing
    
    # Get System Admin role
    admin_role = db.query(Role).filter(Role.name == "System Admin").first()
    if not admin_role:
        raise ValueError("System Admin role not found. Run init_roles() first.")
    
    admin = User(
        username=username,
        email=f"{username}@example.com",
        full_name="System Administrator",
        hashed_password=get_password_hash(password),
        is_active=True,
        is_superuser=True
    )
    admin.roles.append(admin_role)
    
    db.add(admin)
    db.commit()
    db.refresh(admin)
    
    logger.info("Admin user created", username=username)
    return admin


def main():
    """Main initialization"""
    db = SessionLocal()
    try:
        print("Initializing roles...")
        init_roles(db)
        
        print("Creating admin user...")
        admin = create_admin_user(db)
        
        print("\n✓ Initialization complete!")
        print(f"  Admin username: {admin.username}")
        print(f"  Admin password: admin123")
        print(f"  ⚠️  Please change the default password!")
        
    except Exception as e:
        logger.error("Initialization failed", error=str(e))
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
