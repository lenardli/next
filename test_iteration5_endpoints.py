#!/usr/bin/env python3
"""
Тестирование API endpoints для Iteration 5
"""

import asyncio
import aiohttp
import json
from datetime import datetime


BASE_URL = "http://localhost:8000"


async def test_api_endpoints():
    """Тестирует все новые API endpoints"""
    
    async with aiohttp.ClientSession() as session:
        
        print("=== Тестирование API endpoints Iteration 5 ===")
        print(f"Время тестирования: {datetime.now()}")
        print()
        
        # 1. Тест GET /api/conversations
        print("1. Тестирование списка разговоров...")
        try:
            async with session.get(f"{BASE_URL}/api/conversations") as response:
                status = response.status
                data = await response.json()
                print(f"   Статус: {status}")
                print(f"   Количество разговоров: {len(data.get('data', []))}")
                print(f"   Успех: {data.get('success', False)}")
                
                if data.get('metadata'):
                    metadata = data['metadata']
                    print(f"   Пагинация: страница {metadata.get('page')}, всего {metadata.get('total')}")
                print()
        except Exception as e:
            print(f"   Ошибка: {str(e)}")
            print()
        
        # 2. Тест GET /api/conversations с параметрами
        print("2. Тестирование списка с фильтрацией...")
        try:
            params = {"page": 1, "size": 5, "status": "completed"}
            async with session.get(f"{BASE_URL}/api/conversations", params=params) as response:
                status = response.status
                data = await response.json()
                print(f"   Статус: {status}")
                print(f"   Фильтр по статусу 'completed': {len(data.get('data', []))} записей")
                print()
        except Exception as e:
            print(f"   Ошибка: {str(e)}")
            print()
        
        # 3. Тест GET /api/conversation/{id} для первого разговора
        print("3. Тестирование детальной информации...")
        try:
            # Сначала получим ID первого разговора
            async with session.get(f"{BASE_URL}/api/conversations?size=1") as response:
                conversations_data = await response.json()
                
                if conversations_data.get('data') and len(conversations_data['data']) > 0:
                    first_conversation_id = conversations_data['data'][0]['id']
                    
                    # Получаем детальную информацию
                    async with session.get(f"{BASE_URL}/api/conversation/{first_conversation_id}") as detail_response:
                        status = detail_response.status
                        detail_data = await detail_response.json()
                        
                        print(f"   Статус: {status}")
                        print(f"   ID разговора: {first_conversation_id}")
                        print(f"   Статус разговора: {detail_data.get('data', {}).get('status', 'N/A')}")
                        print(f"   Есть транскрипция: {detail_data.get('data', {}).get('has_transcription', False)}")
                        print(f"   Есть анализ: {detail_data.get('data', {}).get('has_analysis', False)}")
                else:
                    print("   Нет разговоров для тестирования")
                print()
        except Exception as e:
            print(f"   Ошибка: {str(e)}")
            print()
        
        # 4. Тест GET /api/status/{id}
        print("4. Тестирование статуса разговора...")
        try:
            # Используем тот же ID
            async with session.get(f"{BASE_URL}/api/conversations?size=1") as response:
                conversations_data = await response.json()
                
                if conversations_data.get('data') and len(conversations_data['data']) > 0:
                    first_conversation_id = conversations_data['data'][0]['id']
                    
                    # Получаем статус
                    async with session.get(f"{BASE_URL}/api/status/{first_conversation_id}") as status_response:
                        status = status_response.status
                        status_data = await status_response.json()
                        
                        print(f"   HTTP Статус: {status}")
                        print(f"   ID разговора: {first_conversation_id}")
                        
                        if status_data.get('data'):
                            data = status_data['data']
                            print(f"   Этап: {data.get('stage', 'N/A')}")
                            print(f"   Прогресс: {data.get('progress', 0)*100:.1f}%")
                            print(f"   Статус загрузки: {data.get('upload_status', 'N/A')}")
                            print(f"   Статус транскрипции: {data.get('transcription_status', 'N/A')}")
                            print(f"   Статус анализа: {data.get('analysis_status', 'N/A')}")
                else:
                    print("   Нет разговоров для тестирования")
                print()
        except Exception as e:
            print(f"   Ошибка: {str(e)}")
            print()
        
        # 5. Тест POST /api/transcribe/{id} (если есть разговор с загруженным файлом)
        print("5. Тестирование запуска транскрипции...")
        try:
            # Ищем разговор со статусом "uploaded"
            async with session.get(f"{BASE_URL}/api/conversations?status=uploaded") as response:
                uploaded_conversations = await response.json()
                
                if uploaded_conversations.get('data') and len(uploaded_conversations['data']) > 0:
                    conversation_id = uploaded_conversations['data'][0]['id']
                    
                    # Запускаем транскрипцию
                    async with session.post(f"{BASE_URL}/api/transcribe/{conversation_id}") as transcribe_response:
                        status = transcribe_response.status
                        transcribe_data = await transcribe_response.json()
                        
                        print(f"   HTTP Статус: {status}")
                        print(f"   Успех: {transcribe_data.get('success', False)}")
                        print(f"   Сообщение: {transcribe_data.get('data', {}).get('message', 'N/A')}")
                        
                        if transcribe_data.get('metadata'):
                            metadata = transcribe_data['metadata']
                            print(f"   Ссылка на статус: {metadata.get('check_status_url', 'N/A')}")
                else:
                    print("   Нет загруженных разговоров для тестирования")
                print()
        except Exception as e:
            print(f"   Ошибка: {str(e)}")
            print()
        
        print("=== Тестирование завершено ===")


if __name__ == "__main__":
    print("Запуск тестирования API endpoints...")
    print("Убедитесь, что сервер запущен на http://localhost:8000")
    print()
    
    asyncio.run(test_api_endpoints())