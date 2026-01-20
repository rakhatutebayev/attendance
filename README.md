# HR Attendance & Timesheet System (UAE)

Enterprise-grade HR Attendance & Timesheet management system for UAE companies with direct ZKTeco BioPro SA40 integration.

## Technology Stack

### Backend
- Python 3.9+ (via pyenv/SCL, NOT system Python 2.7)
- FastAPI
- SQLAlchemy 2.x
- Alembic (migrations)
- PostgreSQL 13+
- Redis (cache/broker)
- Celery/RQ (background jobs)
- Uvicorn + Gunicorn

### Frontend
- React + TypeScript
- Vite
- Material UI (MUI)
- TanStack Query
- React Hook Form + Zod

### Infrastructure
- CentOS 7.9
- Docker + Docker Compose (recommended)
- Nginx (reverse proxy)
- Local file storage (mandatory)

## Project Structure

```
hr-attendance-system/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
├── docker/
│   ├── docker-compose.yml
│   └── Dockerfile.backend
│   └── Dockerfile.frontend
├── scripts/
│   └── deploy.sh
└── README.md
```

## Quick Start

### Prerequisites
- Python 3.9+ (via pyenv)
- PostgreSQL 13+
- Redis
- Node.js 18+

### Backend Setup

```bash
cd backend
python3.9 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

## Key Features

- ✅ Employee Master Data Management
- ✅ Direct ZKTeco BioPro SA40 Integration (PUSH/PULL)
- ✅ Leave/Sick/Permission Management with Approval Workflow
- ✅ UAE-Compliant Timesheet Calculation
- ✅ Payroll Export (CSV/Excel)
- ✅ RBAC (5 roles)
- ✅ Full Audit Trail
- ✅ Local File Storage

## Documentation

See `/docs` for detailed documentation.

## License

Proprietary - Internal Use Only
