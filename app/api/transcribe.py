from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.transcription import TranscriptionRequest, TranscriptionResponse, TranscriptionStatus
from app.services.conversation_service import get_conversation
from app.workers.transcription_worker import transcription_worker
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/transcribe/{conversation_id}", response_model=TranscriptionResponse)
async def start_transcription(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Запускает процесс транскрибации для указанного разговора
    """
    try:
        logger.info(f"Запрос на транскрибацию разговора {conversation_id}")
        
        # Проверяем, что разговор существует
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return TranscriptionResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Проверяем статус разговора
        if conversation.status not in ["uploaded", "error"]:
            return TranscriptionResponse(
                success=False,
                error=f"Разговор в неподходящем статусе: {conversation.status}"
            )
        
        # Проверяем, что файл существует
        if not conversation.local_file_path:
            return TranscriptionResponse(
                success=False,
                error="Локальный файл не найден"
            )
        
        # Проверяем, не выполняется ли уже транскрибация
        if transcription_worker.is_transcription_running(conversation_id):
            return TranscriptionResponse(
                success=False,
                error="Транскрибация уже выполняется"
            )
        
        # Запускаем транскрибацию в фоне
        success = await transcription_worker.start_transcription_task(conversation_id)
        
        if not success:
            return TranscriptionResponse(
                success=False,
                error="Не удалось запустить транскрибацию"
            )
        
        logger.info(f"Транскрибация запущена для разговора {conversation_id}")
        
        return TranscriptionResponse(
            success=True,
            data={
                "conversation_id": conversation_id,
                "status": "transcribing",
                "message": "Транскрибация запущена"
            }
        )
        
    except Exception as e:
        logger.error(f"Ошибка запуска транскрибации для разговора {conversation_id}: {str(e)}")
        return TranscriptionResponse(
            success=False,
            error=f"Внутренняя ошибка сервера: {str(e)}"
        )


@router.get("/api/transcribe/status/{conversation_id}", response_model=TranscriptionResponse)
async def get_transcription_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает статус транскрибации для указанного разговора
    """
    try:
        # Получаем данные разговора из БД
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return TranscriptionResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Проверяем статус задачи в worker'е
        worker_status = await transcription_worker.get_transcription_status(conversation_id)
        
        # Формируем ответ
        status_data = {
            "conversation_id": conversation_id,
            "status": conversation.status,
            "transcription_text": conversation.transcription_text,
            "duration": conversation.duration_seconds
        }
        
        if worker_status:
            status_data["worker_status"] = worker_status
        
        # Если есть результат WhisperX, добавляем дополнительную информацию
        if conversation.whisperx_result:
            whisperx_data = conversation.whisperx_result
            status_data.update({
                "segments_count": len(whisperx_data.get("result", [])),
                "speaker_analysis": whisperx_data.get("speaker_analysis")
            })
        
        return TranscriptionResponse(
            success=True,
            data=status_data
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения статуса транскрибации {conversation_id}: {str(e)}")
        return TranscriptionResponse(
            success=False,
            error=f"Ошибка получения статуса: {str(e)}"
        )


@router.get("/api/transcribe/result/{conversation_id}", response_model=TranscriptionResponse)
async def get_transcription_result(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает полный результат транскрибации
    """
    try:
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return TranscriptionResponse(
                success=False,
                error="Разговор не найден"
            )
        
        if not conversation.transcription_text:
            return TranscriptionResponse(
                success=False,
                error="Транскрибация не выполнена или не завершена"
            )
        
        result_data = {
            "conversation_id": conversation_id,
            "status": conversation.status,
            "transcription_text": conversation.transcription_text,
            "duration": conversation.duration_seconds,
            "whisperx_result": conversation.whisperx_result
        }
        
        return TranscriptionResponse(
            success=True,
            data=result_data
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения результата транскрибации {conversation_id}: {str(e)}")
        return TranscriptionResponse(
            success=False,
            error=f"Ошибка получения результата: {str(e)}"
        )