"""
Device management endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import uuid
from datetime import datetime

from app.core.database import get_db
from app.models.device import Device, DeviceSyncLog
from app.api.v1.auth import get_current_user
from app.models.user import User
from app.utils.audit import get_audit_logger

router = APIRouter()

# Background sync jobs (in production, use Celery/Redis)
_sync_jobs = {}


class DeviceCreate(BaseModel):
    serial_number: str
    device_name: Optional[str] = None
    ip_address: str
    port: int = 4370
    location: Optional[str] = None
    timezone: str = "Asia/Dubai"
    password: Optional[str] = None
    connection_mode: str = "PULL"


class DeviceUpdate(BaseModel):
    device_name: Optional[str] = None
    ip_address: Optional[str] = None
    port: Optional[int] = None
    location: Optional[str] = None
    timezone: Optional[str] = None
    password: Optional[str] = None
    connection_mode: Optional[str] = None


@router.post("/")
async def create_device(
    device_data: DeviceCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create new device"""
    # Check if serial number exists
    existing = db.query(Device).filter(Device.serial_number == device_data.serial_number).first()
    if existing:
        raise HTTPException(status_code=400, detail="Device with this serial number already exists")
    
    device = Device(
        serial_number=device_data.serial_number,
        device_name=device_data.device_name,
        ip_address=device_data.ip_address,
        port=device_data.port,
        location=device_data.location,
        timezone=device_data.timezone,
        password=device_data.password,
        connection_mode=device_data.connection_mode
    )
    
    db.add(device)
    db.commit()
    db.refresh(device)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_create(
        user_id=current_user.id,
        entity_type="Device",
        entity_id=device.id,
        entity_data={
            "serial_number": device.serial_number,
            "ip_address": device.ip_address,
            "location": device.location
        },
        request=request
    )
    
    return {
        "id": device.id,
        "serial_number": device.serial_number,
        "device_name": device.device_name,
        "ip_address": device.ip_address
    }


