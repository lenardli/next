from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.responses import StatusResponse, ConversationStatus
from app.services.conversation_service import get_conversation
from app.workers.transcription_worker import transcription_worker
from app.workers.analysis_worker import analysis_worker
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/status/{conversation_id}", response_model=StatusResponse)
async def get_conversation_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает централизованный статус обработки разговора
    Объединяет информацию о всех этапах: загрузка, транскрибация, анализ
    """
    try:
        # Получаем данные разговора
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return StatusResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Определяем текущий этап и прогресс
        stage, progress = determine_current_stage(conversation)
        
        # Проверяем статус worker'ов
        transcription_worker_status = await transcription_worker.get_transcription_status(conversation_id)
        analysis_worker_status = await analysis_worker.get_analysis_status(conversation_id)
        
        # Определяем статусы этапов
        upload_status = "completed" if conversation.local_file_path else "pending"
        
        transcription_status = determine_transcription_status(
            conversation, transcription_worker_status
        )
        
        analysis_status = determine_analysis_status(
            conversation, analysis_worker_status
        )
        
        # Определяем наличие ошибок
        last_error, error_stage = extract_error_info(conversation)
        
        # Создаем объект статуса
        status = ConversationStatus(
            conversation_id=conversation_id,
            status=conversation.status,
            stage=stage,
            progress=progress,
            
            upload_status=upload_status,
            transcription_status=transcription_status,
            analysis_status=analysis_status,
            
            has_audio_file=bool(conversation.local_file_path),
            has_transcription=bool(conversation.transcription_text),
            has_analysis=bool(conversation.final_analysis),
            
            last_error=last_error,
            error_stage=error_stage,
            
            created_at=conversation.created_at or datetime.utcnow(),
            last_updated=conversation.completed_at or conversation.created_at or datetime.utcnow(),
            estimated_completion=estimate_completion_time(conversation, stage)
        )
        
        logger.info(f"Статус разговора {conversation_id}: {stage} ({progress*100:.1f}%)")
        
        return StatusResponse(
            success=True,
            data=status,
            metadata={
                "last_check": datetime.utcnow().isoformat(),
                "worker_statuses": {
                    "transcription": transcription_worker_status,
                    "analysis": analysis_worker_status
                }
            }
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения статуса разговора {conversation_id}: {str(e)}")
        return StatusResponse(
            success=False,
            error=f"Ошибка получения статуса: {str(e)}"
        )


def determine_current_stage(conversation) -> tuple[str, float]:
    """Определяет текущий этап и прогресс (0.0-1.0)"""
    if not conversation.local_file_path:
        return "upload", 0.1
    
    if conversation.status in ["uploaded"]:
        return "upload", 0.2
    
    if conversation.status in ["transcribing"]:
        return "transcription", 0.4
    
    if conversation.status in ["analyzing"]:
        if conversation.transcription_text:
            return "analysis", 0.7
        else:
            return "transcription", 0.6
    
    if conversation.status in ["completed"]:
        return "completed", 1.0
    
    if conversation.status in ["error"]:
        # Определяем на каком этапе произошла ошибка
        if not conversation.transcription_text:
            return "transcription", 0.3
        elif not conversation.final_analysis:
            return "analysis", 0.8
        else:
            return "completed", 0.9
    
    return "upload", 0.1


def determine_transcription_status(conversation, worker_status: str) -> str:
    """Определяет статус транскрибации"""
    if conversation.transcription_text:
        return "completed"
    
    if worker_status == "running":
        return "in_progress"
    
    if conversation.status == "transcribing":
        return "in_progress"
    
    if conversation.status == "error" and not conversation.transcription_text:
        return "error"
    
    if conversation.local_file_path:
        return "pending"
    
    return "waiting"


def determine_analysis_status(conversation, worker_status: str) -> str:
    """Определяет статус анализа"""
    if conversation.final_analysis:
        return "completed"
    
    if worker_status == "running":
        return "in_progress"
    
    if conversation.status == "analyzing":
        return "in_progress"
    
    if conversation.status == "error" and conversation.transcription_text and not conversation.final_analysis:
        return "error"
    
    if conversation.transcription_text:
        return "pending"
    
    return "waiting"


def extract_error_info(conversation) -> tuple[str, str]:
    """Извлекает информацию об ошибках"""
    if conversation.status != "error":
        return None, None
    
    # Пытаемся извлечь ошибку из final_analysis
    if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
        error_info = conversation.final_analysis.get("error")
        error_stage = conversation.final_analysis.get("step", "unknown")
        
        if error_info:
            return str(error_info), error_stage
    
    # Общая ошибка
    if not conversation.transcription_text:
        return "Ошибка транскрибации", "transcription"
    elif not conversation.final_analysis:
        return "Ошибка анализа", "analysis"
    else:
        return "Неизвестная ошибка", "unknown"


def estimate_completion_time(conversation, stage: str) -> datetime:
    """Оценивает время завершения обработки"""
    from datetime import timedelta
    
    base_time = datetime.utcnow()
    
    if stage == "upload":
        return base_time + timedelta(minutes=1)
    elif stage == "transcription":
        # Оценка: 1 минута на каждые 10 секунд аудио
        if conversation.duration_seconds:
            duration_minutes = conversation.duration_seconds / 60
            estimated_minutes = max(1, duration_minutes / 10)
        else:
            estimated_minutes = 5  # По умолчанию 5 минут
        return base_time + timedelta(minutes=estimated_minutes)
    elif stage == "analysis":
        return base_time + timedelta(minutes=2)
    else:
        return base_time


@router.get("/api/status/{conversation_id}/detailed", response_model=StatusResponse)
async def get_detailed_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает детальный статус с дополнительной диагностической информацией
    """
    try:
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return StatusResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Получаем базовый статус
        basic_status_response = await get_conversation_status(conversation_id, db)
        if not basic_status_response.success:
            return basic_status_response
        
        # Добавляем детальную диагностическую информацию
        detailed_metadata = {
            "conversation_data": {
                "audio_url": conversation.audio_url,
                "local_file_path": conversation.local_file_path,
                "webhook_url": conversation.webhook_url,
                "duration_seconds": conversation.duration_seconds
            },
            "processing_results": {
                "transcription_length": len(conversation.transcription_text or ""),
                "has_whisperx_result": bool(conversation.whisperx_result),
                "analysis_keys": list(conversation.final_analysis.keys()) if conversation.final_analysis else []
            },
            "timestamps": {
                "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
                "upload_timestamp": conversation.upload_timestamp.isoformat() if conversation.upload_timestamp else None,
                "completed_at": conversation.completed_at.isoformat() if conversation.completed_at else None
            }
        }
        
        # Объединяем с базовыми метаданными
        if basic_status_response.metadata:
            basic_status_response.metadata.update(detailed_metadata)
        else:
            basic_status_response.metadata = detailed_metadata
        
        return basic_status_response
        
    except Exception as e:
        logger.error(f"Ошибка получения детального статуса {conversation_id}: {str(e)}")
        return StatusResponse(
            success=False,
            error=f"Ошибка получения детального статуса: {str(e)}"
        )