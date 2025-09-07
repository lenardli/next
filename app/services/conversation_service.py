from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.conversation import Conversation
from typing import Optional
import logging

logger = logging.getLogger(__name__)


async def create_conversation(
    audio_url: str, 
    local_file_path: str,
    webhook_url: Optional[str],
    db: AsyncSession
) -> Conversation:
    """Создает новую запись разговора в БД"""
    try:
        conversation = Conversation(
            audio_url=audio_url,
            local_file_path=local_file_path,
            webhook_url=webhook_url,
            status="uploaded"
        )
        
        db.add(conversation)
        await db.commit()
        await db.refresh(conversation)
        
        logger.info(f"Создана запись разговора ID: {conversation.id}")
        return conversation
        
    except Exception as e:
        await db.rollback()
        logger.error(f"Ошибка создания записи разговора: {str(e)}")
        raise


async def update_conversation_status(
    conversation_id: int, 
    status: str, 
    db: AsyncSession
) -> bool:
    """Обновляет статус разговора"""
    try:
        result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conversation = result.scalar_one_or_none()
        
        if not conversation:
            return False
        
        conversation.status = status
        
        # Устанавливаем время завершения для финальных статусов
        if status in ["completed", "error"]:
            from sqlalchemy import func
            conversation.completed_at = func.now()
        
        await db.commit()
        
        logger.info(f"Обновлен статус разговора {conversation_id}: {status}")
        return True
        
    except Exception as e:
        await db.rollback()
        logger.error(f"Ошибка обновления статуса разговора {conversation_id}: {str(e)}")
        return False


async def get_conversation(conversation_id: int, db: AsyncSession) -> Optional[Conversation]:
    """Получает разговор по ID"""
    try:
        result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        return result.scalar_one_or_none()
        
    except Exception as e:
        logger.error(f"Ошибка получения разговора {conversation_id}: {str(e)}")
        return None