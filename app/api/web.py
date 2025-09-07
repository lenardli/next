from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.responses import StandardResponse
from typing import Optional
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

# Initialize templates
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def web_interface(request: Request):
    """
    Главная страница веб-интерфейса NextContact
    """
    return templates.TemplateResponse("index.html", {
        "request": request,
        "title": "NextContact - Audio Analysis",
        "version": "1.0.0"
    })


@router.get("/conversation/{conversation_id}", response_class=HTMLResponse)
async def conversation_results(
    request: Request,
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Страница результатов анализа разговора
    """
    try:
        # Получаем данные разговора
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Подготавливаем данные для шаблона
        conversation_data = {
            "id": conversation.id,
            "audio_url": conversation.audio_url,
            "status": conversation.status,
            "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
            "completed_at": conversation.completed_at.isoformat() if conversation.completed_at else None,
            "duration_seconds": conversation.duration_seconds,
            "has_transcription": bool(conversation.transcription_text),
            "has_analysis": bool(conversation.final_analysis)
        }
        
        # Извлекаем результаты анализов
        analysis_results = {}
        if conversation.final_analysis:
            final_analysis = conversation.final_analysis
            
            # Анализ диалога
            if "dialog_analysis" in final_analysis:
                analysis_results["dialog"] = final_analysis["dialog_analysis"]
            
            # Анализ пауз
            if "pause_analysis" in final_analysis:
                analysis_results["pauses"] = final_analysis["pause_analysis"]
            
            # Анализ тональности
            if "sentiment_analysis" in final_analysis:
                analysis_results["sentiment"] = final_analysis["sentiment_analysis"]
        
        return templates.TemplateResponse("results.html", {
            "request": request,
            "conversation": conversation_data,
            "analysis": analysis_results,
            "transcription_text": conversation.transcription_text,
            "title": f"NextContact - Conversation #{conversation_id}"
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error loading conversation results {conversation_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/api/web/conversations", response_model=StandardResponse)
async def get_conversations_for_web(
    limit: int = 20,
    offset: int = 0,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    API для получения списка разговоров для веб-интерфейса
    """
    try:
        from sqlalchemy import select, desc, func
        
        # Строим запрос
        query = select(Conversation)
        
        if status:
            query = query.where(Conversation.status == status)
        
        # Добавляем пагинацию и сортировку
        query = query.order_by(desc(Conversation.created_at)).offset(offset).limit(limit)
        
        # Выполняем запрос
        result = await db.execute(query)
        conversations = result.scalars().all()
        
        # Получаем общее количество
        count_query = select(func.count(Conversation.id))
        if status:
            count_query = count_query.where(Conversation.status == status)
        
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Форматируем данные
        conversations_data = []
        for conv in conversations:
            # Определяем прогресс
            progress = 0.0
            if conv.local_file_path:
                progress = 0.25
            if conv.transcription_text:
                progress = 0.5
            if conv.final_analysis:
                progress = 1.0
            
            conversations_data.append({
                "id": conv.id,
                "audio_url": conv.audio_url,
                "status": conv.status,
                "progress": progress,
                "created_at": conv.created_at.isoformat() if conv.created_at else None,
                "completed_at": conv.completed_at.isoformat() if conv.completed_at else None,
                "duration_seconds": conv.duration_seconds,
                "has_transcription": bool(conv.transcription_text),
                "has_analysis": bool(conv.final_analysis)
            })
        
        return StandardResponse(
            success=True,
            data=conversations_data,
            metadata={
                "total": total,
                "limit": limit,
                "offset": offset,
                "has_more": offset + len(conversations_data) < total
            }
        )
        
    except Exception as e:
        logger.error(f"Error getting conversations for web: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Failed to load conversations: {str(e)}"
        )


@router.post("/api/web/upload-url", response_model=StandardResponse)
async def upload_audio_url_web(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Загрузка аудио по URL через веб-интерфейс
    """
    try:
        # Получаем данные из формы
        form_data = await request.form()
        audio_url = form_data.get("audio_url")
        
        if not audio_url:
            return StandardResponse(
                success=False,
                error="Audio URL is required"
            )
        
        # Используем существующий upload API
        from app.api.upload import upload_audio
        from app.schemas.audio import AudioUploadRequest
        
        upload_request = AudioUploadRequest(audio_url=audio_url)
        result = await upload_audio(upload_request, db)
        
        return result
        
    except Exception as e:
        logger.error(f"Error uploading audio via web: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Upload failed: {str(e)}"
        )


@router.get("/health-web", response_model=StandardResponse)
async def web_health_check():
    """
    Проверка работоспособности веб-интерфейса
    """
    return StandardResponse(
        success=True,
        data={
            "service": "NextContact Web Interface",
            "status": "operational",
            "features": [
                "audio_upload",
                "progress_tracking", 
                "results_display",
                "real_time_updates"
            ]
        }
    )