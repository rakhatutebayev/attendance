# Quick Start Guide

## Prerequisites

- Python 3.9+ (via pyenv, NOT system Python 2.7)
- PostgreSQL 13+
- Redis
- Node.js 18+

## Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment
python3.9 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your database and Redis settings

# Run migrations
alembic upgrade head

# Initialize database (create roles and default policy)
../scripts/init_db.sh

# Start development server
uvicorn app.main:app --reload
```

Backend will run on `http://localhost:8000`

## Frontend Setup

```bash
# Navigate to frontend
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

Frontend will run on `http://localhost:3000`

## Docker Setup (Recommended for Production)

```bash
# Navigate to docker directory
cd docker

# Start all services
docker-compose up -d

# Run migrations
docker-compose exec backend alembic upgrade head

# Initialize database
docker-compose exec backend python ../scripts/init_db.sh
```

## First Steps

1. **Create Admin User** (via database or API):
   ```python
   from app.core.database import SessionLocal
   from app.models.user import User
   from app.api.v1.auth import get_password_hash
   
   db = SessionLocal()
   admin = User(
       username="admin",
       full_name="System Administrator",
       email="admin@example.com",
       hashed_password=get_password_hash("admin123"),
       is_active=True,
       is_superuser=True
   )
   db.add(admin)
   db.commit()
   ```

2. **Add Device**:
   - Go to Devices page
   - Add ZKTeco BioPro SA40 device (IP, Serial Number)
   - Test connection

3. **Add Employees**:
   - Go to Employees page
   - Create employee records
   - Upload photos

4. **Sync Device**:
   - Go to Devices page
   - Click "Sync" to pull attendance logs
   - Or configure PUSH mode for automatic sync

5. **Create Documents**:
   - Employees can create leave/sick/permission requests
   - Managers approve/reject
   - Only approved documents affect timesheet

6. **Calculate Timesheets**:
   - Go to Timesheets page
   - Select period and calculate
   - View daily/monthly timesheets

7. **Export Payroll**:
   - Go to Timesheets page
   - Click "Export Payroll"
   - Download CSV/Excel file

## API Documentation

Once backend is running, visit:
- Swagger UI: `http://localhost:8000/api/docs`
- ReDoc: `http://localhost:8000/api/redoc`

## Configuration

### Storage Path

Edit `backend/app/core/config.py` or set environment variable:
```bash
export STORAGE_PATH=/data/hr_storage
```

Ensure directory exists and has correct permissions:
```bash
sudo mkdir -p /data/hr_storage/{employees/photos,leaves/attachments,exports}
sudo chown -R hrapp:hrapp /data/hr_storage
sudo chmod -R 750 /data/hr_storage
```

### Database

Edit `.env` file:
```
DATABASE_URL=postgresql://hrapp:password@localhost:5432/hr_attendance
```

### Device Settings

Default device settings in `backend/app/core/config.py`:
- `DEVICE_SYNC_INTERVAL_SECONDS`: 300 (5 minutes)
- `DEVICE_PULL_TIMEOUT`: 30 seconds
- `DEVICE_PUSH_ENABLED`: True

## Troubleshooting

### Python Version
```bash
python3.9 --version  # Must be 3.9+, not 2.7
```

### Database Connection
```bash
psql -U hrapp -d hr_attendance -c "SELECT 1;"
```

### Storage Permissions
```bash
ls -la /data/hr_storage
```

### Port Conflicts
- Backend default: 8000
- Frontend default: 3000
- Change in `app/main.py` and `vite.config.ts`

## Production Deployment

See `DEPLOYMENT.md` for detailed CentOS 7.9 deployment instructions.

## Support

- Architecture: See `ARCHITECTURE.md`
- API Docs: `http://localhost:8000/api/docs`
- Database Schema: See `backend/app/models/`
