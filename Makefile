# NextContact - Ubuntu Server Deployment Makefile
# 
# This Makefile automates the complete deployment of NextContact on Ubuntu servers
# starting from the user's home directory with virtual environment setup.
#
# Usage:
#   make install     - Complete installation from scratch
#   make start       - Start all services
#   make stop        - Stop all services
#   make restart     - Restart services
#   make status      - Check service status
#   make logs        - View logs
#   make test        - Run tests
#   make backup      - Create backup
#   make clean       - Clean temporary files
#   make uninstall   - Remove installation

# =============================================================================
# CONFIGURATION
# =============================================================================

# Application settings
APP_NAME = nextcontact
APP_USER = $(shell whoami)
HOME_DIR = $(shell echo $$HOME)
INSTALL_DIR = $(HOME_DIR)/$(APP_NAME)
VENV_DIR = $(INSTALL_DIR)/venv
PYTHON = python3.11

# System settings
SYSTEMD_USER_DIR = $(HOME_DIR)/.config/systemd/user
SERVICE_NAME = $(APP_NAME).service
LOG_DIR = $(INSTALL_DIR)/logs
DATA_DIR = $(INSTALL_DIR)/data

# Network settings
HOST = 0.0.0.0
PORT = 8000
WORKERS = 4

# Database settings (adjust as needed)
DB_HOST = localhost
DB_PORT = 5432
DB_NAME = $(APP_NAME)
DB_USER = $(APP_NAME)

