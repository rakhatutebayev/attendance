"""
Rules endpoints (simple UI-friendly settings)

Currently supports default SHIFT rules:
 - weekend_days (Weekend1/Weekend2)
 - work_start_time / work_end_time
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any

from app.core.database import get_db
from app.api.v1.auth import get_current_user
from app.models.user import User
from app.models.policy import Policy
from app.utils.audit import get_audit_logger

router = APIRouter()


DEFAULT_SHIFT_POLICY_NAME = "Default Shift Policy"


def _default_shift_config() -> Dict[str, Any]:
    return {
        "working_hours_per_day": 8,
        "weekend_days": ["Friday", "Saturday"],
        "rounding_minutes": 15,
        # Overtime rounding: by default only full hours count as OT
        "overtime_rounding_minutes": 60,
        "overtime_rounding_mode": "floor",  # floor | nearest
        "overtime_min_minutes": 60,
        "work_start_time": "09:00",
        "work_end_time": "17:00",
        # Optional night window defaults used by calculation
        "night_shift_start": "22:00",
        "night_shift_end": "06:00",
    }


def _get_or_create_default_shift_policy(db: Session) -> Policy:
    pol = (
        db.query(Policy)
        .filter(Policy.policy_type == "SHIFT", Policy.is_default == True)  # noqa: E712
        .first()
    )
    if pol:
        return pol

    pol = Policy(
        name=DEFAULT_SHIFT_POLICY_NAME,
        policy_type="SHIFT",
        config=_default_shift_config(),
        is_active=True,
        is_default=True,
    )
    db.add(pol)
    db.commit()
    db.refresh(pol)
    return pol


class ShiftRulesOut(BaseModel):
    policy_id: int
    weekend_days: List[str]
    work_start_time: str
    work_end_time: str


class ShiftRulesUpdate(BaseModel):
    weekend1: str = Field(..., description="Day name, e.g. Friday")
    weekend2: str = Field(..., description="Day name, e.g. Saturday")
    work_start_time: str = Field(..., description="HH:MM")
    work_end_time: str = Field(..., description="HH:MM")


@router.get("/shift", response_model=ShiftRulesOut)
async def get_shift_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pol = _get_or_create_default_shift_policy(db)
    cfg = pol.config or {}
    weekend_days = cfg.get("weekend_days") or ["Friday", "Saturday"]
    work_start_time = cfg.get("work_start_time") or "09:00"
    work_end_time = cfg.get("work_end_time") or "17:00"
    return {
        "policy_id": pol.id,
        "weekend_days": weekend_days,
        "work_start_time": work_start_time,
        "work_end_time": work_end_time,
    }


@router.put("/shift", response_model=ShiftRulesOut)
async def update_shift_rules(
    payload: ShiftRulesUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.weekend1 == payload.weekend2:
        raise HTTPException(status_code=400, detail="Weekend1 and Weekend2 must be different")

    pol = _get_or_create_default_shift_policy(db)
    before = {"config": pol.config}

    cfg = dict(_default_shift_config())
    if isinstance(pol.config, dict):
        cfg.update(pol.config)

    cfg["weekend_days"] = [payload.weekend1, payload.weekend2]
    cfg["work_start_time"] = payload.work_start_time
    cfg["work_end_time"] = payload.work_end_time

    pol.config = cfg
    pol.is_active = True
    pol.is_default = True
    db.commit()
    db.refresh(pol)

    get_audit_logger(db).log_update(
        user_id=current_user.id,
        entity_type="Rules",
        entity_id=pol.id,
        before_state=before,
        after_state={"config": pol.config},
        request=request,
    )

    return {
        "policy_id": pol.id,
        "weekend_days": cfg.get("weekend_days") or ["Friday", "Saturday"],
        "work_start_time": cfg.get("work_start_time") or "09:00",
        "work_end_time": cfg.get("work_end_time") or "17:00",
    }

