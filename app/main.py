from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.api.health import router as health_router
from app.api.upload import router as upload_router
from app.api.transcribe import router as transcribe_router
from app.api.analyze import router as analyze_router
from app.api.status import router as status_router
from app.api.conversations import router as conversations_router
from app.api.transcription import router as transcription_router
from app.api.pause_analysis import router as pause_analysis_router
from app.api.sentiment_analysis import router as sentiment_analysis_router
from app.api.webhook import router as webhook_router
from app.api.web import router as web_router
from app.core.config import settings

# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="NextContact - сервис анализа аудиозаписей разговоров",
    version="1.0.0"
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене указать конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(web_router, tags=["Web Interface"])
app.include_router(health_router, tags=["Health"])
app.include_router(upload_router, tags=["Audio Upload"])
app.include_router(transcribe_router, tags=["Transcription"])
app.include_router(analyze_router, tags=["Analysis"])
app.include_router(status_router, prefix="/api", tags=["Status"])
app.include_router(conversations_router, prefix="/api", tags=["Conversations"])
app.include_router(transcription_router, prefix="/api", tags=["Unified Transcription"])
app.include_router(pause_analysis_router, prefix="/api", tags=["Pause Analysis"])
app.include_router(sentiment_analysis_router, prefix="/api", tags=["Sentiment Analysis"])
app.include_router(webhook_router, prefix="/api", tags=["Webhooks"])

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "NextContact API",
        "version": "1.0.0",
        "status": "running"
    }