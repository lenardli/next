from fastapi import APIRouter
from datetime import datetime

router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "nextcontact",
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat()
    }