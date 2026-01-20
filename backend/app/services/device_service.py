"""
Device synchronization service for ZKTeco BioPro SA40
Supports PUSH (ADMS) and PULL modes
Uses Web Connector (HTTP) as primary method, pyzk as fallback
Implements differential sync (only new records)
"""
from sqlalchemy.orm import Session
from datetime import datetime
import hashlib
import json
from typing import Dict, List, Optional
from zk import ZK

from app.models.device import Device, DeviceSyncLog, DeviceSyncState
from app.models.employee import Employee
from app.models.attendance import AttendanceTransaction
from app.services.zkteco_web_connector import ZktecoWebConnector, AttendanceLog
import structlog

logger = structlog.get_logger()


class DeviceSyncService:
    """Service for synchronizing with ZKTeco devices"""
    
    def __init__(self, db: Session):
        self.db = db

    async def check_connection(self, device_id: int) -> Dict:
        """
        Check device online/offline status by attempting a connection.
        Updates Device.is_online and Device.last_seen.
        """
        device = self.db.query(Device).filter(Device.id == device_id).first()
        if not device:
            raise ValueError(f"Device {device_id} not found")

        try:
            port = device.port or 4370
            zk_password = 0
            if device.password:
                try:
                    zk_password = int(str(device.password).strip())
                except Exception:
                    zk_password = 0
            zk = ZK(
                device.ip_address,
                port=port,
                timeout=5,
                password=zk_password,
                force_udp=False,
                ommit_ping=False,
            )
            conn = zk.connect()
            try:
                # minimal round-trip
                conn.enable_device()
            finally:
                try:
                    conn.disconnect()
                except Exception:
                    pass

            device.is_online = True
            device.last_seen = datetime.utcnow()
            self.db.commit()

            return {
                "success": True,
                "device_id": device_id,
                "is_online": True,
                "last_seen": device.last_seen.isoformat() if device.last_seen else None,
            }
        except Exception as e:
            device.is_online = False
            self.db.commit()
            return {
                "success": False,
                "device_id": device_id,
                "is_online": False,
                "error": str(e),
            }
    
    def _get_last_timestamp(self, device_id: int) -> Optional[str]:
        """Get last synced timestamp for differential sync"""
        sync_state = self.db.query(DeviceSyncState).filter(
            DeviceSyncState.device_id == device_id
        ).first()
        return sync_state.last_timestamp if sync_state else None
    
    def _update_last_timestamp(self, device_id: int, timestamp: str):
        """Update last synced timestamp"""
        from app.models.device import DeviceSyncState
        sync_state = self.db.query(DeviceSyncState).filter(
            DeviceSyncState.device_id == device_id
        ).first()
        
        if sync_state:
            sync_state.last_timestamp = timestamp
        else:
            sync_state = DeviceSyncState(device_id=device_id, last_timestamp=timestamp)
            self.db.add(sync_state)
    
    async def sync_device(self, device_id: int) -> Dict:
        """
        Synchronize device (PULL mode)
        Uses Web Connector (HTTP) as primary method, pyzk as fallback
        Implements differential sync (only new records >= last_timestamp)
        """
        device = self.db.query(Device).filter(Device.id == device_id).first()
        if not device:
            raise ValueError(f"Device {device_id} not found")
        
        sync_log = DeviceSyncLog(
            device_id=device_id,
            sync_type="PULL",
            sync_direction="FROM_DEVICE",
            status="IN_PROGRESS",
            started_at=datetime.utcnow()
        )
        self.db.add(sync_log)
        self.db.commit()
        
        # Get last sync timestamp for differential sync
        last_ts = self._get_last_timestamp(device_id)
        
        device_logs: List[AttendanceLog] = []
        error_msg = None
        
        # Try Web Connector first (more stable for SA40)
        try:
            web_url = f"http://{device.ip_address}"
            web_username = device.password or "3868"  # Default from docs
            web_password = device.password or "3868"
            
            web = ZktecoWebConnector(
                base_url=web_url,
                username=web_username,
                password=web_password,
                timeout=10
            )
            
            ok, web_err = web.login()
            
            if ok:
                # Get user UIDs (paginated - CRITICAL to get all pages)
                uids, uid_err = web.list_uids()
                if uid_err:
                    error_msg = uid_err
                else:
                    # Determine date range
                    if last_ts and len(last_ts) >= 10:
                        sdate = last_ts[:10]  # YYYY-MM-DD
                    else:
                        sdate = datetime.now().strftime("%Y-%m-%d")
                    edate = datetime.now().strftime("%Y-%m-%d")
                    
                    # Fetch attendance logs
                    logs, q_err = web.fetch_attendance(sdate=sdate, edate=edate, uids=uids)
                    if q_err:
                        error_msg = q_err
                    else:
                        device_logs = logs
                        
                        # If no logs from history, try realtime buffer
                        if not device_logs:
                            rt_ok, rt_err = web.start_realtime_monitor()
                            if rt_ok:
                                # Poll realtime events
                                import time
                                for _ in range(10):  # ~20 seconds
                                    rt_logs, rt_err = web.fetch_realtime_events()
                                    if rt_err:
                                        break
                                    if rt_logs:
                                        device_logs = rt_logs
                                        break
                                    time.sleep(2)
            else:
                error_msg = web_err or "Web login failed"
        except Exception as e:
            logger.warning("Web connector failed, trying pyzk fallback", error=str(e))
            error_msg = str(e)
        
        # Fallback to pyzk if web connector failed
        if error_msg and not device_logs:
            try:
                logger.info("Trying pyzk fallback", device_id=device_id)
                zk_password = 0
                if device.password:
                    try:
                        zk_password = int(str(device.password).strip())
                    except Exception:
                        zk_password = 0
                zk = ZK(
                    device.ip_address,
                    port=device.port,
                    timeout=30,
                    password=zk_password,
                    force_udp=False,
                    ommit_ping=False
                )
                
                conn = zk.connect()
                conn.disable_device()
                pyzk_logs = conn.get_attendance()
                conn.enable_device()
                conn.disconnect()
                
                # Convert pyzk logs to AttendanceLog format
                for log in pyzk_logs:
                    device_logs.append(
                        AttendanceLog(
                            pin=str(log.user_id) if hasattr(log, 'user_id') else '',
                            timestamp=log.timestamp.strftime('%Y-%m-%d %H:%M:%S') if hasattr(log, 'timestamp') else '',
                            name=getattr(log, 'name', ''),
                            status=str(log.status) if hasattr(log, 'status') else None,
                            verification=None,
                            device_sn=device.serial_number
                        )
                    )
                error_msg = None  # Success with pyzk
            except Exception as e:
                logger.error("Both web and pyzk failed", error=str(e))
                if not error_msg:
                    error_msg = f"pyzk fallback failed: {str(e)}"
        
        if error_msg:
            sync_log.status = "FAILED"
            sync_log.error_message = error_msg
            sync_log.completed_at = datetime.utcnow()
            device.is_online = False
            self.db.commit()
            return {"success": False, "error": error_msg}
        
        if not device_logs:
            sync_log.status = "SUCCESS"
            sync_log.records_processed = 0
            sync_log.completed_at = datetime.utcnow()
            sync_log.sync_metadata = {"message": "No logs on device"}
            device.is_online = True
            device.last_seen = datetime.utcnow()
            self.db.commit()
            return {
                "success": True,
                "processed": 0,
                "skipped": 0,
                "total": 0,
                "message": "No logs on device"
            }
        
        # Find max timestamp for cursor update
        max_ts_all = None
        for log in device_logs:
            ts = log.timestamp
            if ts and (max_ts_all is None or ts > max_ts_all):
                max_ts_all = ts
        
        # Differential insert: only records >= last_ts
        logs_for_insert = device_logs
        if last_ts:
            logs_for_insert = [
                x for x in device_logs 
                if x.timestamp and x.timestamp >= last_ts
            ]
        
        # Process and store transactions
        processed = 0
        skipped = 0
        updated_names = 0
        
        for log in logs_for_insert:
            try:
                # Parse timestamp
                try:
                    punch_time = datetime.strptime(log.timestamp, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    try:
                        punch_time = datetime.strptime(log.timestamp, '%Y-%m-%d %H:%M')
                    except ValueError:
                        logger.warning("Invalid timestamp format", timestamp=log.timestamp)
                        skipped += 1
                        continue
                
                # Create transaction hash for deduplication
                hash_input = f"{log.pin}_{log.timestamp}_{device.serial_number}"
                transaction_hash = hashlib.sha256(hash_input.encode()).hexdigest()
                
                # Check if already exists
                existing = self.db.query(AttendanceTransaction).filter(
                    AttendanceTransaction.transaction_hash == transaction_hash
                ).first()
                
                if existing:
                    skipped += 1
                    # Update name if it was empty
                    if not existing.raw_payload.get('name') and log.name:
                        existing.raw_payload['name'] = log.name
                        updated_names += 1
                    continue
                
                # Get employee by pin (employee_code)
                employee = self.db.query(Employee).filter(
                    Employee.employee_code == log.pin
                ).first()
                
                # Create transaction
                transaction = AttendanceTransaction(
                    employee_code=log.pin,
                    device_sn=device.serial_number,
                    punch_time=punch_time,
                    verify_type=None,  # Will be parsed from status if needed
                    raw_payload={
                        "pin": log.pin,
                        "name": log.name,
                        "timestamp": log.timestamp,
                        "status": log.status,
                        "verification": log.verification
                    },
                    transaction_hash=transaction_hash,
                    ingestion_method="WEB" if not error_msg else "PULL",
                    employee_id=employee.id if employee else None,
                    device_id=device.id
                )
                
                self.db.add(transaction)
                processed += 1
                
            except Exception as e:
                logger.error("Error processing transaction", error=str(e), pin=log.pin)
                skipped += 1
                continue
        
        # Update name in existing records (for current date range)
        for log in device_logs:
            try:
                name = (log.name or "").strip()
                if not name:
                    continue
                
                # Find existing transaction and update name if empty
                existing = self.db.query(AttendanceTransaction).filter(
                    AttendanceTransaction.employee_code == log.pin,
                    AttendanceTransaction.punch_time == datetime.strptime(log.timestamp, '%Y-%m-%d %H:%M:%S')
                ).first()
                
                if existing and not existing.raw_payload.get('name'):
                    existing.raw_payload['name'] = name
                    updated_names += 1
            except Exception:
                pass
        
        # Update sync state cursor
        if max_ts_all:
            self._update_last_timestamp(device_id, max_ts_all)
        
        # Update device status
        device.is_online = True
        device.last_seen = datetime.utcnow()
        device.last_sync = datetime.utcnow()
        
        # Update sync log
        sync_log.status = "SUCCESS"
        sync_log.records_processed = processed
        sync_log.completed_at = datetime.utcnow()
        sync_log.sync_metadata = {
            "processed": processed,
            "skipped": skipped,
            "updated_names": updated_names,
            "total_on_device": len(device_logs),
            "last_timestamp_before": last_ts,
            "last_timestamp_after": max_ts_all
        }
        
        self.db.commit()
        
        return {
            "success": True,
            "processed": processed,
            "skipped": skipped,
            "updated_names": updated_names,
            "total": len(device_logs),
            "last_timestamp": max_ts_all
        }
    
    async def sync_employees_to_device(self, device_id: int) -> Dict:
        """
        Sync employees to device (PUSH mode)
        Uses Web Connector for creating users on device
        """
        device = self.db.query(Device).filter(Device.id == device_id).first()
        if not device:
            raise ValueError(f"Device {device_id} not found")
        
        sync_log = DeviceSyncLog(
            device_id=device_id,
            sync_type="PUSH",
            sync_direction="TO_DEVICE",
            status="IN_PROGRESS",
            started_at=datetime.utcnow()
        )
        self.db.add(sync_log)
        self.db.commit()
        
        try:
            # Get active employees
            employees = self.db.query(Employee).filter(Employee.status == "Active").all()
            
            # Use Web Connector (more reliable for SA40)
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
                raise ValueError(f"Web login failed: {err}")
            
            # Get existing users on device to avoid duplicates
            existing_users, err = web.list_users_overview()
            if err:
                logger.warning("Could not get existing users", error=err)
                existing_users = []
            
            existing_pins = {u.get("pin", "") for u in existing_users}
            
            # Sync employees
            synced = 0
            failed = 0
            
            for emp in employees:
                try:
                    # Skip if already exists on device
                    if emp.employee_code in existing_pins:
                        continue
                    
                    # Create user on device via web interface
                    created, msg = web.create_user(
                        pin=emp.employee_code,
                        name=emp.display_name,
                        card="0",
                        password="",
                        privilege="0",
                        group="1"
                    )
                    
                    if created:
                        synced += 1
                        logger.info("Employee synced to device", 
                                  employee_code=emp.employee_code, 
                                  device_id=device_id)
                    else:
                        failed += 1
                        logger.warning("Failed to sync employee", 
                                     employee_code=emp.employee_code, 
                                     error=msg)
                        
                except Exception as e:
                    failed += 1
                    logger.error("Error syncing employee", 
                               error=str(e), 
                               employee_id=emp.id)
                    continue
            
            sync_log.status = "SUCCESS"
            sync_log.records_processed = synced
            sync_log.completed_at = datetime.utcnow()
            sync_log.sync_metadata = {
                "synced": synced,
                "failed": failed,
                "total": len(employees),
                "skipped": len(employees) - synced - failed
            }
            
            device.last_sync = datetime.utcnow()
            self.db.commit()
            
            return {
                "success": True,
                "synced": synced,
                "failed": failed,
                "total": len(employees)
            }
            
        except Exception as e:
            logger.error("Employee sync failed", error=str(e), device_id=device_id)
            
            sync_log.status = "FAILED"
            sync_log.error_message = str(e)
            sync_log.completed_at = datetime.utcnow()
            self.db.commit()
            
            return {
                "success": False,
                "error": str(e)
            }
    
    async def create_user_on_device(
        self, 
        device_id: int, 
        employee_code: str, 
        name: str,
        pin: Optional[str] = None
    ) -> Dict:
        """
        Create a single user on device
        If pin is None, auto-generate next PIN
        """
        device = self.db.query(Device).filter(Device.id == device_id).first()
        if not device:
            raise ValueError(f"Device {device_id} not found")
        
        try:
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
                return {"success": False, "error": f"Login failed: {err}"}
            
            # Auto-generate PIN if not provided
            if not pin:
                next_pin, pin_err = web.get_next_pin()
                if pin_err:
                    return {"success": False, "error": f"Could not get next PIN: {pin_err}"}
                pin = next_pin or employee_code
            
            # Create user
            created, msg = web.create_user(
                pin=pin,
                name=name,
                card="0",
                password="",
                privilege="0",
                group="1"
            )
            
            if created:
                return {
                    "success": True,
                    "pin": pin,
                    "name": name,
                    "message": msg
                }
            else:
                return {
                    "success": False,
                    "error": msg
                }
                
        except Exception as e:
            logger.error("Create user on device failed", error=str(e))
            return {
                "success": False,
                "error": str(e)
            }
