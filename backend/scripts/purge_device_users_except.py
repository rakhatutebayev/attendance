"""
Purge device users except a given PIN (UserID).

This script connects to a ZKTeco device via the ZK (pyzk) protocol and deletes
all users except the one you keep (default: 3868).

Usage examples:
  cd backend
  python3 scripts/purge_device_users_except.py --device-id 1 --keep-pin 3868 --yes

  # Or connect directly (without DB):
  python3 scripts/purge_device_users_except.py --ip 192.168.1.201 --port 4370 --password 0 --keep-pin 3868 --yes

Safety:
  - By default it runs in DRY-RUN mode and only prints what it would delete.
  - Add --yes to actually delete.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from zk import ZK

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import SessionLocal  # noqa: E402
from app.models.device import Device  # noqa: E402


@dataclass
class ConnParams:
    ip: str
    port: int
    password: int


def _parse_password(p: Optional[str]) -> int:
    if p is None:
        return 0
    s = str(p).strip()
    if not s:
        return 0
    try:
        return int(s)
    except Exception:
        return 0


def _get_conn_params(device_id: Optional[int], ip: Optional[str], port: Optional[int], password: Optional[str]) -> ConnParams:
    if device_id is not None:
        db = SessionLocal()
        try:
            dev = db.query(Device).filter(Device.id == device_id).first()
            if not dev:
                raise SystemExit(f"Device not found: id={device_id}")
            return ConnParams(
                ip=dev.ip_address,
                port=int(dev.port or 4370),
                password=_parse_password(dev.password),
            )
        finally:
            db.close()

    if not ip:
        raise SystemExit("Provide --device-id or --ip")

    return ConnParams(
        ip=ip,
        port=int(port or 4370),
        password=_parse_password(password),
    )


def purge_users_except(params: ConnParams, keep_pin: str, do_delete: bool) -> Tuple[int, int, int]:
    """
    Returns: (total_users, kept, deleted)
    """
    zk = ZK(
        params.ip,
        port=params.port,
        timeout=10,
        password=params.password,
        force_udp=False,
        ommit_ping=False,
    )

    conn = zk.connect()
    deleted = 0
    kept = 0
    try:
        conn.disable_device()
        users = conn.get_users() or []

        for u in users:
            # In pyzk: u.user_id == PIN (string), u.uid == internal uid (int)
            user_id = str(getattr(u, "user_id", "") or "").strip()
            uid = getattr(u, "uid", None)

            if user_id == str(keep_pin):
                kept += 1
                continue

            # Skip empty/invalid
            if not user_id or uid is None:
                continue

            if do_delete:
                conn.delete_user(uid=uid)
                deleted += 1
                print(f"DELETED user_id={user_id} uid={uid}")
            else:
                print(f"DRY-RUN delete user_id={user_id} uid={uid}")

        return len(users), kept, deleted
    finally:
        try:
            conn.enable_device()
        except Exception:
            pass
        try:
            conn.disconnect()
        except Exception:
            pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device-id", type=int, default=None, help="Device id from DB (recommended)")
    ap.add_argument("--ip", type=str, default=None, help="Device IP (if not using --device-id)")
    ap.add_argument("--port", type=int, default=4370, help="Device port (default: 4370)")
    ap.add_argument("--password", type=str, default=None, help="Device password for ZK protocol (integer)")
    ap.add_argument("--keep-pin", type=str, default="3868", help="PIN/UserID to keep (default: 3868)")
    ap.add_argument("--yes", action="store_true", help="Actually delete (without this flag: dry-run)")
    args = ap.parse_args()

    params = _get_conn_params(args.device_id, args.ip, args.port, args.password)
    print(f"Target device: {params.ip}:{params.port} (password={params.password})")
    print(f"Keep PIN: {args.keep_pin}")
    print("Mode:", "DELETE" if args.yes else "DRY-RUN")

    total, kept, deleted = purge_users_except(params, keep_pin=str(args.keep_pin), do_delete=bool(args.yes))
    print(f"Done. total_users={total} kept={kept} deleted={deleted}")


if __name__ == "__main__":
    main()

