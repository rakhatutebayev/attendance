#!/bin/bash
# Initialize database and create initial data

set -e

echo "Initializing HR Attendance System Database..."

# Run migrations
cd backend
source venv/bin/activate
alembic upgrade head

# Create initial roles
python3 << EOF
from app.core.database import SessionLocal
from app.models.user import Role

db = SessionLocal()

roles = [
    {"name": "System Admin", "description": "Full system access"},
    {"name": "HR Admin", "description": "HR management access"},
    {"name": "Manager", "description": "Document approval access"},
    {"name": "Payroll", "description": "Payroll export access"},
    {"name": "Auditor", "description": "Read-only access"},
]

for role_data in roles:
    existing = db.query(Role).filter(Role.name == role_data["name"]).first()
    if not existing:
        role = Role(**role_data)
        db.add(role)

db.commit()
db.close()

print("Initial roles created")
EOF

# Create default policy
python3 << EOF
from app.core.database import SessionLocal
from app.models.policy import Policy
import json

db = SessionLocal()

default_config = {
    "working_hours_per_day": 8,
    "weekend_days": ["Friday", "Saturday"],
    "public_holidays": [],
    "ramadan_hours": 6,
    "night_shift_start": "22:00",
    "night_shift_end": "06:00",
    "rounding_minutes": 15
}

existing = db.query(Policy).filter(Policy.name == "Default UAE Policy").first()
if not existing:
    policy = Policy(
        name="Default UAE Policy",
        policy_type="SHIFT",
        config=default_config,
        is_active=True,
        is_default=True
    )
    db.add(policy)
    db.commit()
    print("Default policy created")

db.close()
EOF

echo "Database initialization complete!"
