# Deployment Guide - CentOS 7.9

## Prerequisites

- CentOS 7.9
- Root or sudo access
- Python 3.9+ (via pyenv or SCL, NOT system Python 2.7)
- PostgreSQL 13+
- Redis
- Nginx

## Option A: Docker Deployment (Recommended)

### 1. Install Docker and Docker Compose

```bash
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo systemctl start docker
sudo systemctl enable docker
```

### 2. Clone and Configure

```bash
cd /opt
git clone <repository-url> hr-attendance
cd hr-attendance
```

### 3. Configure Environment

Edit `docker/docker-compose.yml` and set:
- Database passwords
- SECRET_KEY
- STORAGE_PATH

### 4. Start Services

```bash
cd docker
docker-compose up -d
```

### 5. Run Migrations

```bash
docker-compose exec backend alembic upgrade head
```

## Option B: Manual Deployment

### 1. Install Python 3.9 via pyenv

```bash
# Install dependencies
sudo yum install -y gcc openssl-devel bzip2-devel libffi-devel readline-devel sqlite-devel

# Install pyenv
curl https://pyenv.run | bash

# Add to ~/.bashrc
echo 'export PYENV_ROOT="$HOME/.pyenv"' >> ~/.bashrc
echo 'command -v pyenv >/dev/null || export PATH="$PYENV_ROOT/bin:$PATH"' >> ~/.bashrc
echo 'eval "$(pyenv init -)"' >> ~/.bashrc

source ~/.bashrc

# Install Python 3.9
pyenv install 3.9.18
pyenv global 3.9.18
```

### 2. Setup PostgreSQL

```bash
sudo yum install -y postgresql13-server postgresql13
sudo /usr/pgsql-13/bin/postgresql-13-setup initdb
sudo systemctl start postgresql-13
sudo systemctl enable postgresql-13

# Create database
sudo -u postgres psql
CREATE DATABASE hr_attendance;
CREATE USER hrapp WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE hr_attendance TO hrapp;
\q
```

### 3. Setup Redis

```bash
sudo yum install -y redis
sudo systemctl start redis
sudo systemctl enable redis
```

### 4. Setup Application

```bash
cd /opt/hr-attendance/backend
python3.9 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your settings

# Run migrations
alembic upgrade head
```

### 5. Setup Storage

```bash
sudo mkdir -p /data/hr_storage/{employees/photos,leaves/attachments,exports}
sudo chown -R hrapp:hrapp /data/hr_storage
sudo chmod -R 750 /data/hr_storage
```

### 6. Create systemd Service

```bash
sudo tee /etc/systemd/system/hr-attendance.service << EOF
[Unit]
Description=HR Attendance System
After=network.target postgresql-13.service redis.service

[Service]
Type=notify
User=hrapp
Group=hrapp
WorkingDirectory=/opt/hr-attendance/backend
Environment="PATH=/opt/hr-attendance/backend/venv/bin"
ExecStart=/opt/hr-attendance/backend/venv/bin/gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 127.0.0.1:8000
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl start hr-attendance
sudo systemctl enable hr-attendance
```

### 7. Setup Nginx

```bash
sudo yum install -y nginx

sudo tee /etc/nginx/conf.d/hr-attendance.conf << EOF
server {
    listen 80;
    server_name your-domain.com;

    # Frontend
    location / {
        root /opt/hr-attendance/frontend/dist;
        try_files \$uri \$uri/ /index.html;
    }

    # Backend API
    location /api {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
EOF

sudo systemctl start nginx
sudo systemctl enable nginx
```

## SELinux Configuration

If SELinux is enabled:

```bash
sudo setsebool -P httpd_can_network_connect 1
sudo semanage fcontext -a -t httpd_sys_content_t "/data/hr_storage(/.*)?"
sudo restorecon -R /data/hr_storage
```

## Firewall

```bash
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

## Verification

1. Check backend: `curl http://localhost:8000/health`
2. Check frontend: Open browser to server IP
3. Check logs: `sudo journalctl -u hr-attendance -f`

## Troubleshooting

- Check Python version: `python3.9 --version` (must be 3.9+, not 2.7)
- Check storage permissions: `ls -la /data/hr_storage`
- Check database connection: `psql -U hrapp -d hr_attendance`
- Check logs: `sudo journalctl -u hr-attendance -n 50`
