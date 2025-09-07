from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.responses import StandardResponse
from app.services.webhook_service import webhook_service
from pydantic import BaseModel, HttpUrl
from typing import Optional
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


class WebhookTestRequest(BaseModel):
    """Запрос на тестирование webhook"""
    webhook_url: HttpUrl


class ProcessCompleteRequest(BaseModel):
    """Запрос на отправку уведомления о завершении обработки"""
    webhook_url: Optional[HttpUrl] = None
    include_full_results: bool = True


@router.post("/process-complete/{conversation_id}", response_model=StandardResponse)
async def trigger_process_complete_webhook(
    conversation_id: int,
    request: ProcessCompleteRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Отправляет webhook уведомление о завершении обработки разговора
    """
    try:
        # Получаем данные разговора
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Определяем webhook URL
        webhook_url = None
        if request.webhook_url:
            webhook_url = str(request.webhook_url)
        elif conversation.webhook_url:
            webhook_url = conversation.webhook_url
        else:
            return StandardResponse(
                success=False,
                error="Webhook URL не указан ни в запросе, ни в данных разговора"
            )
        
        # Проверяем статус разговора
        if conversation.status != "completed":
            return StandardResponse(
                success=False,
                error=f"Разговор не завершен (текущий статус: {conversation.status})"
            )
        
        # Проверяем наличие результатов анализа
        if not conversation.final_analysis:
            return StandardResponse(
                success=False,
                error="Результаты анализа недоступны"
            )
        
        # Подготавливаем данные для webhook
        conversation_data = {
            "id": conversation.id,
            "audio_url": conversation.audio_url,
            "status": conversation.status,
            "duration_seconds": conversation.duration_seconds,
            "transcription_text": conversation.transcription_text,
            "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
            "completed_at": conversation.completed_at.isoformat() if conversation.completed_at else None
        }
        
        analysis_results = conversation.final_analysis
        
        # Запускаем отправку webhook в фоне
        background_tasks.add_task(
            _send_completion_webhook,
            conversation_id,
            webhook_url,
            conversation_data,
            analysis_results
        )
        
        # Обновляем флаг отправки webhook
        conversation.webhook_sent = True
        await db.commit()
        
        logger.info(f"Запущена отправка webhook для разговора {conversation_id}")
        
        return StandardResponse(
            success=True,
            data={
                "message": "Webhook отправляется",
                "conversation_id": conversation_id,
                "webhook_url": webhook_url,
                "status": "webhook_sending"
            },
            metadata={
                "estimated_delivery_time": "30 секунд",
                "max_retries": 3,
                "includes_full_results": request.include_full_results
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка запуска webhook для разговора {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка запуска webhook: {str(e)}"
        )


async def _send_completion_webhook(
    conversation_id: int,
    webhook_url: str,
    conversation_data: dict,
    analysis_results: dict
):
    """Отправляет webhook о завершении обработки в фоновом режиме"""
    
    try:
        success = await webhook_service.send_completion_webhook(
            conversation_id, webhook_url, conversation_data, analysis_results
        )
        
        # Обновляем статус отправки в БД
        await _update_webhook_status(conversation_id, success)
        
        if success:
            logger.info(f"Webhook успешно отправлен для разговора {conversation_id}")
        else:
            logger.error(f"Не удалось отправить webhook для разговора {conversation_id}")
            
    except Exception as e:
        logger.error(f"Критическая ошибка отправки webhook для разговора {conversation_id}: {str(e)}")
        await _update_webhook_status(conversation_id, False)


async def _update_webhook_status(conversation_id: int, success: bool):
    """Обновляет статус отправки webhook в базе данных"""
    try:
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            conversation = await db.get(Conversation, conversation_id)
            if conversation:
                conversation.webhook_sent = success
                # Можно добавить timestamp последней отправки
                await db.commit()
                
    except Exception as e:
        logger.error(f"Ошибка обновления статуса webhook {conversation_id}: {str(e)}")


@router.post("/test-webhook", response_model=StandardResponse)
async def test_webhook_endpoint(request: WebhookTestRequest):
    """
    Тестирует доступность webhook endpoint
    """
    try:
        webhook_url = str(request.webhook_url)
        
        logger.info(f"Тестирование webhook: {webhook_url}")
        
        # Отправляем тестовый webhook
        test_result = await webhook_service.send_test_webhook(webhook_url)
        
        if test_result.get("success"):
            return StandardResponse(
                success=True,
                data={
                    "message": "Webhook endpoint доступен и отвечает",
                    "webhook_url": webhook_url,
                    "test_result": test_result
                }
            )
        else:
            return StandardResponse(
                success=False,
                data={
                    "webhook_url": webhook_url,
                    "test_result": test_result
                },
                error=f"Webhook endpoint недоступен: {test_result.get('error', 'Unknown error')}"
            )
        
    except Exception as e:
        logger.error(f"Ошибка тестирования webhook: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка тестирования webhook: {str(e)}"
        )


@router.get("/webhook-status/{conversation_id}", response_model=StandardResponse)
async def get_webhook_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает статус отправки webhook для разговора
    """
    try:
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        webhook_status = {
            "conversation_id": conversation_id,
            "webhook_configured": bool(conversation.webhook_url),
            "webhook_url": conversation.webhook_url,
            "webhook_sent": conversation.webhook_sent or False,
            "processing_completed": conversation.status == "completed",
            "can_send_webhook": (
                conversation.status == "completed" and 
                bool(conversation.webhook_url or conversation.final_analysis)
            )
        }
        
        return StandardResponse(
            success=True,
            data=webhook_status
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения статуса webhook {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка получения статуса webhook: {str(e)}"
        )


@router.post("/auto-webhook/{conversation_id}", response_model=StandardResponse)
async def setup_auto_webhook(
    conversation_id: int,
    request: WebhookTestRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Настраивает автоматическую отправку webhook по завершении обработки
    """
    try:
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        webhook_url = str(request.webhook_url)
        
        # Тестируем webhook перед настройкой
        test_result = await webhook_service.send_test_webhook(webhook_url)
        
        if not test_result.get("success"):
            return StandardResponse(
                success=False,
                error=f"Webhook endpoint недоступен: {test_result.get('error')}",
                data={"test_result": test_result}
            )
        
        # Сохраняем webhook URL
        conversation.webhook_url = webhook_url
        await db.commit()
        
        logger.info(f"Настроен автоматический webhook для разговора {conversation_id}")
        
        # Если обработка уже завершена, отправляем webhook сразу
        if conversation.status == "completed" and conversation.final_analysis:
            return await trigger_process_complete_webhook(
                conversation_id,
                ProcessCompleteRequest(webhook_url=request.webhook_url),
                BackgroundTasks(),
                db
            )
        
        return StandardResponse(
            success=True,
            data={
                "message": "Автоматический webhook настроен",
                "conversation_id": conversation_id,
                "webhook_url": webhook_url,
                "will_trigger_on_completion": True
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка настройки автоматического webhook {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка настройки webhook: {str(e)}"
        )