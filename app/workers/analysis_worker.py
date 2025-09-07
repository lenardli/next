import asyncio
import json
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.services.conversation_service import get_conversation, update_conversation_status
from app.services.dialog_analyzer import analyze_dialog_structure, generate_conversation_summary
from app.services.webhook_service import webhook_service
from app.models.conversation import Conversation
import logging

logger = logging.getLogger(__name__)


async def process_dialog_analysis(conversation_id: int) -> bool:
    """
    Обрабатывает анализ диалога для указанного разговора
    
    Returns:
        bool: True если анализ прошел успешно
    """
    async with AsyncSessionLocal() as db:
        try:
            logger.info(f"Начинаем анализ диалога для разговора {conversation_id}")
            
            # Получаем данные разговора
            conversation = await get_conversation(conversation_id, db)
            if not conversation:
                logger.error(f"Разговор {conversation_id} не найден")
                return False
            
            # Проверяем, что есть результат транскрибации
            if not conversation.whisperx_result:
                logger.error(f"Результат транскрибации не найден для разговора {conversation_id}")
                await update_conversation_status(conversation_id, "error", db)
                return False
            
            # Проверяем статус
            if conversation.status not in ["analyzing", "transcribing"]:
                logger.warning(f"Разговор {conversation_id} в неподходящем статусе: {conversation.status}")
                # Продолжаем анализ, но логируем предупреждение
            
            # Обновляем статус на "analyzing"
            await update_conversation_status(conversation_id, "analyzing", db)
            
            # Выполняем анализ диалога
            analysis_result, error = await analyze_dialog_structure(conversation.whisperx_result)
            
            if error:
                logger.error(f"Ошибка анализа диалога для разговора {conversation_id}: {error}")
                # Сохраняем ошибку в БД
                conversation.final_analysis = {"error": error, "step": "dialog_analysis"}
                await db.commit()
                await update_conversation_status(conversation_id, "error", db)
                return False
            
            # Генерируем дополнительное саммари
            summary_text, summary_error = await generate_conversation_summary(conversation.whisperx_result)
            if summary_error:
                logger.warning(f"Не удалось создать саммари для разговора {conversation_id}: {summary_error}")
                summary_text = "Краткое саммари недоступно"
            
            # Сохраняем результаты анализа в БД
            await save_analysis_results(conversation_id, analysis_result, summary_text, db)
            
            # Обновляем статус на "completed"
            await update_conversation_status(conversation_id, "completed", db)
            
            # Отправляем webhook если настроен
            await send_completion_webhook_if_configured(conversation_id, db)
            
            logger.info(f"Анализ диалога завершен для разговора {conversation_id}")
            return True
            
        except Exception as e:
            logger.error(f"Неожиданная ошибка при анализе диалога {conversation_id}: {str(e)}")
            await update_conversation_status(conversation_id, "error", db)
            return False


async def save_analysis_results(
    conversation_id: int, 
    analysis_result, 
    summary_text: str,
    db: AsyncSession
) -> None:
    """Сохраняет результаты анализа в БД"""
    try:
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            raise ValueError(f"Разговор {conversation_id} не найден")
        
        # Подготавливаем данные для сохранения
        analysis_data = {
            "dialog_analysis": {
                "roles": [
                    {
                        "speaker_id": role.speaker_id,
                        "role": role.role,
                        "confidence": role.confidence,
                        "reasoning": role.reasoning
                    }
                    for role in analysis_result.roles
                ],
                "summary": {
                    "brief_summary": analysis_result.summary.brief_summary,
                    "key_topics": analysis_result.summary.key_topics,
                    "client_request": analysis_result.summary.client_request,
                    "operator_response": analysis_result.summary.operator_response,
                    "resolution_status": analysis_result.summary.resolution_status
                },
                "structured_dialog": analysis_result.structured_dialog,
                "metadata": analysis_result.analysis_metadata
            },
            "additional_summary": summary_text,
            "analysis_version": "1.0",
            "analysis_timestamp": conversation.created_at.isoformat() if conversation.created_at else None
        }
        
        # Обновляем записи в БД
        conversation.summary_text = summary_text
        conversation.final_analysis = analysis_data
        
        await db.commit()
        logger.info(f"Результаты анализа сохранены для разговора {conversation_id}")
        
    except Exception as e:
        await db.rollback()
        logger.error(f"Ошибка сохранения результатов анализа {conversation_id}: {str(e)}")
        raise


class AnalysisWorker:
    """Класс для управления фоновым анализом диалогов"""
    
    def __init__(self):
        self._running_tasks = {}
    
    async def start_analysis_task(self, conversation_id: int) -> bool:
        """Запускает задачу анализа в фоне"""
        if conversation_id in self._running_tasks:
            logger.warning(f"Анализ для разговора {conversation_id} уже выполняется")
            return False
        
        try:
            # Создаем и запускаем задачу
            task = asyncio.create_task(
                self._analysis_task_wrapper(conversation_id)
            )
            self._running_tasks[conversation_id] = task
            
            logger.info(f"Запущена задача анализа для разговора {conversation_id}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка запуска задачи анализа {conversation_id}: {str(e)}")
            return False
    
    async def _analysis_task_wrapper(self, conversation_id: int):
        """Обертка для задачи анализа с очисткой"""
        try:
            await process_dialog_analysis(conversation_id)
        finally:
            # Удаляем задачу из списка выполняющихся
            if conversation_id in self._running_tasks:
                del self._running_tasks[conversation_id]
    
    def is_analysis_running(self, conversation_id: int) -> bool:
        """Проверяет, выполняется ли анализ для разговора"""
        return conversation_id in self._running_tasks
    
    async def get_analysis_status(self, conversation_id: int) -> Optional[str]:
        """Получает статус анализа"""
        if conversation_id in self._running_tasks:
            task = self._running_tasks[conversation_id]
            if task.done():
                return "completed"
            else:
                return "running"
        return None


async def send_completion_webhook_if_configured(conversation_id: int, db: AsyncSession):
    """
    Отправляет webhook о завершении обработки если он настроен для разговора
    """
    try:
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            logger.error(f"Разговор {conversation_id} не найден для отправки webhook")
            return
        
        # Проверяем, настроен ли webhook URL
        if not conversation.webhook_url:
            logger.debug(f"Webhook URL не настроен для разговора {conversation_id}, пропускаем отправку")
            return
        
        # Проверяем, не был ли уже отправлен webhook
        if conversation.webhook_sent:
            logger.debug(f"Webhook уже был отправлен для разговора {conversation_id}, пропускаем")
            return
        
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
        
        analysis_results = conversation.final_analysis or {}
        
        # Отправляем webhook в фоне
        logger.info(f"Отправляем webhook для завершенного разговора {conversation_id}")
        success = await webhook_service.send_completion_webhook(
            conversation_id,
            conversation.webhook_url,
            conversation_data,
            analysis_results
        )
        
        # Обновляем статус отправки webhook
        conversation.webhook_sent = success
        await db.commit()
        
        if success:
            logger.info(f"Webhook успешно отправлен для разговора {conversation_id}")
        else:
            logger.error(f"Не удалось отправить webhook для разговора {conversation_id}")
            
    except Exception as e:
        logger.error(f"Ошибка отправки webhook для разговора {conversation_id}: {str(e)}")


# Глобальный экземпляр worker'а
analysis_worker = AnalysisWorker()