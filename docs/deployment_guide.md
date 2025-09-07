# NextContact Deployment Guide

## Overview

This guide covers deploying NextContact in production environments, including configuration, dependencies, monitoring, and maintenance.

---

## System Requirements

### Minimum Hardware
- **CPU:** 4 cores (8 recommended)
- **RAM:** 8GB (16GB recommended) 
- **Disk:** 50GB SSD (100GB+ for audio storage)
- **Network:** 100Mbps connection

### Operating System
- **Recommended:** Ubuntu 20.04 LTS or later
- **Alternative:** CentOS 8+, Debian 11+
- **Container:** Docker support required

### Software Dependencies
- **Python:** 3.9+ (3.11 recommended)
- **PostgreSQL:** 12+ (14 recommended)
- **Redis:** 6+ (for caching, optional)
- **Nginx:** 1.18+ (reverse proxy)

---

## Quick Start (Docker)

### 1. Clone Repository
```bash
git clone https://github.com/your-org/nextcontact.git
cd nextcontact
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your configuration
nano .env
```

### 3. Start Services
```bash
docker-compose up -d
```

### 4. Initialize Database
```bash
docker-compose exec nextcontact python -m alembic upgrade head
```

### 5. Verify Installation
```bash
curl http://localhost:8000/health
```

---

## Manual Installation

### 1. Install System Dependencies

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip postgresql-14 nginx redis-server
sudo apt install -y ffmpeg libsm6 libxext6  # For audio processing
```

**CentOS/RHEL:**
```bash
sudo dnf install -y python3.11 python3-pip postgresql14-server nginx redis
sudo dnf install -y ffmpeg  # May need EPEL repository
```

### 2. Setup PostgreSQL
```bash
# Initialize database
sudo postgresql-setup --initdb

# Start and enable PostgreSQL
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql
CREATE DATABASE nextcontact;
CREATE USER nextcontact WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE nextcontact TO nextcontact;
\q
```

### 3. Setup Application

**Create Application User:**
```bash
sudo useradd -r -m -s /bin/bash nextcontact
sudo su - nextcontact
```

**Install Application:**
```bash
# Clone repository
git clone https://github.com/your-org/nextcontact.git
cd nextcontact

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create directories
mkdir -p logs uploads static
```

### 4. Configure Environment
```bash
cp .env.example .env
nano .env
```

**Key configuration variables:**
```bash
# Database Configuration
DATABASE_URL=postgresql+asyncpg://nextcontact:secure_password@localhost/nextcontact

# External Services
WHISPERX_API_URL=http://127.0.0.1:7700
LLM_API_URL=http://mr-gpu00.market.local:7870

# Application Settings
APP_NAME=NextContact
DEBUG=false
LOG_LEVEL=INFO

# File Storage
UPLOAD_DIR=/home/nextcontact/nextcontact/uploads
MAX_FILE_SIZE_MB=100

# Security (generate secure values)
SECRET_KEY=your-secret-key-here
```

### 5. Initialize Database
```bash
source venv/bin/activate
python -m alembic upgrade head

# Load initial data (optional)
python -c "
from app.services.trigger_phrase_loader import load_default_trigger_phrases
import asyncio
asyncio.run(load_default_trigger_phrases())
"
```

### 6. Setup Systemd Service
```bash
sudo nano /etc/systemd/system/nextcontact.service
```

**Service configuration:**
```ini
[Unit]
Description=NextContact API Service
After=network.target postgresql.service

[Service]
Type=exec
User=nextcontact
Group=nextcontact
WorkingDirectory=/home/nextcontact/nextcontact
Environment=PATH=/home/nextcontact/nextcontact/venv/bin
EnvironmentFile=/home/nextcontact/nextcontact/.env
ExecStart=/home/nextcontact/nextcontact/venv/bin/python start_server.py
Restart=always
RestartSec=10

# Resource limits
LimitNOFILE=65536
MemoryLimit=2G

# Logging
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

