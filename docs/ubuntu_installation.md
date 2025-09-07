# NextContact - Quick Ubuntu Server Installation

## Overview
This guide provides automated installation of NextContact on Ubuntu servers using the included Makefile. The installation starts from the user's home directory and sets up a complete production environment.

## Prerequisites

### System Requirements
- Ubuntu 20.04 LTS or later
- User with sudo privileges (for system packages)
- Minimum 4GB RAM, 2 CPU cores
- 10GB free disk space

### Install Required System Packages
```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv git curl postgresql postgresql-contrib
```

## Quick Installation

### 1. Clone Repository
```bash
cd ~
git clone https://github.com/your-org/nextcontact.git
cd nextcontact
```

### 2. Run Automated Installation
```bash
# See all available commands
make help

# Install everything (creates virtual environment, installs dependencies, sets up services)
make install
```

### 3. Configure Application
```bash
# Edit configuration file
nano ~/nextcontact/.env

# Key settings to update:
# - DATABASE_URL (PostgreSQL connection)
# - WHISPERX_API_URL (WhisperX service)
# - LLM_API_URL (LLM service)
# - SECRET_KEY (generate secure key)
```

### 4. Setup Database (if using PostgreSQL)
```bash
# Create database and user
sudo -u postgres createdb nextcontact
sudo -u postgres createuser nextcontact
sudo -u postgres psql -c "ALTER USER nextcontact WITH PASSWORD 'your-secure-password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE nextcontact TO nextcontact;"

# Run database migrations
make migrate-db
```

### 5. Start Services
```bash
# Start NextContact
make start

# Check status
make status

# View logs
make logs
```

## Makefile Commands Reference

### Core Operations
- `make install` - Complete installation from scratch
- `make start` - Start NextContact services
- `make stop` - Stop services
- `make restart` - Restart services
- `make status` - Check service status
- `make logs` - View application logs

### Maintenance
- `make update` - Update to latest version
- `make backup` - Create backup of database and files
- `make clean` - Clean temporary files
- `make health-check` - Comprehensive health check
- `make monitor` - Real-time monitoring dashboard

### Development
- `make dev-start` - Start in development mode with auto-reload
- `make dev-test` - Run development tests
- `make shell` - Open Python shell with app context

### Database Management
- `make migrate-db` - Run database migrations
- `make backup-db` - Backup database only
- `make restore-db` - Restore database from backup
- `make reset-db` - Reset database (WARNING: destroys data)

## Installation Paths

The Makefile creates the following directory structure:
```
~/nextcontact/                 # Main application directory
├── venv/                      # Python virtual environment
├── app/                       # Application code
├── logs/                      # Log files
├── data/                      # Data directory
│   ├── uploads/              # Uploaded audio files
│   └── backups/              # Backup files
├── .env                       # Configuration file
└── start_server.py           # Production startup script
```

## Service Management

NextContact runs as a systemd user service:
```bash
# Service file location
~/.config/systemd/user/nextcontact.service

# Manual service commands
systemctl --user start nextcontact
systemctl --user stop nextcontact
systemctl --user status nextcontact
systemctl --user enable nextcontact  # Auto-start on boot
```

## Configuration

### Environment Variables (.env file)
Key configuration options in `~/nextcontact/.env`:

```bash
# Database
DATABASE_URL=postgresql+asyncpg://nextcontact:password@localhost:5432/nextcontact

# External Services
WHISPERX_API_URL=http://127.0.0.1:7700
LLM_API_URL=http://mr-gpu00.market.local:7870

# Application
DEBUG=false
LOG_LEVEL=INFO
HOST=0.0.0.0
PORT=8000
WORKERS=4

# Security
SECRET_KEY=generate-secure-random-key

# File Storage
UPLOAD_DIR=/home/username/nextcontact/data/uploads
```

## Monitoring and Health Checks

### Check Application Health
```bash
# Quick status check
make status

# Comprehensive health check
make health-check

# Real-time monitoring
make monitor

# API health endpoint
curl http://localhost:8000/health
```

### View Logs
```bash
# Live log tail
make logs

# Service logs
journalctl --user -u nextcontact.service

# Application log file
tail -f ~/nextcontact/logs/nextcontact.log
```

## Backup and Recovery

### Create Backup
```bash
# Full backup (database + files)
make backup

# Database only
make backup-db

# Files only  
make backup-files
```

### Restore from Backup
```bash
# List available backups
ls -la ~/nextcontact/data/backups/

# Restore database
make restore-db
```

## Troubleshooting

### Common Issues

**Service won't start:**
```bash
# Check service status
systemctl --user status nextcontact.service

# Check logs for errors
journalctl --user -u nextcontact.service -n 50
```

**Database connection issues:**
```bash
# Test PostgreSQL connection
pg_isready -h localhost -U nextcontact

# Check database configuration in .env file
grep DATABASE_URL ~/nextcontact/.env
```

**Permission issues:**
```bash
# Fix file permissions
chmod +x ~/nextcontact/start_server.py
chown -R $USER:$USER ~/nextcontact/
```

**External services not accessible:**
```bash
# Test WhisperX
curl -X POST http://127.0.0.1:7700/health

# Test LLM service
curl -X POST http://mr-gpu00.market.local:7870/health
```

### Reset Installation
```bash
# Complete removal (WARNING: destroys all data)
make uninstall

# Clean reinstall
make install
```

## Production Deployment

### Reverse Proxy Setup (Nginx)
```bash
# Install Nginx
sudo apt install nginx

# Create configuration
sudo nano /etc/nginx/sites-available/nextcontact
```

Example Nginx configuration:
```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the site:
```bash
sudo ln -s /etc/nginx/sites-available/nextcontact /etc/nginx/sites-enabled/
sudo systemctl reload nginx
```

### Firewall Configuration
```bash
# Allow HTTP/HTTPS traffic
sudo ufw allow 'Nginx Full'

# Or allow specific port
sudo ufw allow 8000
```

### Auto-start on Boot
```bash
# Enable user service to start on boot
systemctl --user enable nextcontact.service

# Enable lingering for user (allows services to run without login)
sudo loginctl enable-linger $USER
```

## Support

For issues and support:
1. Check the logs: `make logs`
2. Run health check: `make health-check`
3. Review configuration: `cat ~/nextcontact/.env`
4. Check system resources: `htop` or `make monitor`

## Update Process
```bash
# Stop service, update code, restart
make stop
cd ~/nextcontact
git pull origin main
make update
```

This completes the automated Ubuntu server installation process for NextContact!