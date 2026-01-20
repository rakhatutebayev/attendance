"""
API v1 router
"""
from fastapi import APIRouter
from app.api.v1 import employees, devices, attendance, documents, timesheets, auth, policies, positions, rules

api_router = APIRouter()

# Include all routers
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(employees.router, prefix="/employees", tags=["Employees"])
api_router.include_router(devices.router, prefix="/devices", tags=["Devices"])
api_router.include_router(attendance.router, prefix="/attendance", tags=["Attendance"])
api_router.include_router(documents.router, prefix="/documents", tags=["Documents"])
api_router.include_router(timesheets.router, prefix="/timesheets", tags=["Timesheets"])
api_router.include_router(policies.router, prefix="/policies", tags=["Policies"])
api_router.include_router(positions.router, prefix="/positions", tags=["Positions"])
api_router.include_router(rules.router, prefix="/rules", tags=["Rules"])
