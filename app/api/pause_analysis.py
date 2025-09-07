from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.responses import StandardResponse
from app.services.pause_analyzer import analyze_conversation_pauses, format_pause_analysis_for_storage
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze-pauses/{conversation_id}", response_model=StandardResponse)
async def analyze_conversation_pauses_endpoint(
    conversation_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Запустить анализ пауз в разговоре
    Анализирует длинные паузы, Hold режимы и динамику разговора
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
        
        # Проверяем, что есть временные метки
        whisperx_data = conversation.whisperx_result
        if not isinstance(whisperx_data, dict) or "result" not in whisperx_data:
            return StandardResponse(
                success=False,
                error="Некорректные данные транскрибации для анализа пауз"
            )
        
        # Проверяем, не выполняется ли уже анализ пауз
        if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
            existing_analysis = conversation.final_analysis
            if "pause_analysis" in existing_analysis:
                return StandardResponse(
                    success=True,
                    data={
                        "message": "Анализ пауз уже выполнен",
                        "conversation_id": conversation_id,
                        "analysis_available": True
                    },
                    metadata={
                        "pause_count": existing_analysis["pause_analysis"].get("total_pauses", 0),
                        "long_pauses": len(existing_analysis["pause_analysis"].get("long_pauses", [])),
                        "hold_periods": len(existing_analysis["pause_analysis"].get("hold_periods", [])),
                        "analyzed_at": existing_analysis["pause_analysis"].get("metadata", {}).get("analyzed_at")
                    }
                )
        
        # Запускаем фоновую задачу анализа пауз
        background_tasks.add_task(
            _execute_pause_analysis,
            conversation_id,
            whisperx_data
        )
        
        logger.info(f"Запущен анализ пауз для разговора {conversation_id}")
        
        return StandardResponse(
            success=True,
            data={
                "message": "Анализ пауз запущен",
                "conversation_id": conversation_id,
                "status": "analyzing_pauses"
            },
            metadata={
                "estimated_duration": "2-5 минут",
                "analysis_includes": ["long_pauses", "hold_periods", "conversation_flow", "recommendations"],
                "check_status_url": f"/api/status/{conversation_id}"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка запуска анализа пауз для разговора {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка запуска анализа пауз: {str(e)}"
        )


async def _execute_pause_analysis(conversation_id: int, whisperx_data: dict):
    """
    Выполняет анализ пауз в фоновом режиме
    """
    try:
        logger.info(f"Начало анализа пауз для разговора {conversation_id}")
        
        # Выполняем анализ пауз
        analysis_result, error = await analyze_conversation_pauses(whisperx_data)
        
        if error or not analysis_result:
            logger.error(f"Ошибка анализа пауз для разговора {conversation_id}: {error}")
            await _update_conversation_with_pause_error(conversation_id, error or "Неизвестная ошибка анализа")
            return
        
        # Форматируем результат для сохранения
        formatted_analysis = await format_pause_analysis_for_storage(analysis_result)
        
        # Сохраняем результат в базе данных
        await _save_pause_analysis_results(conversation_id, formatted_analysis)
        
        logger.info(f"Анализ пауз завершен для разговора {conversation_id}: найдено {analysis_result.total_pauses} пауз")
        
    except Exception as e:
        logger.error(f"Критическая ошибка в анализе пауз для разговора {conversation_id}: {str(e)}")
        await _update_conversation_with_pause_error(conversation_id, f"Критическая ошибка: {str(e)}")


async def _save_pause_analysis_results(conversation_id: int, analysis_data: dict):
    """Сохраняет результаты анализа пауз в базе данных"""
    try:
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            conversation = await db.get(Conversation, conversation_id)
            if not conversation:
                logger.error(f"Разговор {conversation_id} не найден при сохранении анализа пауз")
                return
            
            # Обновляем или создаем final_analysis
            if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
                # Добавляем анализ пауз к существующему анализу
                existing_analysis = conversation.final_analysis.copy()
                existing_analysis.update(analysis_data)
                conversation.final_analysis = existing_analysis
            else:
                # Создаем новый анализ с паузами
                conversation.final_analysis = analysis_data
            
            await db.commit()
            
        logger.info(f"Результаты анализа пауз сохранены для разговора {conversation_id}")
        
    except Exception as e:
        logger.error(f"Ошибка сохранения результатов анализа пауз {conversation_id}: {str(e)}")


async def _update_conversation_with_pause_error(conversation_id: int, error_message: str):
    """Обновляет разговор с информацией об ошибке анализа пауз"""
    try:
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            conversation = await db.get(Conversation, conversation_id)
            if conversation:
                # Добавляем информацию об ошибке
                error_data = {
                    "pause_analysis_error": {
                        "error": error_message,
                        "timestamp": conversation.created_at.isoformat() if conversation.created_at else None,
                        "step": "pause_analysis"
                    }
                }
                
                if conversation.final_analysis and isinstance(conversation.final_analysis, dict):
                    existing_analysis = conversation.final_analysis.copy()
                    existing_analysis.update(error_data)
                    conversation.final_analysis = existing_analysis
                else:
                    conversation.final_analysis = error_data
                
                await db.commit()
                
        logger.info(f"Ошибка анализа пауз сохранена для разговора {conversation_id}")
        
    except Exception as e:
        logger.error(f"Ошибка сохранения ошибки анализа пауз {conversation_id}: {str(e)}")


@router.get("/analyze-pauses/{conversation_id}/status", response_model=StandardResponse)
async def get_pause_analysis_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получить статус анализа пауз для разговора
    """
    try:
        conversation = await db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Разговор не найден")
        
        # Проверяем наличие анализа пауз
        if not conversation.final_analysis or not isinstance(conversation.final_analysis, dict):
            return StandardResponse(
                success=True,
                data={
                    "status": "not_started",
                    "has_pause_analysis": False,
                    "message": "Анализ пауз не выполнялся"
                }
            )
        
        analysis_data = conversation.final_analysis
        
        # Проверяем на ошибку
        if "pause_analysis_error" in analysis_data:
            error_info = analysis_data["pause_analysis_error"]
            return StandardResponse(
                success=False,
                data={
                    "status": "error",
                    "has_pause_analysis": False
                },
                error=error_info.get("error", "Неизвестная ошибка анализа пауз")
            )
        
        # Проверяем наличие результатов анализа пауз
        if "pause_analysis" in analysis_data:
            pause_analysis = analysis_data["pause_analysis"]
            return StandardResponse(
                success=True,
                data={
                    "status": "completed",
                    "has_pause_analysis": True,
                    "analysis_summary": {
                        "total_pauses": pause_analysis.get("total_pauses", 0),
                        "long_pauses_count": len(pause_analysis.get("long_pauses", [])),
                        "hold_periods_count": len(pause_analysis.get("hold_periods", [])),
                        "silence_periods_count": len(pause_analysis.get("silence_periods", [])),
                        "overall_quality": pause_analysis.get("metadata", {}).get("overall_quality", "unknown"),
                        "analyzed_at": pause_analysis.get("metadata", {}).get("analyzed_at")
                    }
                }
            )
        
        # Анализ пауз не найден
        return StandardResponse(
            success=True,
            data={
                "status": "not_available",
                "has_pause_analysis": False,
                "message": "Результаты анализа пауз недоступны"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения статуса анализа пауз {conversation_id}: {str(e)}")
        return StandardResponse(
            success=False,
            error=f"Ошибка получения статуса: {str(e)}"
        )