**Enable and start service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable nextcontact
sudo systemctl start nextcontact
sudo systemctl status nextcontact
```

### 7. Configure Nginx

**Create Nginx configuration:**
```bash
sudo nano /etc/nginx/sites-available/nextcontact
```

**Configuration:**
```nginx
upstream nextcontact {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name your-domain.com;
    
    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    # SSL Configuration
    ssl_certificate /path/to/ssl/cert.pem;
    ssl_certificate_key /path/to/ssl/private.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    
    # Request size limits
    client_max_body_size 100M;
    
    # Timeouts
    proxy_connect_timeout 600;
    proxy_send_timeout 600;
    proxy_read_timeout 600;
    send_timeout 600;
    
    # Static files
    location /static/ {
        alias /home/nextcontact/nextcontact/app/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # API endpoints
    location /api/ {
        proxy_pass http://nextcontact;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support (if needed)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
    
    # Main application
    location / {
        proxy_pass http://nextcontact;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # Health check endpoint
    location /health {
        proxy_pass http://nextcontact/health;
        access_log off;
    }
    
    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "no-referrer-when-downgrade" always;
    add_header Content-Security-Policy "default-src 'self' http: https: data: blob: 'unsafe-inline'" always;
}
```

**Enable configuration:**
```bash
sudo ln -s /etc/nginx/sites-available/nextcontact /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

## Docker Deployment

### 1. Create Dockerfile
```dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Create application directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd -r -s /bin/false nextcontact
RUN chown -R nextcontact:nextcontact /app
USER nextcontact

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Start command
CMD ["python", "start_server.py"]
```

### 2. Create docker-compose.yml
```yaml
version: '3.8'

services:
  nextcontact:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://nextcontact:password@postgres:5432/nextcontact
      - WHISPERX_API_URL=http://whisperx:7700
      - LLM_API_URL=http://llm-service:7870
    volumes:
      - ./uploads:/app/uploads
      - ./logs:/app/logs
    depends_on:
      - postgres
      - redis
    restart: unless-stopped
    
  postgres:
    image: postgres:14
    environment:
      - POSTGRES_DB=nextcontact
      - POSTGRES_USER=nextcontact
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init.sql:/docker-entrypoint-initdb.d/init.sql
    restart: unless-stopped
    
  redis:
    image: redis:7-alpine
    restart: unless-stopped
    
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
    depends_on:
      - nextcontact
    restart: unless-stopped

volumes:
  postgres_data:
```

---

## Production Configuration

### 1. Environment Variables
```bash
# Security
SECRET_KEY=generate-secure-random-key
DEBUG=false
ENVIRONMENT=production

# Database
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/db
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=30

# External Services
WHISPERX_API_URL=http://whisperx-service:7700
WHISPERX_TIMEOUT=1000
LLM_API_URL=http://llm-service:7870
LLM_TIMEOUT=10000

# File Storage
UPLOAD_DIR=/var/lib/nextcontact/uploads
MAX_FILE_SIZE_MB=100
CLEANUP_OLD_FILES_DAYS=30

# Logging
LOG_LEVEL=INFO
LOG_FILE=/var/log/nextcontact/app.log
SENTRY_DSN=your-sentry-dsn  # Optional error tracking

# Performance
WORKERS=4
MAX_REQUESTS=1000
MAX_REQUESTS_JITTER=100
KEEPALIVE=120

# Monitoring
ENABLE_METRICS=true
METRICS_PORT=9090
```

### 2. Logging Configuration
```bash
# Create log directory
sudo mkdir -p /var/log/nextcontact
sudo chown nextcontact:nextcontact /var/log/nextcontact

# Logrotate configuration
sudo nano /etc/logrotate.d/nextcontact
```

**Logrotate config:**
```
/var/log/nextcontact/*.log {
    daily
    missingok
    rotate 52
    compress
    delaycompress
    notifempty
    create 644 nextcontact nextcontact
    postrotate
        systemctl reload nextcontact
    endscript
}
```

### 3. Monitoring Setup

**Prometheus configuration (monitoring.yml):**
```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'nextcontact'
    static_configs:
      - targets: ['localhost:9090']
    metrics_path: '/metrics'
    scrape_interval: 30s
```

**Grafana dashboard configuration available in `monitoring/grafana-dashboard.json`**

---

## Security Considerations

### 1. System Hardening
```bash
# Firewall configuration
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# Disable unnecessary services
sudo systemctl disable apache2  # If installed
sudo systemctl stop apache2

# Update system regularly
sudo apt update && sudo apt upgrade -y
```

### 2. Application Security
- **API Authentication:** Implement JWT or API key authentication
- **Input Validation:** All inputs are validated server-side
- **File Upload Security:** Strict file type and size validation
- **Database Security:** Use connection pooling and prepared statements
- **HTTPS Only:** Enforce SSL/TLS in production

### 3. SSL/TLS Configuration
```bash
# Generate SSL certificate (Let's Encrypt)
sudo certbot --nginx -d your-domain.com

# Or use custom certificates
sudo mkdir -p /etc/nginx/ssl
sudo cp cert.pem /etc/nginx/ssl/
sudo cp private.key /etc/nginx/ssl/
sudo chown root:root /etc/nginx/ssl/*
sudo chmod 600 /etc/nginx/ssl/private.key
```

---

## Backup and Recovery

### 1. Database Backup
```bash
#!/bin/bash
# backup-db.sh
BACKUP_DIR="/var/backups/nextcontact"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# Create database backup
pg_dump -h localhost -U nextcontact -d nextcontact > $BACKUP_DIR/db_backup_$DATE.sql

# Compress backup
gzip $BACKUP_DIR/db_backup_$DATE.sql

# Keep only last 30 days of backups
find $BACKUP_DIR -name "db_backup_*.sql.gz" -mtime +30 -delete

echo "Backup completed: db_backup_$DATE.sql.gz"
```

### 2. File Backup
```bash
#!/bin/bash
# backup-files.sh
BACKUP_DIR="/var/backups/nextcontact"
DATE=$(date +%Y%m%d_%H%M%S)

# Backup uploads directory
tar -czf $BACKUP_DIR/uploads_backup_$DATE.tar.gz /home/nextcontact/nextcontact/uploads/

# Backup configuration
tar -czf $BACKUP_DIR/config_backup_$DATE.tar.gz \
    /home/nextcontact/nextcontact/.env \
    /etc/nginx/sites-available/nextcontact \
    /etc/systemd/system/nextcontact.service

echo "File backup completed: uploads_backup_$DATE.tar.gz"
```

### 3. Automated Backup (Cron)
```bash
# Add to crontab
sudo crontab -e

# Daily database backup at 2 AM
0 2 * * * /home/nextcontact/backup-db.sh

# Weekly file backup on Sundays at 3 AM
0 3 * * 0 /home/nextcontact/backup-files.sh
```

---

## Monitoring and Maintenance

### 1. Health Checks
```bash
#!/bin/bash
# health-check.sh

# Check API health
if curl -f -s http://localhost:8000/health > /dev/null; then
    echo "✅ API is healthy"
else
    echo "❌ API health check failed"
    systemctl restart nextcontact
fi

# Check database connection
if pg_isready -h localhost -U nextcontact; then
    echo "✅ Database is accessible"
else
    echo "❌ Database connection failed"
fi

# Check disk space
DISK_USAGE=$(df /home/nextcontact/nextcontact/uploads | awk 'NR==2 {print $5}' | sed 's/%//')
if [ $DISK_USAGE -gt 80 ]; then
    echo "⚠️  Disk usage is high: ${DISK_USAGE}%"
fi
```

### 2. Log Monitoring
```bash
# Monitor error logs
tail -f /var/log/nextcontact/app.log | grep ERROR

# Monitor system logs
journalctl -u nextcontact -f

# Check recent errors
journalctl -u nextcontact --since "1 hour ago" | grep ERROR
```

### 3. Performance Monitoring
- **CPU Usage:** `htop` or monitoring dashboard
- **Memory Usage:** Monitor application memory consumption
- **Database Performance:** Use pg_stat_statements
- **API Response Times:** Built-in metrics endpoint
- **Error Rates:** Track 4xx/5xx response codes

---

## Troubleshooting

### Common Issues

**1. Service Won't Start**
```bash
# Check service status
sudo systemctl status nextcontact

# Check logs
journalctl -u nextcontact -n 50

# Verify configuration
source /home/nextcontact/nextcontact/venv/bin/activate
python -c "from app.main import app; print('Config OK')"
```

**2. Database Connection Issues**
```bash
# Test database connection
psql -h localhost -U nextcontact -d nextcontact -c "SELECT 1;"

# Check PostgreSQL status
sudo systemctl status postgresql

# Verify configuration
grep DATABASE_URL /home/nextcontact/nextcontact/.env
```

**3. External Service Issues**
```bash
# Test WhisperX connection
curl -X POST http://127.0.0.1:7700/transcribe

# Test LLM connection  
curl -X POST http://mr-gpu00.market.local:7870/api/v1/generate \
  -H "Content-Type: application/json" \
  -d '{"dialog":[{"role":"user","content":"test"}]}'
```

**4. High Memory Usage**
```bash
# Monitor memory usage
ps aux | grep python | grep nextcontact

# Check for memory leaks
top -p $(pgrep -f nextcontact)

# Restart service if needed
sudo systemctl restart nextcontact
```

### Performance Optimization

**1. Database Optimization**
```sql
-- Add indexes for common queries
CREATE INDEX idx_conversations_status ON conversations(status);
CREATE INDEX idx_conversations_created_at ON conversations(created_at);

-- Analyze query performance
EXPLAIN ANALYZE SELECT * FROM conversations WHERE status = 'completed';
```

**2. Application Optimization**
- **Connection Pooling:** Increase database pool size
- **Async Processing:** Ensure all I/O operations are async
- **Caching:** Implement Redis caching for frequent queries
- **File Cleanup:** Regular cleanup of old audio files

---

## Scaling Considerations

### Horizontal Scaling
- **Load Balancer:** Use Nginx or HAProxy
- **Multiple Instances:** Run multiple NextContact instances
- **Database Scaling:** Read replicas for heavy read workloads
- **File Storage:** Use shared storage (NFS, S3) for multi-instance deployments

### Vertical Scaling
- **CPU:** Increase cores for audio processing
- **Memory:** More RAM for concurrent processing
- **Storage:** SSD for better I/O performance
- **Network:** Higher bandwidth for audio downloads

---

## Support and Updates

### Regular Maintenance Tasks
- **Weekly:** Check logs for errors and warnings
- **Monthly:** Update system packages and dependencies
- **Quarterly:** Review and update SSL certificates
- **Annually:** Full security audit and performance review

### Update Procedure
```bash
# 1. Backup current installation
./backup-db.sh
./backup-files.sh

# 2. Update application code
cd /home/nextcontact/nextcontact
git pull origin main

# 3. Update dependencies
source venv/bin/activate
pip install -r requirements.txt

# 4. Run database migrations
python -m alembic upgrade head

# 5. Restart service
sudo systemctl restart nextcontact

# 6. Verify functionality
curl http://localhost:8000/health
```

---

**Last Updated:** September 7, 2025  
**Guide Version:** 1.0.0