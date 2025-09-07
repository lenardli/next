from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.audio import AudioUploadRequest, AudioUploadResponse, ConversationResponse
from app.services.audio_service import download_audio_file, validate_audio_file
from app.services.conversation_service import create_conversation
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/upload", response_model=AudioUploadResponse)
async def upload_audio(
    request: AudioUploadRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Загружает аудиофайл по URL и создает запись в БД
    """
    try:
        audio_url = str(request.audio_url)
        webhook_url = str(request.webhook_url) if request.webhook_url else None
        
        logger.info(f"Начинаем загрузку аудио: {audio_url}")
        
        # Скачиваем файл
        local_file_path, download_error = await download_audio_file(audio_url)
        if download_error:
            logger.error(f"Ошибка загрузки: {download_error}")
            return AudioUploadResponse(
                success=False,
                error=download_error
            )
        
        # Валидируем файл
        is_valid, validation_error = validate_audio_file(local_file_path)
        if not is_valid:
            logger.error(f"Ошибка валидации: {validation_error}")
            return AudioUploadResponse(
                success=False,
                error=validation_error
            )
        
        # Создаем запись в БД
        conversation = await create_conversation(
            audio_url=audio_url,
            local_file_path=local_file_path,
            webhook_url=webhook_url,
            db=db
        )
        
        logger.info(f"Аудио успешно загружено, ID разговора: {conversation.id}")
        
        return AudioUploadResponse(
            success=True,
            data={
                "conversation_id": conversation.id,
                "status": conversation.status,
                "audio_url": conversation.audio_url,
                "local_file_path": conversation.local_file_path,
                "created_at": conversation.created_at.isoformat()
            }
        )
        
    except Exception as e:
        logger.error(f"Неожиданная ошибка при загрузке аудио: {str(e)}")
        return AudioUploadResponse(
            success=False,
            error=f"Внутренняя ошибка сервера: {str(e)}"
        )


@router.get("/api/conversations/{conversation_id}", response_model=AudioUploadResponse)
async def get_conversation_info(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Получает информацию о разговоре по ID"""
    try:
        from app.services.conversation_service import get_conversation
        
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return AudioUploadResponse(
                success=False,
                error="Разговор не найден"
            )
        
        return AudioUploadResponse(
            success=True,
            data={
                "conversation_id": conversation.id,
                "status": conversation.status,
                "audio_url": conversation.audio_url,
                "local_file_path": conversation.local_file_path,
                "created_at": conversation.created_at.isoformat() if conversation.created_at else None
            }
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения информации о разговоре {conversation_id}: {str(e)}")
        return AudioUploadResponse(
            success=False,
            error=f"Ошибка получения данных: {str(e)}"
        )