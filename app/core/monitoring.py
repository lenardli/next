"""
Performance Monitoring and Metrics for NextContact

This module provides comprehensive performance monitoring, metrics collection,
and system health tracking for the NextContact service.

Features:
- Request timing and performance metrics
- System resource monitoring
- Processing pipeline metrics
- Error rate tracking
- Custom metrics collection
- Health check diagnostics

Usage:
    from app.core.monitoring import metrics, performance_monitor
    
    # Time a function
    @performance_monitor.time_function
    async def some_function():
        pass
    
    # Record custom metric
    metrics.record_metric("custom_event", value=1, labels={"type": "test"})
"""

import time
import asyncio
import psutil
import logging
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import statistics
import functools


logger = logging.getLogger(__name__)


@dataclass
class MetricRecord:
    """Individual metric record"""
    name: str
    value: float
    timestamp: datetime
    labels: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "name": self.name,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "labels": self.labels
        }


@dataclass  
class PerformanceStats:
    """Performance statistics container"""
    count: int = 0
    total_time: float = 0.0
    min_time: float = float('inf')
    max_time: float = 0.0
    recent_times: deque = field(default_factory=lambda: deque(maxlen=100))
    
    def add_timing(self, duration: float):
        """Add a timing measurement"""
        self.count += 1
        self.total_time += duration
        self.min_time = min(self.min_time, duration)
        self.max_time = max(self.max_time, duration)
        self.recent_times.append(duration)
    
    @property
    def avg_time(self) -> float:
        """Average execution time"""
        return self.total_time / self.count if self.count > 0 else 0.0
    
    @property
    def recent_avg_time(self) -> float:
        """Recent average execution time"""
        return statistics.mean(self.recent_times) if self.recent_times else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "count": self.count,
            "avg_time_ms": self.avg_time * 1000,
            "min_time_ms": self.min_time * 1000 if self.min_time != float('inf') else 0,
            "max_time_ms": self.max_time * 1000,
            "recent_avg_time_ms": self.recent_avg_time * 1000,
            "recent_samples": len(self.recent_times)
        }


