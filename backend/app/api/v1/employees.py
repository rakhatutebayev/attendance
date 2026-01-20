"""
Employee endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
from sqlalchemy import or_

from app.core.database import get_db
from app.models.employee import Employee
from app.models.position import Position
from app.api.v1.auth import get_current_user
from app.models.user import User

router = APIRouter()


@router.get("/")
async def list_employees(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List employees"""
    query = db.query(Employee)
    
    if status:
        query = query.filter(Employee.status == status)
    
    if search:
        query = query.filter(
            or_(
                Employee.employee_code.ilike(f"%{search}%"),
                Employee.first_name.ilike(f"%{search}%"),
                Employee.last_name.ilike(f"%{search}%")
            )
        )
    
    total = query.count()
    employees = query.offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": emp.id,
                "employee_code": emp.employee_code,
                "first_name": emp.first_name,
                "last_name": emp.last_name,
                "department": emp.department,
                "position_id": emp.position_id,
                "position_name": emp.position.name if emp.position else None,
                "lunch_break_hours": float(emp.lunch_break_hours) if emp.lunch_break_hours is not None else 1,
                "status": emp.status,
                "photo_url": f"/api/v1/employees/{emp.id}/photo" if emp.photo_path else None
            }
            for emp in employees
        ]
    }


@router.get("/{employee_id}")
async def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get employee details"""
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    return {
        "id": employee.id,
        "employee_code": employee.employee_code,
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "department": employee.department,
        "position_id": employee.position_id,
        "position_name": employee.position.name if employee.position else None,
        "lunch_break_hours": float(employee.lunch_break_hours) if employee.lunch_break_hours is not None else 1,
        "status": employee.status,
        "joining_date": employee.joining_date.isoformat() if employee.joining_date else None,
        "photo_url": f"/api/v1/employees/{employee.id}/photo" if employee.photo_path else None
    }


@router.post("/")
async def create_employee(
    employee_data: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create new employee"""
    # Check if employee code exists
    existing = db.query(Employee).filter(
        Employee.employee_code == employee_data.get("employee_code")
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee code already exists")
    
    employee = Employee(
        employee_code=employee_data["employee_code"],
        first_name=employee_data["first_name"],
        last_name=employee_data["last_name"],
        department=employee_data.get("department"),
        position_id=employee_data.get("position_id"),
        lunch_break_hours=employee_data.get("lunch_break_hours", 1),
        status=employee_data.get("status", "Active"),
        joining_date=employee_data.get("joining_date"),
        created_by=current_user.id
    )

    # Validate position if provided
    if employee.position_id:
        pos = db.query(Position).filter(Position.id == employee.position_id, Position.is_active == True).first()  # noqa: E712
        if not pos:
            raise HTTPException(status_code=400, detail="Invalid position_id")
    
    db.add(employee)
    db.commit()
    db.refresh(employee)
    
    return {"id": employee.id, "employee_code": employee.employee_code}


@router.put("/{employee_id}")
async def update_employee(
    employee_id: int,
    employee_data: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update employee (deletion forbidden, only deactivation)"""
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Update fields
    for key, value in employee_data.items():
        if hasattr(employee, key) and key not in ["id", "employee_code", "created_at"]:
            setattr(employee, key, value)

    # Validate position if provided/changed
    if "position_id" in employee_data and employee.position_id:
        pos = db.query(Position).filter(Position.id == employee.position_id, Position.is_active == True).first()  # noqa: E712
        if not pos:
            raise HTTPException(status_code=400, detail="Invalid position_id")
    
    employee.updated_by = current_user.id
    db.commit()
    
    return {"id": employee.id, "status": "updated"}


@router.post("/{employee_id}/photo")
async def upload_employee_photo(
    employee_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Upload employee photo (stored locally)"""
    from app.core.config import get_storage_paths
    import os
    import shutil
    
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Get storage path
    paths = get_storage_paths()
    photo_dir = paths["employees_photos"]
    
    # Save file
    file_ext = os.path.splitext(file.filename)[1]
    filename = f"{employee.employee_code}{file_ext}"
    file_path = os.path.join(photo_dir, filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Update employee record
    employee.photo_path = file_path
    employee.updated_by = current_user.id
    db.commit()
    
    return {"photo_url": f"/api/v1/employees/{employee_id}/photo"}
