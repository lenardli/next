from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select, func, desc
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.responses import (
    ConversationListResponse, ConversationDetailResponse, 
    ConversationSummary, ConversationDetail, PaginationMetadata
)
from typing import Optional
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/conversations", response_model=ConversationListResponse)
async def get_conversations_list(
    page: int = Query(1, ge=1, description="Номер страницы"),
    size: int = Query(20, ge=1, le=100, description="Количество элементов на странице"),
    status: Optional[str] = Query(None, description="Фильтр по статусу"),
    db: AsyncSession = Depends(get_db)
):
    """
    Получить список разговоров с пагинацией и фильтрацией
    """
    try:
        # Строим базовый запрос
        query = select(Conversation)
        
        # Применяем фильтр по статусу если указан
        if status:
            query = query.where(Conversation.status == status)
        
        # Получаем общее количество записей
        count_query = select(func.count(Conversation.id))
        if status:
            count_query = count_query.where(Conversation.status == status)
        
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Применяем пагинацию и сортировку
        offset = (page - 1) * size
        query = query.order_by(desc(Conversation.created_at)).offset(offset).limit(size)
        
        # Выполняем запрос
        result = await db.execute(query)
        conversations = result.scalars().all()
        
        # Преобразуем в схему ответа
        conversation_summaries = []
        for conv in conversations:
            summary = ConversationSummary(
                id=conv.id,
                audio_url=conv.audio_url,
                status=conv.status,
                duration_seconds=conv.duration_seconds,
                created_at=conv.created_at,
                completed_at=conv.completed_at,
                has_transcription=bool(conv.transcription_text),
                has_analysis=bool(conv.final_analysis)
            )
            conversation_summaries.append(summary)
        
        # Создаем метаданные пагинации
        total_pages = (total + size - 1) // size  # Округляем вверх
        pagination = PaginationMetadata(
            total=total,
            page=page,
            size=size,
            pages=total_pages
        )
        
        logger.info(f"Получен список разговоров: страница {page}, {len(conversation_summaries)} элементов")
        
        return ConversationListResponse(
            success=True,
            data=conversation_summaries,
            metadata=pagination
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения списка разговоров: {str(e)}")
        return ConversationListResponse(
            success=False,
            data=[],
            error=f"Ошибка получения списка разговоров: {str(e)}",
            metadata=PaginationMetadata(total=0, page=page, size=size, pages=0)
        )


@router.get("/conversation/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation_detail(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получить детальную информацию о разговоре
    """
    try:
        # Получаем разговор из БД
        query = select(Conversation).where(Conversation.id == conversation_id)
        result = await db.execute(query)
        conversation = result.scalar_one_or_none()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Создаем детальный ответ
        detail = ConversationDetail(
            id=conversation.id,
            audio_url=conversation.audio_url,
            local_file_path=conversation.local_file_path,
            webhook_url=conversation.webhook_url,
            status=conversation.status,
            duration_seconds=conversation.duration_seconds,
            
            # Результаты обработки
            transcription_text=conversation.transcription_text,
            summary_text=_extract_summary_from_analysis(conversation.final_analysis),
            
            # Метаданные
            created_at=conversation.created_at,
            completed_at=conversation.completed_at,
            upload_timestamp=conversation.upload_timestamp,
            
            # Флаги готовности
            has_transcription=bool(conversation.transcription_text),
            has_analysis=bool(conversation.final_analysis),
            webhook_sent=conversation.webhook_sent or False
        )
        
        logger.info(f"Получена детальная информация о разговоре {conversation_id}")
        
        return ConversationDetailResponse(
            success=True,
            data=detail
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения деталей разговора {conversation_id}: {str(e)}")
        return ConversationDetailResponse(
            success=False,
            data=None,
            error=f"Ошибка получения деталей разговора: {str(e)}"
        )


def _extract_summary_from_analysis(final_analysis) -> Optional[str]:
    """
    Извлекает краткое резюме из результатов анализа
    """
    if not final_analysis or not isinstance(final_analysis, dict):
        return None
    
    # Ищем саммари в различных возможных ключах
    summary_keys = ["summary", "резюме", "краткое_содержание", "общий_анализ"]
    
    for key in summary_keys:
        if key in final_analysis:
            summary = final_analysis[key]
            if isinstance(summary, str) and summary.strip():
                return summary.strip()
    
    # Если прямого саммари нет, создаем краткое описание из доступных данных
    summary_parts = []
    
    if "роли" in final_analysis:
        roles = final_analysis["роли"]
        if isinstance(roles, dict):
            summary_parts.append(f"Участники: {', '.join(roles.keys())}")
    
    if "длительность" in final_analysis:
        duration = final_analysis["длительность"]
        summary_parts.append(f"Длительность: {duration}")
    
    if "тема" in final_analysis:
        topic = final_analysis["тема"]
        summary_parts.append(f"Тема: {topic}")
    
    return ". ".join(summary_parts) if summary_parts else None