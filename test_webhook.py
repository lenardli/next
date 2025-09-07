#!/usr/bin/env python3
"""
Тестовый скрипт для проверки функциональности webhook в NextContact

Функции:
1. Тестирует все webhook API endpoints
2. Проверяет отправку webhook уведомлений
3. Симулирует webhook сервер для приема уведомлений
4. Проверяет интеграцию webhook с полным пайплайном обработки

Использование:
    python test_webhook.py [--port PORT] [--base-url URL]
"""

import asyncio
import json
import argparse
from typing import Dict, Any
import aiohttp
from aiohttp import web
import logging
from datetime import datetime
import tempfile
import os


# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class WebhookTestServer:
    """Тестовый сервер для приема webhook уведомлений"""
    
    def __init__(self, port: int = 8090):
        self.port = port
        self.received_webhooks = []
        self.app = web.Application()
        self.setup_routes()
    
    def setup_routes(self):
        """Настраивает маршруты тестового сервера"""
        self.app.router.add_post('/webhook', self.webhook_handler)
        self.app.router.add_get('/webhooks', self.get_webhooks_handler)
        self.app.router.add_post('/clear', self.clear_webhooks_handler)
    
    async def webhook_handler(self, request):
        """Обрабатывает входящие webhook"""
        try:
            # Получаем данные webhook
            webhook_data = await request.json()
            
            # Добавляем метаданные о получении
            webhook_entry = {
                "received_at": datetime.utcnow().isoformat(),
                "headers": dict(request.headers),
                "data": webhook_data
            }
            
            self.received_webhooks.append(webhook_entry)
            
            logger.info(f"Получен webhook: {webhook_data.get('event_type', 'unknown')}")
            
            # Возвращаем успешный ответ
            return web.json_response({
                "success": True,
                "message": "Webhook received successfully",
                "received_at": webhook_entry["received_at"]
            })
            
        except Exception as e:
            logger.error(f"Ошибка обработки webhook: {str(e)}")
            return web.json_response({
                "success": False,
                "error": str(e)
            }, status=400)
    
    async def get_webhooks_handler(self, request):
        """Возвращает все полученные webhooks"""
        return web.json_response({
            "webhooks": self.received_webhooks,
            "count": len(self.received_webhooks)
        })
    
    async def clear_webhooks_handler(self, request):
        """Очищает список полученных webhooks"""
        self.received_webhooks.clear()
        return web.json_response({"message": "Webhooks cleared"})
    
    async def start_server(self):
        """Запускает тестовый сервер"""
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, 'localhost', self.port)
        await site.start()
        logger.info(f"Webhook тестовый сервер запущен на http://localhost:{self.port}")
        return runner


