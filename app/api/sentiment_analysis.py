from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.responses import StandardResponse
from app.services.sentiment_analyzer import analyze_conversation_sentiment, format_sentiment_analysis_for_storage
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze-sentiment/{conversation_id}", response_model=StandardResponse)
async def analyze_conversation_sentiment_endpoint(
    conversation_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Запустить анализ тональности разговора
    Анализирует триггер-фразы, реакции сотрудника и качество взаимодействия
    """
    try:
        # Проверяем существование разговора
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Проверяем наличие результатов транскрибации
        if not conversation.whisperx_result:
            return StandardResponse(
                success=False,
                error="Результаты транскрибации не найдены. Сначала выполните транскрибацию через /api/transcribe/{id}"
            )
        
        # Проверяем корректность данных транскрибации
        whisperx_data = conversation.whisperx_result
        if not isinstance(whisperx_data, dict) or "result" not in whisperx_data:
            return StandardResponse(
                success=False,
                error="Некорректные данные транскрибации для анализа тональности"
            )
        
        # Проверяем, не выполняется ли уже анализ тональности
        if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
            existing_analysis = conversation.final_analysis
            if "sentiment_analysis" in existing_analysis:
                sentiment_data = existing_analysis["sentiment_analysis"]
                return StandardResponse(
                    success=True,
                    data={
                        "message": "Анализ тональности уже выполнен",
                        "conversation_id": conversation_id,
                        "analysis_available": True
                    },
                    metadata={
                        "overall_sentiment": sentiment_data.get("overall_sentiment", "unknown"),
                        "triggers_detected": len(sentiment_data.get("detected_triggers", [])),
                        "critical_moments": len(sentiment_data.get("critical_moments", [])),
                        "interaction_quality": sentiment_data.get("metadata", {}).get("interaction_quality", "unknown"),
                        "analyzed_at": sentiment_data.get("metadata", {}).get("analyzed_at")
                    }
                )
        
        # Запускаем фоновую задачу анализа тональности
        background_tasks.add_task(
            _execute_sentiment_analysis,
            conversation_id,
            whisperx_data,
            conversation.final_analysis
        )
        
        logger.info(f"Запущен анализ тональности для разговора {conversation_id}")
        
        return StandardResponse(
            success=True,
            data={
                "message": "Анализ тональности запущен",
                "conversation_id": conversation_id,
                "status": "analyzing_sentiment"
            },
            metadata={
                "estimated_duration": "3-7 минут",
                "analysis_includes": [
                    "trigger_phrase_detection", 
                    "employee_reaction_analysis", 
                    "sentiment_assessment", 
                    "training_recommendations"
                ],
                "check_status_url": f"/api/status/{conversation_id}"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка запуска анализа тональности для разговора {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка запуска анализа тональности: {str(e)}"
        )


async def _execute_sentiment_analysis(conversation_id: int, whisperx_data: dict, existing_analysis: dict = None):
    """
    Выполняет анализ тональности в фоновом режиме
    """
    try:
        logger.info(f"Начало анализа тональности для разговора {conversation_id}")
        
        # Выполняем анализ тональности
        analysis_result, error = await analyze_conversation_sentiment(whisperx_data, existing_analysis)
        
        if error or not analysis_result:
            logger.error(f"Ошибка анализа тональности для разговора {conversation_id}: {error}")
            await _update_conversation_with_sentiment_error(conversation_id, error or "Неизвестная ошибка анализа")
            return
        
        # Форматируем результат для сохранения
        formatted_analysis = await format_sentiment_analysis_for_storage(analysis_result)
        
        # Сохраняем результат в базе данных
        await _save_sentiment_analysis_results(conversation_id, formatted_analysis)
        
        logger.info(f"Анализ тональности завершен для разговора {conversation_id}: найдено {len(analysis_result.detected_triggers)} триггеров")
        
    except Exception as e:
        logger.error(f"Критическая ошибка в анализе тональности для разговора {conversation_id}: {str(e)}")
        await _update_conversation_with_sentiment_error(conversation_id, f"Критическая ошибка: {str(e)}")


async def _save_sentiment_analysis_results(conversation_id: int, analysis_data: dict):
    """Сохраняет результаты анализа тональности в базе данных"""
    try:
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            conversation = await db.get(Conversation, conversation_id)
            if not conversation:
                logger.error(f"Разговор {conversation_id} не найден при сохранении анализа тональности")
                return
            
            # Обновляем или создаем final_analysis
            if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
                # Добавляем анализ тональности к существующему анализу
                existing_analysis = conversation.final_analysis.copy()
                existing_analysis.update(analysis_data)
                conversation.final_analysis = existing_analysis
            else:
                # Создаем новый анализ с тональностью
                conversation.final_analysis = analysis_data
            
            await db.commit()
            
        logger.info(f"Результаты анализа тональности сохранены для разговора {conversation_id}")
        
    except Exception as e:
        logger.error(f"Ошибка сохранения результатов анализа тональности {conversation_id}: {str(e)}")


async def _update_conversation_with_sentiment_error(conversation_id: int, error_message: str):
    """Обновляет разговор с информацией об ошибке анализа тональности"""
    try:
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            conversation = await db.get(Conversation, conversation_id)
            if conversation:
                # Добавляем информацию об ошибке
                error_data = {
                    "sentiment_analysis_error": {
                        "error": error_message,
                        "timestamp": conversation.created_at.isoformat() if conversation.created_at else None,
                        "step": "sentiment_analysis"
                    }
                }
                
                if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
                    existing_analysis = conversation.final_analysis.copy()
                    existing_analysis.update(error_data)
                    conversation.final_analysis = existing_analysis
                else:
                    conversation.final_analysis = error_data
                
                await db.commit()
                
        logger.info(f"Ошибка анализа тональности сохранена для разговора {conversation_id}")
        
    except Exception as e:
        logger.error(f"Ошибка сохранения ошибки анализа тональности {conversation_id}: {str(e)}")


@router.get("/analyze-sentiment/{conversation_id}/status", response_model=StandardResponse)
async def get_sentiment_analysis_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получить статус анализа тональности для разговора
    """
    try:
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Проверяем наличие анализа тональности
        if not conversation.final_analysis or not isinstance(conversation.final_analysis, dict):
            return StandardResponse(
                success=True,
                data={
                    "status": "not_started",
                    "has_sentiment_analysis": False,
                    "message": "Анализ тональности не выполнялся"
                }
            )
        
        analysis_data = conversation.final_analysis
        
        # Проверяем на ошибку
        if "sentiment_analysis_error" in analysis_data:
            error_info = analysis_data["sentiment_analysis_error"]
            return StandardResponse(
                success=False,
                data={
                    "status": "error",
                    "has_sentiment_analysis": False
                },
                error=error_info.get("error", "Неизвестная ошибка анализа тональности")
            )
        
        # Проверяем наличие результатов анализа тональности
        if "sentiment_analysis" in analysis_data:
            sentiment_analysis = analysis_data["sentiment_analysis"]
            
            return StandardResponse(
                success=True,
                data={
                    "status": "completed",
                    "has_sentiment_analysis": True,
                    "analysis_summary": {
                        "overall_sentiment": sentiment_analysis.get("overall_sentiment", "unknown"),
                        "employee_sentiment": sentiment_analysis.get("employee_sentiment", "unknown"),
                        "client_sentiment": sentiment_analysis.get("client_sentiment", "unknown"),
                        "triggers_detected": len(sentiment_analysis.get("detected_triggers", [])),
                        "critical_moments_count": len(sentiment_analysis.get("critical_moments", [])),
                        "escalation_points_count": len(sentiment_analysis.get("escalation_points", [])),
                        "interaction_quality": sentiment_analysis.get("metadata", {}).get("interaction_quality", "unknown"),
                        "requires_attention": sentiment_analysis.get("metadata", {}).get("requires_attention", False),
                        "analyzed_at": sentiment_analysis.get("metadata", {}).get("analyzed_at")
                    },
                    "trigger_summary": sentiment_analysis.get("trigger_summary", {}),
                    "recommendations_count": len(sentiment_analysis.get("recommendations", [])),
                    "training_suggestions_count": len(sentiment_analysis.get("training_suggestions", []))
                }
            )
        
        # Анализ тональности не найден
        return StandardResponse(
            success=True,
            data={
                "status": "not_available",
                "has_sentiment_analysis": False,
                "message": "Результаты анализа тональности недоступны"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения статуса анализа тональности {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка получения статуса: {str(e)}"
        )


@router.get("/triggers", response_model=StandardResponse)
async def get_trigger_phrases(
    trigger_type: str = None,
    active_only: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """
    Получить список триггер-фраз
    """
    try:
        from app.services.trigger_phrase_service import trigger_service
        from app.models.trigger_phrase import TriggerType
        
        # Фильтр по типу триггера
        trigger_types = None
        if trigger_type:
            try:
                trigger_types = [TriggerType(trigger_type)]
            except ValueError:
                return StandardResponse(
                    success=False,
                    error=f"Неизвестный тип триггера: {trigger_type}"
                )
        
        # Получаем триггеры
        if active_only:
            triggers = await trigger_service.get_active_triggers(trigger_types)
        else:
            # Для неактивных триггеров нужен отдельный метод
            triggers = await trigger_service.get_active_triggers(trigger_types)
        
        # Форматируем ответ
        trigger_data = []
        for trigger in triggers:
            trigger_data.append({
                "id": trigger.id,
                "phrase": trigger.phrase,
                "type": trigger.trigger_type.value,
                "severity": trigger.severity.value,
                "description": trigger.description,
                "detection_count": trigger.detection_count,
                "last_detected": trigger.last_detected.isoformat() if trigger.last_detected else None
            })
        
        return StandardResponse(
            success=True,
            data=trigger_data,
            metadata={
                "total_triggers": len(trigger_data),
                "filter_applied": f"type={trigger_type}" if trigger_type else "none",
                "active_only": active_only
            }
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения списка триггеров: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка получения триггеров: {str(e)}"
        )