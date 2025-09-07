from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.health import router as health_router
from app.api.upload import router as upload_router
from app.api.transcribe import router as transcribe_router
from app.api.analyze import router as analyze_router
from app.core.config import settings

# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="NextContact - сервис анализа аудиозаписей разговоров",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене указать конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router, tags=["Health"])
app.include_router(upload_router, tags=["Audio Upload"])
app.include_router(transcribe_router, tags=["Transcription"])
app.include_router(analyze_router, tags=["Analysis"])

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "NextContact API",
        "version": "1.0.0",
        "status": "running"
    }