class MetricsCollector:
    """Centralized metrics collection system"""
    
    def __init__(self, max_records: int = 10000):
        self.max_records = max_records
        self.metrics: deque = deque(maxlen=max_records)
        self.counters: Dict[str, int] = defaultdict(int)
        self.gauges: Dict[str, float] = {}
        self.performance_stats: Dict[str, PerformanceStats] = defaultdict(PerformanceStats)
        self._start_time = datetime.utcnow()
    
    def record_metric(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Record a custom metric"""
        metric = MetricRecord(
            name=name,
            value=value,
            timestamp=datetime.utcnow(),
            labels=labels or {}
        )
        self.metrics.append(metric)
        logger.debug(f"Recorded metric: {name} = {value}")
    
    def increment_counter(self, name: str, labels: Optional[Dict[str, str]] = None):
        """Increment a counter metric"""
        key = f"{name}:{labels}" if labels else name
        self.counters[key] += 1
        self.record_metric(f"{name}_total", self.counters[key], labels)
    
    def set_gauge(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Set a gauge metric value"""
        key = f"{name}:{labels}" if labels else name
        self.gauges[key] = value
        self.record_metric(name, value, labels)
    
    def record_timing(self, name: str, duration: float, labels: Optional[Dict[str, str]] = None):
        """Record timing information"""
        key = f"{name}:{labels}" if labels else name
        self.performance_stats[key].add_timing(duration)
        self.record_metric(f"{name}_duration", duration, labels)
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get comprehensive metrics summary"""
        now = datetime.utcnow()
        uptime = (now - self._start_time).total_seconds()
        
        # Recent metrics (last hour)
        hour_ago = now - timedelta(hours=1)
        recent_metrics = [m for m in self.metrics if m.timestamp > hour_ago]
        
        return {
            "system": {
                "uptime_seconds": uptime,
                "total_metrics": len(self.metrics),
                "recent_metrics_count": len(recent_metrics),
                "timestamp": now.isoformat()
            },
            "counters": dict(self.counters),
            "gauges": dict(self.gauges),
            "performance": {
                name: stats.to_dict() 
                for name, stats in self.performance_stats.items()
            }
        }
    
    def get_recent_metrics(self, minutes: int = 5) -> List[Dict[str, Any]]:
        """Get metrics from the last N minutes"""
        cutoff = datetime.utcnow() - timedelta(minutes=minutes)
        return [
            m.to_dict() 
            for m in self.metrics 
            if m.timestamp > cutoff
        ]


class PerformanceMonitor:
    """Performance monitoring utilities"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics = metrics_collector
    
    def time_function(self, name: Optional[str] = None):
        """Decorator to time function execution"""
        def decorator(func: Callable):
            metric_name = name or f"{func.__module__}.{func.__name__}"
            
            if asyncio.iscoroutinefunction(func):
                @functools.wraps(func)
                async def async_wrapper(*args, **kwargs):
                    start_time = time.time()
                    try:
                        result = await func(*args, **kwargs)
                        self.metrics.increment_counter(f"{metric_name}_success")
                        return result
                    except Exception as e:
                        self.metrics.increment_counter(f"{metric_name}_error", {"error_type": type(e).__name__})
                        raise
                    finally:
                        duration = time.time() - start_time
                        self.metrics.record_timing(metric_name, duration)
                
                return async_wrapper
            else:
                @functools.wraps(func)
                def sync_wrapper(*args, **kwargs):
                    start_time = time.time()
                    try:
                        result = func(*args, **kwargs)
                        self.metrics.increment_counter(f"{metric_name}_success")
                        return result
                    except Exception as e:
                        self.metrics.increment_counter(f"{metric_name}_error", {"error_type": type(e).__name__})
                        raise
                    finally:
                        duration = time.time() - start_time
                        self.metrics.record_timing(metric_name, duration)
                
                return sync_wrapper
        
        return decorator
    
    def time_block(self, name: str):
        """Context manager to time code blocks"""
        return TimingContext(self.metrics, name)
    
    def record_pipeline_stage(self, conversation_id: int, stage: str, duration: float, success: bool):
        """Record pipeline stage performance"""
        labels = {
            "conversation_id": str(conversation_id),
            "stage": stage,
            "success": str(success)
        }
        
        self.metrics.record_timing(f"pipeline_{stage}", duration, labels)
        
        if success:
            self.metrics.increment_counter(f"pipeline_{stage}_success")
        else:
            self.metrics.increment_counter(f"pipeline_{stage}_failure")


class TimingContext:
    """Context manager for timing code blocks"""
    
    def __init__(self, metrics: MetricsCollector, name: str, labels: Optional[Dict[str, str]] = None):
        self.metrics = metrics
        self.name = name
        self.labels = labels
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            self.metrics.record_timing(self.name, duration, self.labels)
            
            if exc_type is None:
                self.metrics.increment_counter(f"{self.name}_success", self.labels)
            else:
                error_labels = dict(self.labels or {})
                error_labels["error_type"] = exc_type.__name__
                self.metrics.increment_counter(f"{self.name}_error", error_labels)


class SystemMonitor:
    """System resource monitoring"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics = metrics_collector
        self._monitoring = False
    
    async def start_monitoring(self, interval: int = 30):
        """Start system monitoring background task"""
        self._monitoring = True
        
        while self._monitoring:
            try:
                await self.collect_system_metrics()
                await asyncio.sleep(interval)
            except Exception as e:
                logger.error(f"System monitoring error: {str(e)}")
                await asyncio.sleep(interval)
    
    def stop_monitoring(self):
        """Stop system monitoring"""
        self._monitoring = False
    
    async def collect_system_metrics(self):
        """Collect current system metrics"""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            self.metrics.set_gauge("system_cpu_percent", cpu_percent)
            
            # Memory metrics
            memory = psutil.virtual_memory()
            self.metrics.set_gauge("system_memory_percent", memory.percent)
            self.metrics.set_gauge("system_memory_available_mb", memory.available / (1024 * 1024))
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            self.metrics.set_gauge("system_disk_percent", (disk.used / disk.total) * 100)
            
            # Network metrics (if available)
            try:
                network = psutil.net_io_counters()
                self.metrics.set_gauge("system_network_bytes_sent", network.bytes_sent)
                self.metrics.set_gauge("system_network_bytes_recv", network.bytes_recv)
            except Exception:
                pass  # Network metrics might not be available in all environments
            
            # Process metrics
            process = psutil.Process()
            self.metrics.set_gauge("process_cpu_percent", process.cpu_percent())
            self.metrics.set_gauge("process_memory_mb", process.memory_info().rss / (1024 * 1024))
            
        except Exception as e:
            logger.error(f"Error collecting system metrics: {str(e)}")


class HealthChecker:
    """System health checking utilities"""
    
    def __init__(self):
        self.health_checks: Dict[str, Callable] = {}
    
    def register_check(self, name: str, check_func: Callable):
        """Register a health check function"""
        self.health_checks[name] = check_func
    
    async def run_health_checks(self) -> Dict[str, Any]:
        """Run all registered health checks"""
        results = {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": "healthy",
            "checks": {}
        }
        
        for name, check_func in self.health_checks.items():
            try:
                if asyncio.iscoroutinefunction(check_func):
                    check_result = await check_func()
                else:
                    check_result = check_func()
                
                results["checks"][name] = {
                    "status": "healthy",
                    "details": check_result
                }
                
            except Exception as e:
                results["checks"][name] = {
                    "status": "unhealthy",
                    "error": str(e)
                }
                results["overall_status"] = "unhealthy"
        
        return results
    
    async def basic_system_check(self) -> Dict[str, Any]:
        """Basic system health check"""
        try:
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            return {
                "cpu_percent": psutil.cpu_percent(),
                "memory_available_mb": memory.available / (1024 * 1024),
                "memory_percent": memory.percent,
                "disk_free_gb": disk.free / (1024 * 1024 * 1024),
                "disk_percent": (disk.used / disk.total) * 100
            }
        except Exception as e:
            raise Exception(f"System check failed: {str(e)}")


# Global instances
metrics = MetricsCollector()
performance_monitor = PerformanceMonitor(metrics)
system_monitor = SystemMonitor(metrics)
health_checker = HealthChecker()

# Register basic system health check
health_checker.register_check("system", health_checker.basic_system_check)


# Utility functions

def get_performance_summary() -> Dict[str, Any]:
    """Get comprehensive performance summary"""
    return {
        "metrics": metrics.get_metrics_summary(),
        "system_resources": asyncio.create_task(system_monitor.collect_system_metrics()),
        "timestamp": datetime.utcnow().isoformat()
    }

async def export_metrics(format_type: str = "json") -> str:
    """Export metrics in various formats"""
    if format_type == "json":
        import json
        return json.dumps(metrics.get_metrics_summary(), indent=2)
    elif format_type == "prometheus":
        # Basic Prometheus format export
        lines = []
        summary = metrics.get_metrics_summary()
        
        for counter_name, value in summary["counters"].items():
            lines.append(f"nextcontact_{counter_name.replace(':', '_')} {value}")
        
        for gauge_name, value in summary["gauges"].items():
            lines.append(f"nextcontact_{gauge_name.replace(':', '_')} {value}")
        
        return "\n".join(lines)
    else:
        raise ValueError(f"Unsupported export format: {format_type}")


# Middleware for FastAPI request timing

def create_timing_middleware():
    """Create FastAPI middleware for request timing"""
    from fastapi import Request, Response
    
    async def timing_middleware(request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            metrics.increment_counter("http_requests_total", {
                "method": request.method,
                "endpoint": str(request.url.path),
                "status": str(response.status_code)
            })
            return response
        except Exception as e:
            metrics.increment_counter("http_requests_total", {
                "method": request.method,
                "endpoint": str(request.url.path),
                "status": "error"
            })
            raise
        finally:
            duration = time.time() - start_time
            metrics.record_timing("http_request_duration", duration, {
                "method": request.method,
                "endpoint": str(request.url.path)
            })
    
    return timing_middleware