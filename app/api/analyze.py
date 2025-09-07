from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.analysis import AnalysisRequest, AnalysisResponse
from app.services.conversation_service import get_conversation
from app.workers.analysis_worker import analysis_worker
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/analyze/dialog/{conversation_id}", response_model=AnalysisResponse)
async def analyze_dialog(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Запускает анализ диалога для указанного разговора
    """
    try:
        logger.info(f"Запрос на анализ диалога для разговора {conversation_id}")
        
        # Проверяем, что разговор существует
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return AnalysisResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Проверяем статус разговора
        if conversation.status not in ["analyzing", "transcribing"]:
            return AnalysisResponse(
                success=False,
                error=f"Разговор в неподходящем статусе: {conversation.status}. Требуется статус 'analyzing' или 'transcribing'"
            )
        
        # Проверяем наличие результата транскрибации
        if not conversation.whisperx_result:
            return AnalysisResponse(
                success=False,
                error="Результат транскрибации не найден. Сначала выполните транскрибацию"
            )
        
        # Проверяем, не выполняется ли уже анализ
        if analysis_worker.is_analysis_running(conversation_id):
            return AnalysisResponse(
                success=False,
                error="Анализ уже выполняется"
            )
        
        # Запускаем анализ в фоне
        success = await analysis_worker.start_analysis_task(conversation_id)
        
        if not success:
            return AnalysisResponse(
                success=False,
                error="Не удалось запустить анализ"
            )
        
        logger.info(f"Анализ диалога запущен для разговора {conversation_id}")
        
        return AnalysisResponse(
            success=True,
            data={
                "conversation_id": conversation_id,
                "status": "analyzing",
                "message": "Анализ диалога запущен"
            }
        )
        
    except Exception as e:
        logger.error(f"Ошибка запуска анализа диалога для разговора {conversation_id}: {str(e)}")
        return AnalysisResponse(
            success=False,
            error=f"Внутренняя ошибка сервера: {str(e)}"
        )


@router.get("/api/analyze/status/{conversation_id}", response_model=AnalysisResponse)
async def get_analysis_status(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает статус анализа для указанного разговора
    """
    try:
        # Получаем данные разговора из БД
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return AnalysisResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Проверяем статус задачи в worker'е
        worker_status = await analysis_worker.get_analysis_status(conversation_id)
        
        # Формируем ответ
        status_data = {
            "conversation_id": conversation_id,
            "status": conversation.status,
            "has_transcription": conversation.transcription_text is not None,
            "has_analysis": conversation.final_analysis is not None,
            "summary": conversation.summary_text
        }
        
        if worker_status:
            status_data["worker_status"] = worker_status
        
        # Если есть результат анализа, добавляем дополнительную информацию
        if conversation.final_analysis:
            analysis_data = conversation.final_analysis
            dialog_analysis = analysis_data.get("dialog_analysis", {})
            
            status_data.update({
                "roles_identified": len(dialog_analysis.get("roles", [])),
                "resolution_status": dialog_analysis.get("summary", {}).get("resolution_status"),
                "key_topics": dialog_analysis.get("summary", {}).get("key_topics", [])
            })
        
        return AnalysisResponse(
            success=True,
            data=status_data
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения статуса анализа {conversation_id}: {str(e)}")
        return AnalysisResponse(
            success=False,
            error=f"Ошибка получения статуса: {str(e)}"
        )


@router.get("/api/analyze/result/{conversation_id}", response_model=AnalysisResponse)
async def get_analysis_result(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Получает полный результат анализа диалога
    """
    try:
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return AnalysisResponse(
                success=False,
                error="Разговор не найден"
            )
        
        if not conversation.final_analysis:
            return AnalysisResponse(
                success=False,
                error="Анализ не выполнен или не завершен"
            )
        
        result_data = {
            "conversation_id": conversation_id,
            "status": conversation.status,
            "summary": conversation.summary_text,
            "analysis": conversation.final_analysis,
            "transcription": conversation.transcription_text,
            "duration": conversation.duration_seconds
        }
        
        return AnalysisResponse(
            success=True,
            data=result_data
        )
        
    except Exception as e:
        logger.error(f"Ошибка получения результата анализа {conversation_id}: {str(e)}")
        return AnalysisResponse(
            success=False,
            error=f"Ошибка получения результата: {str(e)}"
        )


@router.post("/api/analyze/auto/{conversation_id}", response_model=AnalysisResponse)
async def auto_analyze_after_transcription(
    conversation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Автоматически запускает анализ после завершения транскрибации
    Используется для полного пайплайна: загрузка -> транскрибация -> анализ
    """
    try:
        logger.info(f"Автоматический анализ для разговора {conversation_id}")
        
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            return AnalysisResponse(
                success=False,
                error="Разговор не найден"
            )
        
        # Проверяем, что транскрибация завершена
        if conversation.status != "analyzing" or not conversation.whisperx_result:
            return AnalysisResponse(
                success=False,
                error="Транскрибация не завершена. Статус должен быть 'analyzing'"
            )
        
        # Запускаем анализ
        success = await analysis_worker.start_analysis_task(conversation_id)
        
        if not success:
            return AnalysisResponse(
                success=False,
                error="Не удалось запустить автоматический анализ"
            )
        
        return AnalysisResponse(
            success=True,
            data={
                "conversation_id": conversation_id,
                "message": "Автоматический анализ запущен",
                "status": "analyzing"
            }
        )
        
    except Exception as e:
        logger.error(f"Ошибка автоматического анализа {conversation_id}: {str(e)}")
        return AnalysisResponse(
            success=False,
            error=f"Ошибка автоматического анализа: {str(e)}"
        )