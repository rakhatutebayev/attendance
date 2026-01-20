# System Architecture

## Overview

HR Attendance & Timesheet System is a full-stack web application designed for UAE companies to manage employee attendance, leaves, and generate compliant timesheets.

## Technology Stack

### Backend
- **Framework**: FastAPI (async Python web framework)
- **ORM**: SQLAlchemy 2.x
- **Database**: PostgreSQL 13+ (timezone: Asia/Dubai)
- **Migrations**: Alembic
- **Background Jobs**: Celery + Redis
- **ASGI Server**: Uvicorn + Gunicorn

### Frontend
- **Framework**: React 18 + TypeScript
- **Build Tool**: Vite
- **UI Library**: Material UI (MUI)
- **State Management**: TanStack Query
- **Forms**: React Hook Form + Zod validation
- **Routing**: React Router

### Infrastructure
- **OS**: CentOS 7.9
- **Deployment**: Docker Compose (recommended) or systemd
- **Reverse Proxy**: Nginx
- **File Storage**: Local filesystem (mandatory)

## Architecture Principles

### 1. Immutable Attendance Data
- Raw attendance transactions are **never edited or deleted**
- All transactions stored with deduplication hash
- Source of truth for all calculations

### 2. Document Approval Workflow
- **CRITICAL**: Only **Approved** documents affect timesheet
- Rejected/Not Approved documents are stored for audit only
- Workflow: Draft → Submitted → Approved/Rejected

### 3. Local File Storage
- All files stored on local filesystem (not in database)
- Database stores only file paths/metadata
- Configurable storage path with validation

### 4. UAE Compliance
- Timesheet calculations follow UAE labor laws
- Configurable policies (no hardcoded rules)
- Support for Ramadan hours, public holidays, weekend rules

## Database Schema

### Core Tables
- `employees` - Employee master data
- `devices` - ZKTeco device registry
- `attendance_transactions` - Raw immutable attendance data
- `documents` - Leave/Sick/Permission documents
- `daily_timesheets` - Calculated daily attendance
- `monthly_timesheets` - Monthly summaries
- `users` - System users
- `roles` - RBAC roles
- `policies` - Work policies (configurable)
- `audit_logs` - Full audit trail

## API Structure

```
/api/v1/
  /auth          - Authentication
  /employees     - Employee management
  /devices       - Device management & sync
  /attendance    - Attendance transactions
  /documents     - Leave/Sick/Permission
  /timesheets    - Timesheet calculation & export
  /policies      - Policy management
```

## Device Integration

### ZKTeco BioPro SA40
- **PUSH Mode** (Primary): Device sends data via ADMS
- **PULL Mode** (Fallback): System polls device periodically
- Direct integration (no BioTime)
- Employee synchronization (create/update/disable)

## Timesheet Calculation Flow

1. **Raw Data Collection**: Attendance transactions from devices
2. **Document Processing**: Apply approved leave/permission documents
3. **Daily Calculation**: Calculate check-in/out, worked hours, overtime
4. **Policy Application**: Apply rounding, weekend rules, holiday rules
5. **Monthly Aggregation**: Summarize for payroll export

## Security

- JWT-based authentication
- Role-based access control (RBAC)
- Full audit logging
- No hard deletes (soft delete via status)
- File upload validation

## Deployment

### Docker (Recommended)
- Multi-container setup
- PostgreSQL + Redis + Backend + Frontend
- Volume mounts for storage

### Manual (CentOS 7.9)
- Python 3.9 via pyenv (NOT system Python 2.7)
- systemd services
- Nginx reverse proxy
- SELinux compatible

## File Storage Structure

```
/data/hr_storage/
  employees/photos/        - Employee photos
  leaves/attachments/      - Document attachments
  exports/                 - Payroll exports
```

## Key Features

✅ Employee Master Data Management  
✅ Direct ZKTeco Device Integration  
✅ Leave/Sick/Permission with Approval Workflow  
✅ UAE-Compliant Timesheet Calculation  
✅ Payroll Export (CSV/Excel)  
✅ RBAC (5 roles)  
✅ Full Audit Trail  
✅ Local File Storage  
✅ Configurable Policies  

## Development Workflow

1. Backend: `cd backend && python3.9 -m venv venv && source venv/bin/activate && pip install -r requirements.txt`
2. Frontend: `cd frontend && npm install`
3. Database: `alembic upgrade head`
4. Run: `uvicorn app.main:app --reload` (backend) and `npm run dev` (frontend)

## Testing

- Backend: pytest
- Frontend: Jest + React Testing Library (to be added)
- Integration tests for device sync
- Timesheet calculation tests
