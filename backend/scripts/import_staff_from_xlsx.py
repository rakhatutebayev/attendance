"""
Import staff from docs/parsed_staff.xlsx into Employees (and Positions).

Expected columns (case-insensitive):
 - ID            -> employee_code
 - First Name    -> first_name
 - Last Name     -> last_name
 - Position      -> Position.name (created if missing)

Run:
  cd backend
  python3 scripts/import_staff_from_xlsx.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

from openpyxl import load_workbook
from sqlalchemy import text

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.models.employee import Employee  # noqa: E402
from app.models.position import Position  # noqa: E402


WORKSPACE_ROOT = Path("/Users/rakhat/Documents/webhosting/Zenon Attendance")
BACKEND_ROOT_PARENT = Path(__file__).resolve().parents[2]
DEFAULT_XLSX = BACKEND_ROOT_PARENT / "docs" / "parsed_staff.xlsx"


def _normalize_header(v: Any) -> str:
    return str(v or "").strip().lower()


def _sqlite_employee_schema_migration_if_needed() -> None:
    """Dev-only: migrate employees table from full_name to first_name/last_name if needed."""
    if not str(engine.url).startswith("sqlite"):
        return

    with engine.connect() as conn:
        cols = conn.execute(text("PRAGMA table_info(employees)")).fetchall()
        if not cols:
            return

        col_names = {c[1] for c in cols}
        if "full_name" not in col_names:
            return
        if "first_name" in col_names and "last_name" in col_names:
            return

        conn.execute(text("PRAGMA foreign_keys=OFF"))
        conn.execute(text("BEGIN"))
        has_position_id = "position_id" in col_names

        conn.execute(
            text(
                """
                CREATE TABLE employees__new (
                  id INTEGER NOT NULL PRIMARY KEY,
                  employee_code VARCHAR(50) NOT NULL,
                  first_name VARCHAR(150) NOT NULL,
                  last_name VARCHAR(150) NOT NULL,
                  department VARCHAR(100),
                  status VARCHAR(20) NOT NULL,
                  joining_date DATE,
                  photo_path VARCHAR(500),
                  shift_policy_id INTEGER,
                  position_id INTEGER,
                  created_at DATETIME,
                  updated_at DATETIME,
                  created_by INTEGER,
                  updated_by INTEGER,
                  UNIQUE(employee_code)
                )
                """
            )
        )

        if has_position_id:
            conn.execute(
                text(
                    """
                    INSERT INTO employees__new (
                      id, employee_code, first_name, last_name, department,
                      status, joining_date, photo_path, shift_policy_id, position_id,
                      created_at, updated_at, created_by, updated_by
                    )
                    SELECT
                      id,
                      employee_code,
                      COALESCE(full_name, '') AS first_name,
                      '' AS last_name,
                      department,
                      status,
                      joining_date,
                      photo_path,
                      shift_policy_id,
                      position_id,
                      created_at,
                      updated_at,
                      created_by,
                      updated_by
                    FROM employees
                    """
                )
            )
        else:
            conn.execute(
                text(
                    """
                    INSERT INTO employees__new (
                      id, employee_code, first_name, last_name, department,
                      status, joining_date, photo_path, shift_policy_id,
                      created_at, updated_at, created_by, updated_by
                    )
                    SELECT
                      id,
                      employee_code,
                      COALESCE(full_name, '') AS first_name,
                      '' AS last_name,
                      department,
                      status,
                      joining_date,
                      photo_path,
                      shift_policy_id,
                      created_at,
                      updated_at,
                      created_by,
                      updated_by
                    FROM employees
                    """
                )
            )

        conn.execute(text("DROP TABLE employees"))
        conn.execute(text("ALTER TABLE employees__new RENAME TO employees"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_employees_employee_code ON employees(employee_code)"))
        conn.execute(text("COMMIT"))
        conn.execute(text("PRAGMA foreign_keys=ON"))


def import_staff(xlsx_path: Path) -> Dict[str, int]:
    wb = load_workbook(xlsx_path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]

    header_row = next(ws.iter_rows(values_only=True))
    headers = [_normalize_header(h) for h in header_row]
    idx = {h: i for i, h in enumerate(headers)}

    def get(row: tuple, key: str) -> Optional[str]:
        i = idx.get(key)
        if i is None or i >= len(row):
            return None
        v = row[i]
        if v is None:
            return None
        return str(v).strip()

    required = ["id", "first name", "last name"]
    for r in required:
        if r not in idx:
            raise RuntimeError(f"Missing required column '{r}'. Found: {headers}")

    created_positions = 0
    created_employees = 0
    updated_employees = 0

    db = SessionLocal()
    try:
        for row in ws.iter_rows(min_row=2, values_only=True):
            code = (get(row, "id") or "").strip()
            first_name = (get(row, "first name") or "").strip()
            last_name = (get(row, "last name") or "").strip()
            pos_name = (get(row, "position") or "").strip()

            if not code or not first_name:
                continue
            if not last_name:
                last_name = ""

            position_id = None
            if pos_name:
                pos = db.query(Position).filter(Position.name == pos_name).first()
                if not pos:
                    pos = Position(name=pos_name, is_active=True)
                    db.add(pos)
                    db.flush()
                    created_positions += 1
                position_id = pos.id

            emp = db.query(Employee).filter(Employee.employee_code == code).first()
            if not emp:
                emp = Employee(
                    employee_code=code,
                    first_name=first_name,
                    last_name=last_name,
                    position_id=position_id,
                    status="Active",
                )
                db.add(emp)
                created_employees += 1
            else:
                changed = False
                if emp.first_name != first_name:
                    emp.first_name = first_name
                    changed = True
                if emp.last_name != last_name:
                    emp.last_name = last_name
                    changed = True
                if position_id != emp.position_id:
                    emp.position_id = position_id
                    changed = True
                if changed:
                    updated_employees += 1

        db.commit()
        return {
            "created_positions": created_positions,
            "created_employees": created_employees,
            "updated_employees": updated_employees,
        }
    finally:
        db.close()


def main() -> None:
    xlsx_path = DEFAULT_XLSX
    if not xlsx_path.exists():
        raise SystemExit(f"File not found: {xlsx_path}")

    # Ensure tables exist, then migrate dev SQLite schema if needed
    Base.metadata.create_all(bind=engine)
    _sqlite_employee_schema_migration_if_needed()

    result = import_staff(xlsx_path)
    print("Import finished:", result)


if __name__ == "__main__":
    main()

