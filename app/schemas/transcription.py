from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime


class WhisperXSegment(BaseModel):
    """Сегмент результата от WhisperX"""
    speaker: str
    text: str
    start: float
    end: float


class WhisperXResponse(BaseModel):
    """Полный ответ от WhisperX API"""
    text: str
    result: List[WhisperXSegment]
    duration: float


class TranscriptionRequest(BaseModel):
    """Запрос на транскрибацию"""
    conversation_id: int


class TranscriptionResponse(BaseModel):
    """Ответ на запрос транскрибации"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class TranscriptionStatus(BaseModel):
    """Статус транскрибации"""
    conversation_id: int
    status: str
    progress: Optional[float] = None
    transcription_text: Optional[str] = None
    segments_count: Optional[int] = None
    duration: Optional[float] = None
    error: Optional[str] = None