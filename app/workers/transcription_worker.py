import asyncio
import json
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.services.conversation_service import get_conversation, update_conversation_status
from app.services.whisperx_service import transcribe_audio, format_transcription_with_timestamps, analyze_speakers
from app.models.conversation import Conversation
import logging

logger = logging.getLogger(__name__)


async def process_transcription(conversation_id: int) -> bool:
    """
    Обрабатывает транскрибацию для указанного разговора
    
    Returns:
        bool: True если обработка прошла успешно
    """
    async with AsyncSessionLocal() as db:
        try:
            logger.info(f"Начинаем транскрибацию для разговора {conversation_id}")
            
            # Получаем данные разговора
            conversation = await get_conversation(conversation_id, db)
            if not conversation:
                logger.error(f"Разговор {conversation_id} не найден")
                return False
            
            # Проверяем, что файл существует
            if not conversation.local_file_path:
                logger.error(f"Локальный файл не найден для разговора {conversation_id}")
                await update_conversation_status(conversation_id, "error", db)
                return False
            
            # Обновляем статус на "transcribing"
            await update_conversation_status(conversation_id, "transcribing", db)
            
            # Выполняем транскрибацию
            whisperx_response, error = await transcribe_audio(
                conversation.audio_url, 
                conversation.local_file_path
            )
            
            if error:
                logger.error(f"Ошибка транскрибации для разговора {conversation_id}: {error}")
                # Сохраняем ошибку в БД
                conversation.final_analysis = {"error": error}
                await db.commit()
                await update_conversation_status(conversation_id, "error", db)
                return False
            
            # Сохраняем результаты в БД
            await save_transcription_results(conversation_id, whisperx_response, db)
            
            # Обновляем статус на "analyzing" (готов для следующего этапа)
            await update_conversation_status(conversation_id, "analyzing", db)
            
            logger.info(f"Транскрибация завершена для разговора {conversation_id}")
            return True
            
        except Exception as e:
            logger.error(f"Неожиданная ошибка при обработке транскрибации {conversation_id}: {str(e)}")
            await update_conversation_status(conversation_id, "error", db)
            return False


async def save_transcription_results(
    conversation_id: int, 
    whisperx_response, 
    db: AsyncSession
) -> None:
    """Сохраняет результаты транскрибации в БД"""
    try:
        conversation = await get_conversation(conversation_id, db)
        if not conversation:
            raise ValueError(f"Разговор {conversation_id} не найден")
        
        # Форматируем текст с временными метками
        formatted_text = format_transcription_with_timestamps(whisperx_response.result)
        
        # Анализируем спикеров
        speaker_analysis = analyze_speakers(whisperx_response.result)
        
        # Подготавливаем данные для сохранения
        whisperx_result_json = {
            "text": whisperx_response.text,
            "duration": whisperx_response.duration,
            "result": [
                {
                    "speaker": seg.speaker,
                    "text": seg.text,
                    "start": seg.start,
                    "end": seg.end
                }
                for seg in whisperx_response.result
            ],
            "speaker_analysis": speaker_analysis
        }
        
        # Обновляем запись в БД
        conversation.transcription_text = formatted_text
        conversation.duration_seconds = whisperx_response.duration
        conversation.whisperx_result = whisperx_result_json
        
        await db.commit()
        logger.info(f"Результаты транскрибации сохранены для разговора {conversation_id}")
        
    except Exception as e:
        await db.rollback()
        logger.error(f"Ошибка сохранения результатов транскрибации {conversation_id}: {str(e)}")
        raise


class TranscriptionWorker:
    """Класс для управления фоновой обработкой транскрибации"""
    
    def __init__(self):
        self._running_tasks = {}
    
    async def start_transcription_task(self, conversation_id: int) -> bool:
        """Запускает задачу транскрибации в фоне"""
        if conversation_id in self._running_tasks:
            logger.warning(f"Транскрибация для разговора {conversation_id} уже выполняется")
            return False
        
        try:
            # Создаем и запускаем задачу
            task = asyncio.create_task(
                self._transcription_task_wrapper(conversation_id)
            )
            self._running_tasks[conversation_id] = task
            
            logger.info(f"Запущена задача транскрибации для разговора {conversation_id}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка запуска задачи транскрибации {conversation_id}: {str(e)}")
            return False
    
    async def _transcription_task_wrapper(self, conversation_id: int):
        """Обертка для задачи транскрибации с очисткой"""
        try:
            await process_transcription(conversation_id)
        finally:
            # Удаляем задачу из списка выполняющихся
            if conversation_id in self._running_tasks:
                del self._running_tasks[conversation_id]
    
    def is_transcription_running(self, conversation_id: int) -> bool:
        """Проверяет, выполняется ли транскрибация для разговора"""
        return conversation_id in self._running_tasks
    
    async def get_transcription_status(self, conversation_id: int) -> Optional[str]:
        """Получает статус транскрибации"""
        if conversation_id in self._running_tasks:
            task = self._running_tasks[conversation_id]
            if task.done():
                return "completed"
            else:
                return "running"
        return None


# Глобальный экземпляр worker'а
transcription_worker = TranscriptionWorker()