@router.get("/")
async def list_devices(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all devices"""
    devices = db.query(Device).all()
    return [
        {
            "id": dev.id,
            "serial_number": dev.serial_number,
            "device_name": dev.device_name,
            "ip_address": dev.ip_address,
            "location": dev.location,
            "is_online": dev.is_online,
            "last_seen": dev.last_seen.isoformat() if dev.last_seen else None,
            "last_sync": dev.last_sync.isoformat() if dev.last_sync else None,
            "firmware_version": dev.firmware_version,
            "connection_mode": dev.connection_mode
        }
        for dev in devices
    ]


@router.put("/{device_id}")
async def update_device(
    device_id: int,
    device_data: DeviceUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    # Store before state
    before_state = {
        "ip_address": device.ip_address,
        "port": device.port,
        "location": device.location,
        "connection_mode": device.connection_mode
    }
    
    # Update fields
    connection_changed = False
    if device_data.device_name is not None:
        device.device_name = device_data.device_name
    if device_data.ip_address is not None:
        if device_data.ip_address != device.ip_address:
            connection_changed = True
        device.ip_address = device_data.ip_address
    if device_data.port is not None:
        if device_data.port != device.port:
            connection_changed = True
        device.port = device_data.port
    if device_data.location is not None:
        device.location = device_data.location
    if device_data.timezone is not None:
        device.timezone = device_data.timezone
    if device_data.password is not None:
        if device_data.password != device.password:
            connection_changed = True
        device.password = device_data.password
    if device_data.connection_mode is not None:
        if device_data.connection_mode != device.connection_mode:
            connection_changed = True
        device.connection_mode = device_data.connection_mode

    # If connection settings changed, reset online status until next check/sync
    if connection_changed:
        device.is_online = False
        device.last_seen = None
        device.last_sync = None
    
    db.commit()
    db.refresh(device)
    
    # Audit log
    audit_logger = get_audit_logger(db)
    audit_logger.log_update(
        user_id=current_user.id,
        entity_type="Device",
        entity_id=device.id,
        before_state=before_state,
        after_state={
            "ip_address": device.ip_address,
            "port": device.port,
            "location": device.location,
            "connection_mode": device.connection_mode
        },
        request=request
    )
    
    return {
        "id": device.id,
        "serial_number": device.serial_number,
        "device_name": device.device_name,
        "ip_address": device.ip_address
    }


@router.post("/{device_id}/check")
async def check_device_status(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Check device connectivity and update online/offline status"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    from app.services.device_service import DeviceSyncService

    svc = DeviceSyncService(db)
    result = await svc.check_connection(device_id)
    return result


@router.get("/{device_id}")
async def get_device(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get device details"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    # Get last sync log
    last_sync_log = db.query(DeviceSyncLog).filter(
        DeviceSyncLog.device_id == device_id
    ).order_by(DeviceSyncLog.started_at.desc()).first()
    
    return {
        "id": device.id,
        "serial_number": device.serial_number,
        "device_name": device.device_name,
        "ip_address": device.ip_address,
        "port": device.port,
        "location": device.location,
        "timezone": device.timezone,
        "is_online": device.is_online,
        "last_seen": device.last_seen.isoformat() if device.last_seen else None,
        "last_sync": device.last_sync.isoformat() if device.last_sync else None,
        "firmware_version": device.firmware_version,
        "connection_mode": device.connection_mode,
        "last_sync_status": last_sync_log.status if last_sync_log else None,
        "last_sync_records": last_sync_log.records_processed if last_sync_log else None
    }


@router.post("/sync/{device_id}")
async def sync_device(
    device_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Trigger device synchronization (non-blocking)
    Returns job_id immediately, use /sync/status/{job_id} to check progress
    """
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    job_id = str(uuid.uuid4())
    _sync_jobs[job_id] = {
        "device_id": device_id,
        "status": "running",
        "started_at": datetime.utcnow().isoformat(),
        "result": None
    }
    
    from app.services.device_service import DeviceSyncService
    
    async def sync_task():
        try:
            sync_service = DeviceSyncService(db)
            result = await sync_service.sync_device(device_id)
            _sync_jobs[job_id]["status"] = "completed" if result.get("success") else "failed"
            _sync_jobs[job_id]["result"] = result
        except Exception as e:
            _sync_jobs[job_id]["status"] = "failed"
            _sync_jobs[job_id]["result"] = {"success": False, "error": str(e)}
    
    background_tasks.add_task(sync_task)
    
    return {
        "success": True,
        "job_id": job_id,
        "message": "Synchronization started",
        "status_url": f"/api/v1/devices/sync/status/{job_id}"
    }


@router.get("/sync/status/{job_id}")
async def sync_status(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get synchronization job status"""
    if job_id not in _sync_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = _sync_jobs[job_id]
    return {
        "job_id": job_id,
        "status": job["status"],
        "started_at": job["started_at"],
        "result": job.get("result")
    }


@router.post("/sync/employees/{device_id}")
async def sync_employees_to_device(
    device_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Sync employees to device (non-blocking)"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    from app.services.device_service import DeviceSyncService
    
    sync_service = DeviceSyncService(db)
    result = await sync_service.sync_employees_to_device(device_id)
    
    return result


@router.post("/users/{device_id}")
async def create_user_on_device(
    device_id: int,
    employee_code: str,
    name: str,
    pin: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create user on device"""
    from app.services.device_service import DeviceSyncService
    
    sync_service = DeviceSyncService(db)
    result = await sync_service.create_user_on_device(
        device_id=device_id,
        employee_code=employee_code,
        name=name,
        pin=pin
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    return result


@router.get("/users/next-pin/{device_id}")
async def get_next_pin(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get next available PIN for device"""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    from app.services.zkteco_web_connector import ZktecoWebConnector
    
    web_url = f"http://{device.ip_address}"
    web_username = device.password or "3868"
    web_password = device.password or "3868"
    
    web = ZktecoWebConnector(
        base_url=web_url,
        username=web_username,
        password=web_password,
        timeout=10
    )
    
    ok, err = web.login()
    if not ok:
        raise HTTPException(status_code=500, detail=f"Login failed: {err}")
    
    pin, pin_err = web.get_next_pin()
    if pin_err:
        raise HTTPException(status_code=500, detail=pin_err)
    
    return {"success": True, "pin": pin}