# Colors for output
GREEN = \033[0;32m
YELLOW = \033[1;33m
RED = \033[0;31m
NC = \033[0m # No Color

# =============================================================================
# MAIN TARGETS
# =============================================================================

.PHONY: help install start stop restart status logs test backup clean uninstall

help: ## Show this help message
	@echo "NextContact Ubuntu Server Deployment"
	@echo "===================================="
	@echo ""
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-15s$(NC) %s\n", $$1, $$2}'
	@echo ""
	@echo "Installation path: $(INSTALL_DIR)"
	@echo "Virtual env path:  $(VENV_DIR)"
	@echo "Service name:      $(SERVICE_NAME)"

install: check-system setup-directories create-venv install-deps setup-database create-config setup-service ## Complete installation from scratch
	@echo "$(GREEN)✅ NextContact installation completed successfully!$(NC)"
	@echo "$(YELLOW)Next steps:$(NC)"
	@echo "  1. Edit $(INSTALL_DIR)/.env with your configuration"
	@echo "  2. Run 'make start' to start the services"
	@echo "  3. Check 'make status' to verify everything is running"

start: ## Start NextContact services
	@echo "$(YELLOW)🚀 Starting NextContact services...$(NC)"
	systemctl --user daemon-reload
	systemctl --user enable $(SERVICE_NAME)
	systemctl --user start $(SERVICE_NAME)
	@echo "$(GREEN)✅ NextContact started$(NC)"
	@$(MAKE) status

stop: ## Stop NextContact services  
	@echo "$(YELLOW)🛑 Stopping NextContact services...$(NC)"
	systemctl --user stop $(SERVICE_NAME) || true
	@echo "$(GREEN)✅ NextContact stopped$(NC)"

restart: stop start ## Restart NextContact services

status: ## Check service status
	@echo "$(YELLOW)📊 NextContact Service Status:$(NC)"
	@systemctl --user status $(SERVICE_NAME) --no-pager || true
	@echo ""
	@echo "$(YELLOW)🌐 Health Check:$(NC)"
	@curl -s http://localhost:$(PORT)/health | python3 -m json.tool 2>/dev/null || echo "$(RED)❌ Service not responding$(NC)"

logs: ## View application logs
	@echo "$(YELLOW)📜 NextContact Logs (press Ctrl+C to exit):$(NC)"
	journalctl --user -u $(SERVICE_NAME) -f

test: ## Run integration tests
	@echo "$(YELLOW)🧪 Running NextContact tests...$(NC)"
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python test_integration.py --base-url http://localhost:$(PORT)

backup: ## Create backup of database and files
	@echo "$(YELLOW)💾 Creating backup...$(NC)"
	@mkdir -p $(DATA_DIR)/backups
	@$(MAKE) backup-db
	@$(MAKE) backup-files
	@echo "$(GREEN)✅ Backup completed$(NC)"

clean: ## Clean temporary files and logs
	@echo "$(YELLOW)🧹 Cleaning temporary files...$(NC)"
	find $(INSTALL_DIR) -name "*.pyc" -delete 2>/dev/null || true
	find $(INSTALL_DIR) -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
	find $(LOG_DIR) -name "*.log.*" -mtime +7 -delete 2>/dev/null || true
	@echo "$(GREEN)✅ Cleanup completed$(NC)"

uninstall: stop ## Remove NextContact installation
	@echo "$(RED)⚠️  This will completely remove NextContact installation$(NC)"
	@read -p "Are you sure? (y/N): " confirm && [ "$$confirm" = "y" ] || exit 1
	systemctl --user disable $(SERVICE_NAME) 2>/dev/null || true
	rm -f $(SYSTEMD_USER_DIR)/$(SERVICE_NAME)
	systemctl --user daemon-reload
	rm -rf $(INSTALL_DIR)
	@echo "$(GREEN)✅ NextContact uninstalled$(NC)"

# =============================================================================
# INSTALLATION STEPS
# =============================================================================

check-system: ## Check system requirements
	@echo "$(YELLOW)🔍 Checking system requirements...$(NC)"
	@command -v $(PYTHON) >/dev/null 2>&1 || { echo "$(RED)❌ $(PYTHON) not found. Install with: sudo apt install python3.11$(NC)"; exit 1; }
	@command -v git >/dev/null 2>&1 || { echo "$(RED)❌ git not found. Install with: sudo apt install git$(NC)"; exit 1; }
	@command -v curl >/dev/null 2>&1 || { echo "$(RED)❌ curl not found. Install with: sudo apt install curl$(NC)"; exit 1; }
	@command -v systemctl >/dev/null 2>&1 || { echo "$(RED)❌ systemctl not found$(NC)"; exit 1; }
	@$(PYTHON) -c "import venv" 2>/dev/null || { echo "$(RED)❌ Python venv module not found. Install with: sudo apt install python3.11-venv$(NC)"; exit 1; }
	@echo "$(GREEN)✅ System requirements satisfied$(NC)"

setup-directories: ## Create necessary directories
	@echo "$(YELLOW)📁 Setting up directories...$(NC)"
	mkdir -p $(INSTALL_DIR)
	mkdir -p $(VENV_DIR)
	mkdir -p $(LOG_DIR)
	mkdir -p $(DATA_DIR)/uploads
	mkdir -p $(DATA_DIR)/backups
	mkdir -p $(SYSTEMD_USER_DIR)
	@echo "$(GREEN)✅ Directories created$(NC)"

create-venv: ## Create and setup Python virtual environment
	@echo "$(YELLOW)🐍 Creating Python virtual environment...$(NC)"
	@if [ ! -d "$(VENV_DIR)" ]; then \
		$(PYTHON) -m venv $(VENV_DIR); \
		echo "$(GREEN)✅ Virtual environment created$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  Virtual environment already exists$(NC)"; \
	fi
	$(VENV_DIR)/bin/pip install --upgrade pip setuptools wheel
	@echo "$(GREEN)✅ Virtual environment ready$(NC)"

install-deps: ## Install Python dependencies
	@echo "$(YELLOW)📦 Installing Python dependencies...$(NC)"
	@if [ -f "requirements.txt" ]; then \
		cp requirements.txt $(INSTALL_DIR)/; \
		$(VENV_DIR)/bin/pip install -r $(INSTALL_DIR)/requirements.txt; \
	else \
		echo "$(RED)❌ requirements.txt not found in current directory$(NC)"; \
		exit 1; \
	fi
	@echo "$(GREEN)✅ Dependencies installed$(NC)"

setup-database: ## Setup PostgreSQL database (optional)
	@echo "$(YELLOW)🗄️  Database setup...$(NC)"
	@if command -v psql >/dev/null 2>&1; then \
		echo "$(GREEN)PostgreSQL found, you can setup database manually$(NC)"; \
		echo "$(YELLOW)Commands to run:$(NC)"; \
		echo "  sudo -u postgres createdb $(DB_NAME)"; \
		echo "  sudo -u postgres createuser $(DB_USER)"; \
		echo "  sudo -u postgres psql -c \"GRANT ALL PRIVILEGES ON DATABASE $(DB_NAME) TO $(DB_USER);\""; \
	else \
		echo "$(YELLOW)⚠️  PostgreSQL not found. Install with: sudo apt install postgresql postgresql-contrib$(NC)"; \
	fi

create-config: ## Create configuration files
	@echo "$(YELLOW)⚙️  Creating configuration files...$(NC)"
	
	# Copy application files
	@if [ -d "app" ]; then \
		cp -r app $(INSTALL_DIR)/; \
		cp -r docs $(INSTALL_DIR)/ 2>/dev/null || true; \
		cp *.py $(INSTALL_DIR)/ 2>/dev/null || true; \
		cp alembic.ini $(INSTALL_DIR)/ 2>/dev/null || true; \
		cp -r alembic $(INSTALL_DIR)/ 2>/dev/null || true; \
	else \
		echo "$(RED)❌ Application files not found in current directory$(NC)"; \
		exit 1; \
	fi
	
	# Create .env file from template
	@if [ -f ".env.example" ]; then \
		cp .env.example $(INSTALL_DIR)/.env; \
		sed -i "s|UPLOAD_DIR=.*|UPLOAD_DIR=$(DATA_DIR)/uploads|g" $(INSTALL_DIR)/.env; \
		sed -i "s|LOG_FILE=.*|LOG_FILE=$(LOG_DIR)/nextcontact.log|g" $(INSTALL_DIR)/.env; \
		sed -i "s|HOST=.*|HOST=$(HOST)|g" $(INSTALL_DIR)/.env; \
		sed -i "s|PORT=.*|PORT=$(PORT)|g" $(INSTALL_DIR)/.env; \
		sed -i "s|WORKERS=.*|WORKERS=$(WORKERS)|g" $(INSTALL_DIR)/.env; \
		echo "$(GREEN)✅ Configuration file created at $(INSTALL_DIR)/.env$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  .env.example not found, creating basic .env$(NC)"; \
		$(MAKE) create-basic-env; \
	fi

create-basic-env: ## Create basic .env file
	@cat > $(INSTALL_DIR)/.env << 'EOF'
# Basic NextContact Configuration
DATABASE_URL=postgresql+asyncpg://$(DB_USER):your-password@$(DB_HOST):$(DB_PORT)/$(DB_NAME)
WHISPERX_API_URL=http://127.0.0.1:7700
LLM_API_URL=http://mr-gpu00.market.local:7870
APP_NAME=NextContact
DEBUG=false
LOG_LEVEL=INFO
UPLOAD_DIR=$(DATA_DIR)/uploads
LOG_FILE=$(LOG_DIR)/nextcontact.log
HOST=$(HOST)
PORT=$(PORT)
WORKERS=$(WORKERS)
SECRET_KEY=change-this-to-a-secure-random-key
EOFF

setup-service: ## Create systemd user service
	@echo "$(YELLOW)⚙️  Setting up systemd service...$(NC)"
		@cat > $(SYSTEMD_USER_DIR)/$(SERVICE_NAME) << 'EOF'
[Unit]
Description=NextContact API Service
After=network.target

[Service]
Type=exec
WorkingDirectory=$(INSTALL_DIR)
Environment=PATH=$(VENV_DIR)/bin
EnvironmentFile=$(INSTALL_DIR)/.env
ExecStart=$(VENV_DIR)/bin/python start_server.py --host $(HOST) --port $(PORT) --workers $(WORKERS)
Restart=always
RestartSec=10

# Resource limits
LimitNOFILE=65536
MemoryLimit=2G

# Logging
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
EOF
	systemctl --user daemon-reload
	@echo "$(GREEN)✅ Systemd service created$(NC)"

# =============================================================================
# MAINTENANCE TARGETS
# =============================================================================

update: ## Update NextContact to latest version
	@echo "$(YELLOW)🔄 Updating NextContact...$(NC)"
	@$(MAKE) stop
	git pull origin main
	$(VENV_DIR)/bin/pip install -r requirements.txt --upgrade
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python -m alembic upgrade head
	@$(MAKE) start
	@echo "$(GREEN)✅ NextContact updated$(NC)"

backup-db: ## Backup database
	@if command -v pg_dump >/dev/null 2>&1; then \
		BACKUP_FILE="$(DATA_DIR)/backups/db_backup_$$(date +%Y%m%d_%H%M%S).sql"; \
		pg_dump -h $(DB_HOST) -U $(DB_USER) -d $(DB_NAME) > "$$BACKUP_FILE"; \
		gzip "$$BACKUP_FILE"; \
		echo "$(GREEN)✅ Database backup: $$BACKUP_FILE.gz$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  pg_dump not found, skipping database backup$(NC)"; \
	fi

backup-files: ## Backup application files
	@BACKUP_FILE="$(DATA_DIR)/backups/files_backup_$$(date +%Y%m%d_%H%M%S).tar.gz"
	tar -czf "$$BACKUP_FILE" -C $(INSTALL_DIR) uploads .env logs 2>/dev/null || true
	@echo "$(GREEN)✅ Files backup: $$BACKUP_FILE$(NC)"

restore-db: ## Restore database from backup
	@echo "$(YELLOW)💾 Available database backups:$(NC)"
	@ls -la $(DATA_DIR)/backups/db_backup_*.sql.gz 2>/dev/null || echo "No backups found"
	@read -p "Enter backup file name: " backup_file; \
	if [ -f "$(DATA_DIR)/backups/$$backup_file" ]; then \
		gunzip -c "$(DATA_DIR)/backups/$$backup_file" | psql -h $(DB_HOST) -U $(DB_USER) -d $(DB_NAME); \
		echo "$(GREEN)✅ Database restored from $$backup_file$(NC)"; \
	else \
		echo "$(RED)❌ Backup file not found$(NC)"; \
	fi

migrate-db: ## Run database migrations
	@echo "$(YELLOW)🗄️  Running database migrations...$(NC)"
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python -m alembic upgrade head
	@echo "$(GREEN)✅ Database migrations completed$(NC)"

reset-db: ## Reset database (WARNING: destroys data)
	@echo "$(RED)⚠️  WARNING: This will destroy all data in the database$(NC)"
	@read -p "Are you sure? Type 'RESET' to confirm: " confirm && [ "$$confirm" = "RESET" ] || exit 1
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python -m alembic downgrade base
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python -m alembic upgrade head
	@echo "$(GREEN)✅ Database reset completed$(NC)"

# =============================================================================
# MONITORING TARGETS  
# =============================================================================

monitor: ## Start monitoring dashboard
	@echo "$(YELLOW)📊 Starting monitoring (press Ctrl+C to stop)...$(NC)"
	@while true; do \
		clear; \
		echo "$(GREEN)NextContact Monitoring Dashboard$(NC)"; \
		echo "================================"; \
		echo ""; \
		systemctl --user status $(SERVICE_NAME) --no-pager -l | head -20; \
		echo ""; \
		echo "$(YELLOW)Recent Logs:$(NC)"; \
		journalctl --user -u $(SERVICE_NAME) --since "5 minutes ago" --no-pager | tail -10; \
		echo ""; \
		echo "$(YELLOW)System Resources:$(NC)"; \
		ps aux | grep -E "($(APP_NAME)|PID)" | grep -v grep; \
		echo ""; \
		echo "Press Ctrl+C to exit monitoring"; \
		sleep 10; \
	done

health-check: ## Perform comprehensive health check
	@echo "$(YELLOW)🏥 NextContact Health Check$(NC)"
	@echo "========================="
	
	@echo "$(YELLOW)Service Status:$(NC)"
	@systemctl --user is-active $(SERVICE_NAME) >/dev/null 2>&1 && echo "$(GREEN)✅ Service is running$(NC)" || echo "$(RED)❌ Service is not running$(NC)"
	
	@echo "$(YELLOW)API Health:$(NC)"
	@curl -s -f http://localhost:$(PORT)/health >/dev/null 2>&1 && echo "$(GREEN)✅ API is responding$(NC)" || echo "$(RED)❌ API is not responding$(NC)"
	
	@echo "$(YELLOW)Database Connection:$(NC)"
	@if command -v psql >/dev/null 2>&1; then \
		pg_isready -h $(DB_HOST) -U $(DB_USER) >/dev/null 2>&1 && echo "$(GREEN)✅ Database is accessible$(NC)" || echo "$(RED)❌ Database is not accessible$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  PostgreSQL client not available$(NC)"; \
	fi
	
	@echo "$(YELLOW)Disk Space:$(NC)"
	@df -h $(INSTALL_DIR) | tail -1 | awk '{if(int($$5) > 80) print "$(RED)❌ Disk usage high: " $$5 "$(NC)"; else print "$(GREEN)✅ Disk usage OK: " $$5 "$(NC)"}'
	
	@echo "$(YELLOW)Log Files:$(NC)"
	@if [ -f "$(LOG_DIR)/nextcontact.log" ]; then \
		echo "$(GREEN)✅ Log file exists$(NC)"; \
		tail -5 $(LOG_DIR)/nextcontact.log | grep -i error >/dev/null && echo "$(YELLOW)⚠️  Recent errors found in logs$(NC)" || echo "$(GREEN)✅ No recent errors$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  Log file not found$(NC)"; \
	fi

# =============================================================================
# DEVELOPMENT TARGETS
# =============================================================================

dev-start: ## Start in development mode with auto-reload
	@echo "$(YELLOW)🔧 Starting in development mode...$(NC)"
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python start_server.py --reload --host 127.0.0.1 --port $(PORT)

dev-test: ## Run development tests
	@echo "$(YELLOW)🧪 Running development tests...$(NC)"
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python test_webhook.py --base-url http://localhost:$(PORT)
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python test_integration.py --base-url http://localhost:$(PORT) --verbose

shell: ## Open Python shell with app context
	@echo "$(YELLOW)🐚 Opening Python shell...$(NC)"
	cd $(INSTALL_DIR) && $(VENV_DIR)/bin/python -c "from app.main import app; from app.core.database import engine; print('NextContact shell ready. Available: app, engine')"

# =============================================================================
# UTILITY TARGETS
# =============================================================================

info: ## Show installation information
	@echo "$(GREEN)NextContact Installation Information$(NC)"
	@echo "===================================="
	@echo "Installation directory: $(INSTALL_DIR)"
	@echo "Virtual environment:    $(VENV_DIR)"
	@echo "Configuration file:     $(INSTALL_DIR)/.env"
	@echo "Log directory:          $(LOG_DIR)"
	@echo "Data directory:         $(DATA_DIR)"
	@echo "Service name:           $(SERVICE_NAME)"
	@echo "Service file:           $(SYSTEMD_USER_DIR)/$(SERVICE_NAME)"
	@echo "Application URL:        http://localhost:$(PORT)"
	@echo ""
	@echo "$(YELLOW)Quick Commands:$(NC)"
	@echo "  Start:    make start"
	@echo "  Stop:     make stop"  
	@echo "  Status:   make status"
	@echo "  Logs:     make logs"
	@echo "  Health:   make health-check"

requirements: ## Show system requirements
	@echo "$(YELLOW)NextContact System Requirements$(NC)"
	@echo "==============================="
	@echo "Required packages:"
	@echo "  - python3.11 (or compatible Python 3.9+)"
	@echo "  - python3.11-venv"
	@echo "  - git"
	@echo "  - curl"
	@echo ""
	@echo "Optional packages:"
	@echo "  - postgresql (for database)"
	@echo "  - postgresql-client"
	@echo "  - nginx (for reverse proxy)"
	@echo ""
	@echo "Install command:"
	@echo "  sudo apt update"
	@echo "  sudo apt install python3.11 python3.11-venv git curl postgresql postgresql-contrib nginx"

# Default target
.DEFAULT_GOAL := help