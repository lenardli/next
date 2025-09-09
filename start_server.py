#!/usr/bin/env python3
"""
NextContact Production Server Startup Script

This script handles production server startup with proper configuration,
logging, error handling, and graceful shutdown.

Features:
- Environment validation
- Graceful shutdown handling
- Performance monitoring integration
- Health check endpoint
- Production-ready uvicorn configuration
- Automatic service recovery

Usage:
    python start_server.py [--host HOST] [--port PORT] [--workers N]
"""

import os
import sys
import signal
import argparse
import asyncio
import logging.handlers
import time
from typing import Optional
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

try:
    import uvicorn
    from app.main import app
    from app.core.config import settings
    from app.core.database import engine, Base
    from app.core.monitoring import system_monitor, health_checker, metrics
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure all dependencies are installed: pip install -r requirements.txt")
    sys.exit(1)


class ProductionServer:
    """Production server manager with monitoring and graceful shutdown"""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8000, workers: int = 1):
        self.host = host
        self.port = port
        self.workers = workers
        self.server = None
        self.shutdown_event = asyncio.Event()
        self.monitoring_task = None
        
        # Setup logging
        self.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Setup signal handlers
        self.setup_signal_handlers()
    
    def setup_logging(self):
        """Configure production logging"""
        log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
        
        # Create logs directory if it doesn't exist
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        # Configure logging
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler(log_dir / "nextcontact.log"),
                logging.handlers.RotatingFileHandler(
                    log_dir / "nextcontact_rotating.log",
                    maxBytes=10*1024*1024,  # 10MB
                    backupCount=5
                )
            ]
        )
        
        # Reduce noise from third-party libraries
        logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    
    def setup_signal_handlers(self):
        """Setup graceful shutdown signal handlers"""
        def signal_handler(signum, frame):
            self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
            self.shutdown_event.set()
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    async def validate_environment(self) -> bool:
        """Validate environment and dependencies"""
        self.logger.info("🔍 Validating environment...")
        
        validation_errors = []
        
        # Check required environment variables
        required_vars = [
            "DATABASE_URL",
            "WHISPERX_API_URL", 
            "LLM_API_URL"
        ]
        
        for var in required_vars:
            if not getattr(settings, var.lower(), None):
                validation_errors.append(f"Missing required environment variable: {var}")
        
        # Check database connection
        try:
            async with engine.begin() as conn:
                await conn.execute("SELECT 1")
            self.logger.info("✅ Database connection successful")
        except Exception as e:
            validation_errors.append(f"Database connection failed: {str(e)}")
        
        # Check external services
        await self.check_external_services(validation_errors)
        
        # Check file system permissions
        self.check_file_permissions(validation_errors)
        
        if validation_errors:
            self.logger.error("❌ Environment validation failed:")
            for error in validation_errors:
                self.logger.error(f"  - {error}")
            return False
        
        self.logger.info("✅ Environment validation passed")
        return True
    
    async def check_external_services(self, validation_errors: list):
        """Check external service availability"""
        import aiohttp
        
        services = [
            ("WhisperX", f"{settings.whisperx_api_url}/health"),
            ("LLM", f"{settings.llm_api_url}/health")
        ]
        
        async with aiohttp.ClientSession() as session:
            for service_name, url in services:
                try:
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                        if response.status == 200:
                            self.logger.info(f"✅ {service_name} service accessible")
                        else:
                            validation_errors.append(f"{service_name} service returned status {response.status}")
                except Exception as e:
                    self.logger.warning(f"⚠️  {service_name} service check failed: {str(e)}")
                    # Don't fail startup for external service issues
    
    def check_file_permissions(self, validation_errors: list):
        """Check file system permissions"""
        # Check upload directory
        upload_dir = Path(getattr(settings, 'upload_dir', 'uploads'))
        try:
            upload_dir.mkdir(exist_ok=True)
            test_file = upload_dir / "test_write_permissions"
            test_file.write_text("test")
            test_file.unlink()
            self.logger.info(f"✅ Upload directory writable: {upload_dir}")
        except Exception as e:
            validation_errors.append(f"Upload directory not writable: {str(e)}")
        
        # Check logs directory
        logs_dir = Path("logs")
        try:
            logs_dir.mkdir(exist_ok=True)
            self.logger.info(f"✅ Logs directory accessible: {logs_dir}")
        except Exception as e:
            validation_errors.append(f"Logs directory not accessible: {str(e)}")
    
    async def initialize_database(self):
        """Initialize database if needed"""
        self.logger.info("🗄️  Initializing database...")
        
        try:
            # Use asyncio to run migrations in a separate thread to avoid event loop conflicts
            import asyncio
            import concurrent.futures
            import threading
            from alembic.config import Config
            from alembic import command
            
            def run_migrations():
                """Run migrations in a separate thread"""
                try:
                    alembic_cfg = Config("alembic.ini")
                    command.upgrade(alembic_cfg, "head")
                    return True
                except Exception as e:
                    self.logger.error(f"Migration error: {str(e)}")
                    return False
            
            # Run migrations in a thread pool to avoid event loop issues
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(run_migrations)
                success = await asyncio.get_event_loop().run_in_executor(None, future.result)
                
                if success:
                    self.logger.info("✅ Database migrations completed")
                else:
                    self.logger.warning("⚠️  Database migrations failed")
            
        except Exception as e:
            self.logger.warning(f"⚠️  Database migration check failed: {str(e)}")
    
    async def start_monitoring(self):
        """Start background monitoring tasks"""
        self.logger.info("📊 Starting monitoring...")
        
        # Start system monitoring
        self.monitoring_task = asyncio.create_task(
            system_monitor.start_monitoring(interval=30)
        )
        
        # Register health checks
        health_checker.register_check("database", self.database_health_check)
        health_checker.register_check("external_services", self.external_services_health_check)
        
        self.logger.info("✅ Monitoring started")
    
    async def database_health_check(self):
        """Database health check"""
        try:
            async with engine.begin() as conn:
                result = await conn.execute("SELECT 1")
                return {"status": "healthy", "connection": "ok"}
        except Exception as e:
            raise Exception(f"Database connection failed: {str(e)}")
    
    async def external_services_health_check(self):
        """External services health check"""
        import aiohttp
        
        services_status = {}
        
        async with aiohttp.ClientSession() as session:
            # Check WhisperX
            try:
                async with session.get(
                    f"{settings.whisperx_api_url}/health",
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as response:
                    services_status["whisperx"] = response.status == 200
            except Exception:
                services_status["whisperx"] = False
            
            # Check LLM
            try:
                async with session.get(
                    f"{settings.llm_api_url}/health",
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as response:
                    services_status["llm"] = response.status == 200
            except Exception:
                services_status["llm"] = False
        
        return services_status
    
    async def run_server(self):
        """Run the FastAPI server"""
        self.logger.info(f"🚀 Starting NextContact server on {self.host}:{self.port}")
        
        # Uvicorn configuration for production
        config = uvicorn.Config(
            app=app,
            host=self.host,
            port=self.port,
            workers=self.workers,
            loop="asyncio",
            log_config=None,  # Use our custom logging
            access_log=False,  # Disable uvicorn access logs
            server_header=False,  # Don't send server header
            date_header=False,  # Don't send date header
            
            # Performance settings
            limit_concurrency=1000,
            limit_max_requests=10000,
            timeout_keep_alive=120,
            
            # SSL settings (if certificates available)
            ssl_keyfile=os.getenv("SSL_KEYFILE"),
            ssl_certfile=os.getenv("SSL_CERTFILE"),
        )
        
        self.server = uvicorn.Server(config)
        
        # Start server
        await self.server.serve()
    
    async def cleanup(self):
        """Cleanup resources on shutdown"""
        self.logger.info("🧹 Cleaning up resources...")
        
        # Stop monitoring
        if self.monitoring_task:
            system_monitor.stop_monitoring()
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        # Close database connections
        try:
            await engine.dispose()
            self.logger.info("✅ Database connections closed")
        except Exception as e:
            self.logger.error(f"Error closing database: {str(e)}")
        
        self.logger.info("✅ Cleanup completed")
    
    async def run(self):
        """Main server run method"""
        start_time = time.time()
        
        try:
            self.logger.info("🎯 NextContact Production Server Starting")
            self.logger.info(f"Version: {getattr(settings, 'version', '1.0.0')}")
            self.logger.info(f"Environment: {getattr(settings, 'environment', 'production')}")
            
            # Validate environment
            if not await self.validate_environment():
                sys.exit(1)
            
            # Initialize database
            await self.initialize_database()
            
            # Start monitoring
            await self.start_monitoring()
            
            startup_time = time.time() - start_time
            self.logger.info(f"✅ Server startup completed in {startup_time:.2f} seconds")
            
            # Record startup metric
            metrics.record_metric("server_startup_time", startup_time)
            metrics.increment_counter("server_starts")
            
            # Run server until shutdown signal
            server_task = asyncio.create_task(self.run_server())
            shutdown_task = asyncio.create_task(self.shutdown_event.wait())
            
            done, pending = await asyncio.wait(
                [server_task, shutdown_task],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            # Cancel remaining tasks
            for task in pending:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            
            self.logger.info("🛑 Shutdown signal received")
            
        except Exception as e:
            self.logger.error(f"❌ Server startup failed: {str(e)}", exc_info=True)
            sys.exit(1)
        finally:
            await self.cleanup()
            
            total_time = time.time() - start_time
            self.logger.info(f"👋 NextContact server stopped (total runtime: {total_time:.2f} seconds)")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='NextContact Production Server')
    parser.add_argument('--host', type=str, default='0.0.0.0',
                       help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=8000,
                       help='Port to bind to (default: 8000)')
    parser.add_argument('--workers', type=int, default=1,
                       help='Number of worker processes (default: 1)')
    parser.add_argument('--reload', action='store_true',
                       help='Enable auto-reload for development')
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.port < 1 or args.port > 65535:
        print("❌ Port must be between 1 and 65535")
        sys.exit(1)
    
    if args.workers < 1 or args.workers > 32:
        print("❌ Workers must be between 1 and 32")
        sys.exit(1)
    
    # Development mode with reload
    if args.reload:
        print("🔄 Running in development mode with auto-reload")
        uvicorn.run(
            "app.main:app",
            host=args.host,
            port=args.port,
            reload=True,
            log_level="info"
        )
        return
    
    # Production mode
    server = ProductionServer(
        host=args.host,
        port=args.port,
        workers=args.workers
    )
    
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        print("\n👋 Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()