from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime


class DialogRole(BaseModel):
    """Роль участника диалога"""
    speaker_id: str
    role: str  # "operator" или "client"
    confidence: float
    reasoning: str


class DialogSummary(BaseModel):
    """Саммари диалога"""
    brief_summary: str
    key_topics: List[str]
    client_request: str
    operator_response: str
    resolution_status: str
    
    
class DialogAnalysisResult(BaseModel):
    """Результат анализа диалога"""
    roles: List[DialogRole]
    summary: DialogSummary
    structured_dialog: List[Dict[str, Any]]
    analysis_metadata: Dict[str, Any]


class AnalysisRequest(BaseModel):
    """Запрос на анализ"""
    conversation_id: int
    analysis_type: str = "dialog"  # "dialog", "sentiment", "pauses"


class AnalysisResponse(BaseModel):
    """Ответ на запрос анализа"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class LLMRequest(BaseModel):
    """Запрос к LLM"""
    system_prompt: str
    user_content: str
    
    
class LLMResponse(BaseModel):
    """Ответ от LLM"""
    content: str
    metadata: Optional[Dict[str, Any]] = None