class WebhookTester:
    """Основной класс для тестирования webhook функциональности"""
    
    def __init__(self, base_url: str = "http://localhost:8000", webhook_port: int = 8090):
        self.base_url = base_url
        self.webhook_server = WebhookTestServer(webhook_port)
        self.webhook_url = f"http://localhost:{webhook_port}/webhook"
        self.test_results = []
    
    async def run_all_tests(self):
        """Запускает все тесты webhook функциональности"""
        logger.info("Начинаем тестирование webhook функциональности NextContact")
        
        # Запускаем тестовый webhook сервер
        server_runner = await self.webhook_server.start_server()
        
        try:
            # Даем серверу время на запуск
            await asyncio.sleep(1)
            
            # Тест 1: Тестирование webhook endpoint
            await self.test_webhook_endpoint()
            
            # Тест 2: Загрузка тестового файла
            conversation_id = await self.test_upload_audio()
            
            if conversation_id:
                # Тест 3: Настройка автоматического webhook
                await self.test_auto_webhook_setup(conversation_id)
                
                # Тест 4: Запуск полного пайплайна
                await self.test_full_pipeline(conversation_id)
                
                # Тест 5: Проверка получения webhook
                await self.test_webhook_reception()
            
            # Выводим сводку результатов
            self.print_test_summary()
            
        finally:
            # Останавливаем сервер
            await server_runner.cleanup()
    
    async def test_webhook_endpoint(self):
        """Тест доступности webhook endpoint"""
        logger.info("Тест 1: Проверка webhook endpoint")
        
        try:
            async with aiohttp.ClientSession() as session:
                # Тестируем webhook endpoint
                test_data = {"webhook_url": self.webhook_url}
                
                async with session.post(
                    f"{self.base_url}/api/test-webhook",
                    json=test_data
                ) as response:
                    result = await response.json()
                    
                    if result.get("success"):
                        self.test_results.append(("Webhook endpoint test", "PASS", ""))
                        logger.info("✅ Webhook endpoint доступен")
                    else:
                        error = result.get("error", "Unknown error")
                        self.test_results.append(("Webhook endpoint test", "FAIL", error))
                        logger.error(f"❌ Webhook endpoint test failed: {error}")
                        
        except Exception as e:
            self.test_results.append(("Webhook endpoint test", "ERROR", str(e)))
            logger.error(f"❌ Ошибка тестирования webhook endpoint: {str(e)}")
    
    async def test_upload_audio(self) -> int:
        """Тест загрузки аудио файла"""
        logger.info("Тест 2: Загрузка тестового аудио")
        
        try:
            # Создаем фиктивный URL (в реальном тесте должен быть настоящий аудио файл)
            test_audio_url = "https://www.soundjay.com/misc/sounds/bell-ringing-05.wav"
            
            async with aiohttp.ClientSession() as session:
                upload_data = {
                    "audio_url": test_audio_url,
                    "webhook_url": self.webhook_url
                }
                
                async with session.post(
                    f"{self.base_url}/api/upload",
                    json=upload_data
                ) as response:
                    result = await response.json()
                    
                    if result.get("success") and result.get("data", {}).get("conversation_id"):
                        conversation_id = result["data"]["conversation_id"]
                        self.test_results.append(("Audio upload", "PASS", f"ID: {conversation_id}"))
                        logger.info(f"✅ Аудио загружено, conversation_id: {conversation_id}")
                        return conversation_id
                    else:
                        error = result.get("error", "Upload failed")
                        self.test_results.append(("Audio upload", "FAIL", error))
                        logger.error(f"❌ Upload failed: {error}")
                        return None
                        
        except Exception as e:
            self.test_results.append(("Audio upload", "ERROR", str(e)))
            logger.error(f"❌ Ошибка загрузки аудио: {str(e)}")
            return None
    
    async def test_auto_webhook_setup(self, conversation_id: int):
        """Тест настройки автоматического webhook"""
        logger.info("Тест 3: Настройка автоматического webhook")
        
        try:
            async with aiohttp.ClientSession() as session:
                setup_data = {"webhook_url": self.webhook_url}
                
                async with session.post(
                    f"{self.base_url}/api/auto-webhook/{conversation_id}",
                    json=setup_data
                ) as response:
                    result = await response.json()
                    
                    if result.get("success"):
                        self.test_results.append(("Auto webhook setup", "PASS", ""))
                        logger.info("✅ Автоматический webhook настроен")
                    else:
                        error = result.get("error", "Setup failed")
                        self.test_results.append(("Auto webhook setup", "FAIL", error))
                        logger.error(f"❌ Auto webhook setup failed: {error}")
                        
        except Exception as e:
            self.test_results.append(("Auto webhook setup", "ERROR", str(e)))
            logger.error(f"❌ Ошибка настройки auto webhook: {str(e)}")
    
    async def test_full_pipeline(self, conversation_id: int):
        """Тест полного пайплайна обработки"""
        logger.info("Тест 4: Запуск полного пайплайна обработки")
        
        try:
            async with aiohttp.ClientSession() as session:
                # Запускаем транскрибацию
                async with session.post(
                    f"{self.base_url}/api/transcribe/{conversation_id}"
                ) as response:
                    result = await response.json()
                    
                    if result.get("success"):
                        logger.info("✅ Транскрибация запущена")
                        
                        # Ждем завершения обработки
                        await self.wait_for_completion(conversation_id)
                        
                        self.test_results.append(("Full pipeline", "PASS", ""))
                    else:
                        error = result.get("error", "Pipeline failed")
                        self.test_results.append(("Full pipeline", "FAIL", error))
                        logger.error(f"❌ Pipeline failed: {error}")
                        
        except Exception as e:
            self.test_results.append(("Full pipeline", "ERROR", str(e)))
            logger.error(f"❌ Ошибка запуска пайплайна: {str(e)}")
    
    async def wait_for_completion(self, conversation_id: int, timeout: int = 300):
        """Ожидает завершения обработки разговора"""
        logger.info("Ожидаем завершения обработки...")
        
        start_time = asyncio.get_event_loop().time()
        
        async with aiohttp.ClientSession() as session:
            while True:
                # Проверяем статус
                async with session.get(
                    f"{self.base_url}/api/status/{conversation_id}"
                ) as response:
                    result = await response.json()
                    
                    if result.get("success"):
                        status_data = result.get("data", {})
                        status = status_data.get("status", "unknown")
                        stage = status_data.get("stage", "unknown")
                        progress = status_data.get("progress", 0) * 100
                        
                        logger.info(f"Статус: {status}, Этап: {stage}, Прогресс: {progress:.1f}%")
                        
                        if status == "completed":
                            logger.info("✅ Обработка завершена")
                            break
                        elif status == "error":
                            logger.error("❌ Обработка завершилась с ошибкой")
                            break
                
                # Проверяем таймаут
                if asyncio.get_event_loop().time() - start_time > timeout:
                    logger.error("❌ Таймаут ожидания завершения обработки")
                    break
                
                # Ждем перед следующей проверкой
                await asyncio.sleep(5)
    
    async def test_webhook_reception(self):
        """Тест получения webhook уведомления"""
        logger.info("Тест 5: Проверка получения webhook")
        
        try:
            # Даем время на доставку webhook
            await asyncio.sleep(5)
            
            # Проверяем полученные webhooks
            async with aiohttp.ClientSession() as session:
                async with session.get(f"http://localhost:{self.webhook_server.port}/webhooks") as response:
                    result = await response.json()
                    
                    webhooks = result.get("webhooks", [])
                    count = len(webhooks)
                    
                    if count > 0:
                        self.test_results.append(("Webhook reception", "PASS", f"Received {count} webhooks"))
                        logger.info(f"✅ Получено {count} webhook уведомлений")
                        
                        # Выводим детали последнего webhook
                        if webhooks:
                            last_webhook = webhooks[-1]
                            webhook_data = last_webhook.get("data", {})
                            event_type = webhook_data.get("event_type", "unknown")
                            logger.info(f"Последний webhook: {event_type}")
                            
                    else:
                        self.test_results.append(("Webhook reception", "FAIL", "No webhooks received"))
                        logger.error("❌ Webhook уведомления не получены")
                        
        except Exception as e:
            self.test_results.append(("Webhook reception", "ERROR", str(e)))
            logger.error(f"❌ Ошибка проверки webhook: {str(e)}")
    
    def print_test_summary(self):
        """Выводит сводку результатов тестирования"""
        logger.info("\n" + "="*60)
        logger.info("СВОДКА РЕЗУЛЬТАТОВ ТЕСТИРОВАНИЯ WEBHOOK")
        logger.info("="*60)
        
        passed = 0
        failed = 0
        errors = 0
        
        for test_name, status, details in self.test_results:
            status_symbol = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⚠️"
            logger.info(f"{status_symbol} {test_name}: {status}")
            
            if details:
                logger.info(f"   Детали: {details}")
            
            if status == "PASS":
                passed += 1
            elif status == "FAIL":
                failed += 1
            else:
                errors += 1
        
        logger.info("-"*60)
        logger.info(f"Пройдено: {passed}, Не пройдено: {failed}, Ошибок: {errors}")
        logger.info("="*60)


async def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(description='Тестирование webhook функциональности NextContact')
    parser.add_argument('--port', type=int, default=8090, help='Порт для webhook тестового сервера')
    parser.add_argument('--base-url', type=str, default='http://localhost:8000', 
                       help='Базовый URL NextContact API')
    
    args = parser.parse_args()
    
    # Создаем тестер и запускаем тесты
    tester = WebhookTester(base_url=args.base_url, webhook_port=args.port)
    await tester.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())