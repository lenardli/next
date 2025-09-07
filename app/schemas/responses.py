from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime


class StandardResponse(BaseModel):
    """Унифицированная схема ответа для всех API endpoints"""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class PaginationMetadata(BaseModel):
    """Метаданные для пагинации"""
    total: int
    page: int
    size: int
    pages: int


class ConversationSummary(BaseModel):
    """Краткая информация о разговоре для списка"""
    id: int
    audio_url: str
    status: str
    duration_seconds: Optional[float] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    has_transcription: bool = False
    has_analysis: bool = False
    
    class Config:
        from_attributes = True


class ConversationDetail(BaseModel):
    """Детальная информация о разговоре"""
    id: int
    audio_url: str
    local_file_path: Optional[str] = None
    webhook_url: Optional[str] = None
    status: str
    duration_seconds: Optional[float] = None
    
    # Результаты обработки
    transcription_text: Optional[str] = None
    summary_text: Optional[str] = None
    
    # Метаданные
    created_at: datetime
    completed_at: Optional[datetime] = None
    upload_timestamp: Optional[datetime] = None
    
    # Флаги готовности
    has_transcription: bool = False
    has_analysis: bool = False
    webhook_sent: bool = False
    
    class Config:
        from_attributes = True


class ConversationStatus(BaseModel):
    """Статус обработки разговора"""
    conversation_id: int
    status: str
    stage: str  # "upload", "transcription", "analysis", "completed"
    progress: Optional[float] = None  # 0.0 - 1.0
    
    # Статусы этапов
    upload_status: str = "pending"
    transcription_status: str = "pending" 
    analysis_status: str = "pending"
    
    # Результаты
    has_audio_file: bool = False
    has_transcription: bool = False
    has_analysis: bool = False
    
    # Ошибки
    last_error: Optional[str] = None
    error_stage: Optional[str] = None
    
    # Временные метки
    created_at: datetime
    last_updated: datetime
    estimated_completion: Optional[datetime] = None


class ConversationListResponse(StandardResponse):
    """Ответ для списка разговоров"""
    data: List[ConversationSummary]
    metadata: PaginationMetadata


class ConversationDetailResponse(StandardResponse):
    """Ответ для детальной информации о разговоре"""
    data: ConversationDetail


class StatusResponse(StandardResponse):
    """Ответ для статуса разговора"""
    data: ConversationStatus