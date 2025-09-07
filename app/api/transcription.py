from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.responses import StandardResponse
from app.workers.transcription_worker import transcription_worker
from app.workers.analysis_worker import analysis_worker
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/transcribe/{conversation_id}", response_model=StandardResponse)
async def start_full_transcription(
    conversation_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Запустить полную транскрибацию разговора
    Включает: транскрибацию аудио + базовый анализ LLM
    """
    try:
        # Проверяем существование разговора
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Проверяем наличие аудиофайла
        if not conversation.local_file_path:
            return StandardResponse(
                success=False,
                error="Аудиофайл не загружен. Сначала загрузите аудио через /api/upload"
            )
        
        # Проверяем текущий статус
        if conversation.status == "transcribing":
            return StandardResponse(
                success=False,
                error="Транскрибация уже выполняется"
            )
        
        if conversation.status == "analyzing":
            return StandardResponse(
                success=False,
                error="Разговор уже находится в процессе анализа"
            )
        
        if conversation.status == "completed":
            return StandardResponse(
                success=True,
                data={"message": "Транскрибация уже завершена"},
                metadata={
                    "conversation_id": conversation_id,
                    "current_status": conversation.status,
                    "has_transcription": bool(conversation.transcription_text),
                    "has_analysis": bool(conversation.final_analysis)
                }
            )
        
        # Обновляем статус на "transcribing"
        conversation.status = "transcribing"
        await db.commit()
        
        # Запускаем фоновую задачу транскрибации
        background_tasks.add_task(
            _execute_full_transcription_pipeline,
            conversation_id,
            conversation.local_file_path
        )
        
        logger.info(f"Запущена полная транскрибация для разговора {conversation_id}")
        
        return StandardResponse(
            success=True,
            data={
                "message": "Транскрибация запущена",
                "conversation_id": conversation_id,
                "status": "transcribing"
            },
            metadata={
                "estimated_duration": "5-15 минут",
                "stages": ["transcription", "analysis"],
                "check_status_url": f"/api/status/{conversation_id}"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка запуска транскрибации для разговора {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка запуска транскрибации: {str(e)}"
        )


async def _execute_full_transcription_pipeline(conversation_id: int, audio_file_path: str):
    """
    Выполняет полный пайплайн: транскрибация + анализ
    Выполняется в фоновом режиме
    """
    try:
        logger.info(f"Начало пайплайна транскрибации для разговора {conversation_id}")
        
        # Этап 1: Транскрибация через WhisperX
        logger.info(f"Этап 1: Транскрибация аудио для разговора {conversation_id}")
        
        # Используем функцию из transcription_worker
        from app.workers.transcription_worker import process_transcription
        transcription_success = await process_transcription(conversation_id)
        
        if not transcription_success:
            logger.error(f"Ошибка транскрибации для разговора {conversation_id}")
            await _update_conversation_status(conversation_id, "error")
            return
        
        logger.info(f"Транскрибация завершена для разговора {conversation_id}")
        
        # Этап 2: Анализ текста через LLM
        logger.info(f"Этап 2: Анализ текста для разговора {conversation_id}")
        await _update_conversation_status(conversation_id, "analyzing")
        
        # Используем функцию из analysis_worker
        from app.workers.analysis_worker import process_dialog_analysis
        analysis_success = await process_dialog_analysis(conversation_id)
        
        if not analysis_success:
            logger.error(f"Ошибка анализа для разговора {conversation_id}")
            await _update_conversation_status(conversation_id, "error")
            return
        
        # Успешное завершение
        await _update_conversation_status(conversation_id, "completed")
        logger.info(f"Полный пайплайн завершен для разговора {conversation_id}")
        
    except Exception as e:
        logger.error(f"Критическая ошибка в пайплайне для разговора {conversation_id}: {str(e)}")
        await _update_conversation_status(conversation_id, "error")


async def _update_conversation_status(conversation_id: int, status: str):
    """Обновляет статус разговора в базе данных"""
    try:
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            conversation = await db.get(Conversation, conversation_id)
            if conversation:
                conversation.status = status
                if status == "completed":
                    from datetime import datetime
                    conversation.completed_at = datetime.utcnow()
                await db.commit()
                
        logger.info(f"Статус разговора {conversation_id} обновлен на: {status}")
        
    except Exception as e:
        logger.error(f"Ошибка обновления статуса разговора {conversation_id}: {str(e)}"))


@router.post("/transcribe/{conversation_id}/quick", response_model=StandardResponse)
async def start_quick_transcription(
    conversation_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Запустить быструю транскрибацию (только WhisperX, без анализа)
    """
    try:
        # Проверяем существование разговора
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Проверяем наличие аудиофайла
        if not conversation.local_file_path:
            return StandardResponse(
                success=False,
                error="Аудиофайл не загружен"
            )
        
        # Проверяем, есть ли уже транскрипция
        if conversation.transcription_text:
            return StandardResponse(
                success=True,
                data={"message": "Транскрипция уже существует"},
                metadata={
                    "conversation_id": conversation_id,
                    "transcription_length": len(conversation.transcription_text)
                }
            )
        
        # Обновляем статус
        conversation.status = "transcribing"
        await db.commit()
        
        # Запускаем только транскрибацию
        background_tasks.add_task(
            _execute_transcription_only,
            conversation_id,
            conversation.local_file_path
        )
        
        logger.info(f"Запущена быстрая транскрибация для разговора {conversation_id}")
        
        return StandardResponse(
            success=True,
            data={
                "message": "Быстрая транскрибация запущена",
                "conversation_id": conversation_id,
                "mode": "transcription_only"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка запуска быстрой транскрибации: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка запуска быстрой транскрибации: {str(e)}"
        )


async def _execute_transcription_only(conversation_id: int, audio_file_path: str):
    """
    Выполняет только транскрибацию без анализа
    """
    try:
        from app.workers.transcription_worker import process_transcription
        
        logger.info(f"Начало транскрибации для разговора {conversation_id}")
        
        success = await process_transcription(conversation_id)
        
        if success:
            # Оставляем статус "analyzing" чтобы показать, что транскрибация готова
            logger.info(f"Транскрибация завершена для разговора {conversation_id}")
        else:
            await _update_conversation_status(conversation_id, "error")
            logger.error(f"Ошибка транскрибации для разговора {conversation_id}")
            
    except Exception as e:
        logger.error(f"Критическая ошибка в транскрибации для разговора {conversation_id}: {str(e)}")
        await _update_conversation_status(conversation_id, "error")