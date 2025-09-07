import json
import asyncio
from typing import Optional, Dict, Any
import aiohttp
from datetime import datetime, timedelta
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)


class WebhookService:
    """Сервис для отправки webhook уведомлений"""
    
    def __init__(self):
        self.max_retries = 3
        self.retry_delays = [1, 5, 15]  # Seconds between retries
        self.timeout = 30  # Request timeout in seconds
    
    async def send_completion_webhook(
        self,
        conversation_id: int,
        webhook_url: str,
        conversation_data: Dict[str, Any],
        analysis_results: Dict[str, Any]
    ) -> bool:
        """
        Отправляет webhook о завершении анализа разговора
        
        Returns:
            bool: True если успешно отправлен
        """
        try:
            # Подготавливаем payload
            webhook_payload = self._prepare_completion_payload(
                conversation_id, conversation_data, analysis_results
            )
            
            # Логируем начало отправки
            await self._log_webhook_event(
                conversation_id, webhook_url, "webhook_started", webhook_payload
            )
            
            # Отправляем webhook с повторными попытками
            success = await self._send_with_retries(
                conversation_id, webhook_url, webhook_payload
            )
            
            if success:
                logger.info(f"Webhook успешно отправлен для разговора {conversation_id}")
                await self._log_webhook_event(
                    conversation_id, webhook_url, "webhook_success", webhook_payload
                )
            else:
                logger.error(f"Не удалось отправить webhook для разговора {conversation_id}")
                await self._log_webhook_event(
                    conversation_id, webhook_url, "webhook_failed", webhook_payload
                )
            
            return success
            
        except Exception as e:
            logger.error(f"Критическая ошибка отправки webhook {conversation_id}: {str(e)}")
            await self._log_webhook_event(
                conversation_id, webhook_url, "webhook_error", 
                {"error": str(e)}
            )
            return False
    
    def _prepare_completion_payload(
        self,
        conversation_id: int,
        conversation_data: Dict[str, Any],
        analysis_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Подготавливает payload для webhook завершения"""
        
        # Извлекаем основные результаты анализа
        summary = {
            "transcription_available": bool(conversation_data.get("transcription_text")),
            "analysis_available": bool(analysis_results),
            "total_duration_seconds": conversation_data.get("duration_seconds"),
            "processing_completed_at": datetime.utcnow().isoformat()
        }
        
        # Добавляем краткое резюме по каждому типу анализа
        analysis_summary = {}
        
        if "dialog_analysis" in analysis_results:
            dialog_analysis = analysis_results["dialog_analysis"]
            analysis_summary["dialog"] = {
                "available": True,
                "summary": dialog_analysis.get("summary", {}),
                "roles_identified": len(dialog_analysis.get("roles", []))
            }
        
        if "pause_analysis" in analysis_results:
            pause_analysis = analysis_results["pause_analysis"]
            analysis_summary["pauses"] = {
                "available": True,
                "total_pauses": pause_analysis.get("total_pauses", 0),
                "long_pauses_count": len(pause_analysis.get("long_pauses", [])),
                "hold_periods_count": len(pause_analysis.get("hold_periods", []))
            }
        
        if "sentiment_analysis" in analysis_results:
            sentiment_analysis = analysis_results["sentiment_analysis"]
            analysis_summary["sentiment"] = {
                "available": True,
                "overall_sentiment": sentiment_analysis.get("overall_sentiment"),
                "triggers_detected": len(sentiment_analysis.get("detected_triggers", [])),
                "critical_moments": len(sentiment_analysis.get("critical_moments", [])),
                "requires_attention": sentiment_analysis.get("metadata", {}).get("requires_attention", False)
            }
        
        # Формируем финальный payload
        payload = {
            "event_type": "conversation_completed",
            "timestamp": datetime.utcnow().isoformat(),
            "conversation": {
                "id": conversation_id,
                "audio_url": conversation_data.get("audio_url"),
                "status": conversation_data.get("status"),
                "created_at": conversation_data.get("created_at"),
                "completed_at": conversation_data.get("completed_at")
            },
            "processing_summary": summary,
            "analysis_results": analysis_summary,
            "api_endpoints": {
                "conversation_details": f"/api/conversation/{conversation_id}",
                "conversation_status": f"/api/status/{conversation_id}",
                "full_results_web": f"/conversation/{conversation_id}"
            },
            "service_info": {
                "service_name": "NextContact",
                "version": "1.0.0",
                "webhook_version": "1.0"
            }
        }
        
        # Добавляем полные результаты если запрошено (можно настроить)
        include_full_results = True  # Можно сделать настраиваемым
        if include_full_results:
            payload["full_analysis_results"] = analysis_results
            payload["transcription_text"] = conversation_data.get("transcription_text")
        
        return payload
    
    async def _send_with_retries(
        self,
        conversation_id: int,
        webhook_url: str,
        payload: Dict[str, Any]
    ) -> bool:
        """Отправляет webhook с повторными попытками"""
        
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Отправка webhook (попытка {attempt + 1}/{self.max_retries}) для разговора {conversation_id}")
                
                async with aiohttp.ClientSession() as session:
                    headers = {
                        "Content-Type": "application/json",
                        "User-Agent": "NextContact-Webhook/1.0",
                        "X-NextContact-Event": "conversation_completed",
                        "X-NextContact-Conversation-Id": str(conversation_id),
                        "X-NextContact-Timestamp": datetime.utcnow().isoformat()
                    }
                    
                    async with session.post(
                        webhook_url,
                        json=payload,
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=self.timeout)
                    ) as response:
                        
                        # Логируем детали попытки
                        await self._log_webhook_attempt(
                            conversation_id, webhook_url, attempt + 1, 
                            response.status, await response.text()
                        )
                        
                        # Проверяем успешность ответа
                        if 200 <= response.status < 300:
                            logger.info(f"Webhook успешно доставлен (попытка {attempt + 1}): HTTP {response.status}")
                            return True
                        else:
                            logger.warning(f"Webhook вернул ошибку (попытка {attempt + 1}): HTTP {response.status}")
                            
                            # Если это последняя попытка, выходим
                            if attempt == self.max_retries - 1:
                                return False
            
            except asyncio.TimeoutError:
                logger.warning(f"Таймаут webhook (попытка {attempt + 1}) для {conversation_id}")
                await self._log_webhook_attempt(
                    conversation_id, webhook_url, attempt + 1, 0, "Timeout error"
                )
                
            except aiohttp.ClientError as e:
                logger.warning(f"Ошибка сети webhook (попытка {attempt + 1}) для {conversation_id}: {str(e)}")
                await self._log_webhook_attempt(
                    conversation_id, webhook_url, attempt + 1, 0, f"Network error: {str(e)}"
                )
                
            except Exception as e:
                logger.error(f"Неожиданная ошибка webhook (попытка {attempt + 1}) для {conversation_id}: {str(e)}")
                await self._log_webhook_attempt(
                    conversation_id, webhook_url, attempt + 1, 0, f"Unexpected error: {str(e)}"
                )
            
            # Ждем перед следующей попыткой (если не последняя)
            if attempt < self.max_retries - 1:
                delay = self.retry_delays[min(attempt, len(self.retry_delays) - 1)]
                logger.info(f"Ожидание {delay} секунд перед следующей попыткой...")
                await asyncio.sleep(delay)
        
        return False
    
    async def send_test_webhook(self, webhook_url: str) -> Dict[str, Any]:
        """
        Отправляет тестовый webhook для проверки доступности
        
        Returns:
            Dict с результатом теста
        """
        try:
            test_payload = {
                "event_type": "webhook_test",
                "timestamp": datetime.utcnow().isoformat(),
                "message": "This is a test webhook from NextContact",
                "service_info": {
                    "service_name": "NextContact",
                    "version": "1.0.0",
                    "webhook_version": "1.0"
                }
            }
            
            async with aiohttp.ClientSession() as session:
                headers = {
                    "Content-Type": "application/json",
                    "User-Agent": "NextContact-Webhook/1.0",
                    "X-NextContact-Event": "webhook_test"
                }
                
                async with session.post(
                    webhook_url,
                    json=test_payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    
                    response_text = await response.text()
                    
                    return {
                        "success": 200 <= response.status < 300,
                        "status_code": response.status,
                        "response_body": response_text[:500],  # Ограничиваем размер
                        "response_time_ms": None  # Можно добавить замер времени
                    }
        
        except asyncio.TimeoutError:
            return {
                "success": False,
                "error": "Timeout error - webhook endpoint did not respond within 10 seconds"
            }
        except aiohttp.ClientError as e:
            return {
                "success": False,
                "error": f"Network error: {str(e)}"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}"
            }
    
    async def _log_webhook_event(
        self,
        conversation_id: int,
        webhook_url: str,
        event_type: str,
        data: Dict[str, Any]
    ):
        """Логирует событие webhook"""
        try:
            # Здесь можно добавить сохранение в БД
            # Пока используем обычное логирование
            logger.info(f"Webhook event: {event_type} for conversation {conversation_id}")
            logger.debug(f"Webhook URL: {webhook_url}")
            logger.debug(f"Event data: {json.dumps(data, indent=2)[:1000]}...")
            
        except Exception as e:
            logger.error(f"Ошибка логирования webhook события: {str(e)}")
    
    async def _log_webhook_attempt(
        self,
        conversation_id: int,
        webhook_url: str,
        attempt_number: int,
        status_code: int,
        response_body: str
    ):
        """Логирует попытку отправки webhook"""
        try:
            logger.info(f"Webhook attempt #{attempt_number} for conversation {conversation_id}: HTTP {status_code}")
            logger.debug(f"Response: {response_body[:200]}...")
            
        except Exception as e:
            logger.error(f"Ошибка логирования webhook попытки: {str(e)}")


# Глобальный экземпляр сервиса
webhook_service = WebhookService()