"""
Position endpoints (Organization -> Position)
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel

from app.core.database import get_db
from app.api.v1.auth import get_current_user
from app.models.user import User
from app.models.position import Position
from app.utils.audit import get_audit_logger

router = APIRouter()


class PositionCreate(BaseModel):
    name: str


class PositionUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("/")
async def list_positions(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Position)
    if not include_inactive:
        q = q.filter(Position.is_active == True)  # noqa: E712
    items = q.order_by(Position.name.asc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "is_active": p.is_active,
        }
        for p in items
    ]


@router.post("/")
async def create_position(
    payload: PositionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")

    existing = db.query(Position).filter(Position.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Position already exists")

    pos = Position(name=name, is_active=True)
    db.add(pos)
    db.commit()
    db.refresh(pos)

    get_audit_logger(db).log_create(
        user_id=current_user.id,
        entity_type="Position",
        entity_id=pos.id,
        entity_data={"name": pos.name, "is_active": pos.is_active},
        request=request,
    )

    return {"id": pos.id, "name": pos.name, "is_active": pos.is_active}


@router.put("/{position_id}")
async def update_position(
    position_id: int,
    payload: PositionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pos = db.query(Position).filter(Position.id == position_id).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    before = {"name": pos.name, "is_active": pos.is_active}

    if payload.name is not None:
        new_name = payload.name.strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="Name cannot be empty")
        dup = db.query(Position).filter(Position.name == new_name, Position.id != position_id).first()
        if dup:
            raise HTTPException(status_code=400, detail="Position name already exists")
        pos.name = new_name

    if payload.is_active is not None:
        pos.is_active = payload.is_active

    db.commit()
    db.refresh(pos)

    get_audit_logger(db).log_update(
        user_id=current_user.id,
        entity_type="Position",
        entity_id=pos.id,
        before_state=before,
        after_state={"name": pos.name, "is_active": pos.is_active},
        request=request,
    )

    return {"id": pos.id, "name": pos.name, "is_active": pos.is_active}

