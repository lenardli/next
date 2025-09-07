#!/usr/bin/env python3
"""
Тестирование анализа пауз для Iteration 6
"""

import asyncio
import aiohttp
import json
from datetime import datetime


BASE_URL = "http://localhost:8000"


async def test_pause_analysis():
    """Тестирует анализ пауз в разговорах"""
    
    async with aiohttp.ClientSession() as session:
        
        print("=== Тестирование анализа пауз (Iteration 6) ===")
        print(f"Время тестирования: {datetime.now()}")
        print()
        
        # 1. Найти разговор с завершенной транскрипцией
        print("1. Поиск разговора с транскрипцией...")
        conversation_id = None
        
        try:
            async with session.get(f"{BASE_URL}/api/conversations") as response:
                conversations_data = await response.json()
                
                if conversations_data.get('data'):
                    for conv in conversations_data['data']:
                        if conv.get('has_transcription'):
                            conversation_id = conv['id']
                            print(f"   Найден разговор с транскрипцией: ID {conversation_id}")
                            print(f"   Статус: {conv['status']}")
                            break
                
                if not conversation_id:
                    print("   ⚠️  Нет разговоров с завершенной транскрипцией")
                    print("   Для тестирования анализа пауз нужен разговор с транскрипцией")
                    return
                    
        except Exception as e:
            print(f"   Ошибка поиска разговоров: {str(e)}")
            return
        
        print()
        
        # 2. Проверить текущий статус анализа пауз
        print("2. Проверка статуса анализа пауз...")
        try:
            async with session.get(f"{BASE_URL}/api/analyze-pauses/{conversation_id}/status") as response:
                status = response.status
                status_data = await response.json()
                
                print(f"   HTTP Статус: {status}")
                print(f"   Успех: {status_data.get('success', False)}")
                
                if status_data.get('data'):
                    data = status_data['data']
                    print(f"   Статус анализа: {data.get('status', 'N/A')}")
                    print(f"   Есть анализ пауз: {data.get('has_pause_analysis', False)}")
                    
                    if data.get('analysis_summary'):
                        summary = data['analysis_summary']
                        print(f"   Всего пауз: {summary.get('total_pauses', 0)}")
                        print(f"   Длинных пауз: {summary.get('long_pauses_count', 0)}")
                        print(f"   Hold периодов: {summary.get('hold_periods_count', 0)}")
                        print(f"   Качество: {summary.get('overall_quality', 'N/A')}")
                
        except Exception as e:
            print(f"   Ошибка проверки статуса: {str(e)}")
        
        print()
        
        # 3. Запустить анализ пауз
        print("3. Запуск анализа пауз...")
        try:
            async with session.post(f"{BASE_URL}/api/analyze-pauses/{conversation_id}") as response:
                status = response.status
                analysis_data = await response.json()
                
                print(f"   HTTP Статус: {status}")
                print(f"   Успех: {analysis_data.get('success', False)}")
                
                if analysis_data.get('success'):
                    data = analysis_data.get('data', {})
                    print(f"   Сообщение: {data.get('message', 'N/A')}")
                    print(f"   Статус разговора: {data.get('status', 'N/A')}")
                    
                    if analysis_data.get('metadata'):
                        metadata = analysis_data['metadata']
                        print(f"   Время выполнения: {metadata.get('estimated_duration', 'N/A')}")
                        print(f"   Включает анализ: {', '.join(metadata.get('analysis_includes', []))}")
                        print(f"   Ссылка статуса: {metadata.get('check_status_url', 'N/A')}")
                else:
                    print(f"   Ошибка: {analysis_data.get('error', 'Неизвестная ошибка')}")
                
        except Exception as e:
            print(f"   Ошибка запуска анализа: {str(e)}")
        
        print()
        
        # 4. Ожидание и проверка результатов
        print("4. Ожидание завершения анализа...")
        max_attempts = 10
        attempt = 0
        
        while attempt < max_attempts:
            await asyncio.sleep(15)  # Ждем 15 секунд между проверками
            attempt += 1
            
            try:
                async with session.get(f"{BASE_URL}/api/analyze-pauses/{conversation_id}/status") as response:
                    status_data = await response.json()
                    
                    if status_data.get('data'):
                        data = status_data['data']
                        status_text = data.get('status', 'unknown')
                        
                        print(f"   Попытка {attempt}: Статус = {status_text}")
                        
                        if status_text == "completed":
                            print("   ✅ Анализ пауз завершен!")
                            
                            if data.get('analysis_summary'):
                                summary = data['analysis_summary']
                                print(f"   📊 Результаты анализа:")
                                print(f"      Всего пауз: {summary.get('total_pauses', 0)}")
                                print(f"      Длинных пауз (10+ сек): {summary.get('long_pauses_count', 0)}")
                                print(f"      Hold периодов: {summary.get('hold_periods_count', 0)}")
                                print(f"      Периодов тишины: {summary.get('silence_periods_count', 0)}")
                                print(f"      Общее качество: {summary.get('overall_quality', 'N/A')}")
                                print(f"      Проанализировано: {summary.get('analyzed_at', 'N/A')}")
                            break
                            
                        elif status_text == "error":
                            print(f"   ❌ Ошибка анализа: {status_data.get('error', 'Неизвестная ошибка')}")
                            break
                        
                        elif status_text == "not_started":
                            print("   ⏳ Анализ еще не начался")
                        
            except Exception as e:
                print(f"   Ошибка проверки статуса (попытка {attempt}): {str(e)}")
        
        if attempt >= max_attempts:
            print("   ⏰ Превышено время ожидания результатов анализа")
        
        print()
        
        # 5. Получить детальную информацию о разговоре
        print("5. Проверка сохранения результатов в разговоре...")
        try:
            async with session.get(f"{BASE_URL}/api/conversation/{conversation_id}") as response:
                detail_data = await response.json()
                
                if detail_data.get('success') and detail_data.get('data'):
                    conv_data = detail_data['data']
                    print(f"   Статус разговора: {conv_data.get('status', 'N/A')}")
                    print(f"   Есть транскрипция: {conv_data.get('has_transcription', False)}")
                    print(f"   Есть анализ: {conv_data.get('has_analysis', False)}")
                    
                    # Если есть анализ пауз, получим детали через статус API
                    async with session.get(f"{BASE_URL}/api/status/{conversation_id}") as status_response:
                        status_detail = await status_response.json()
                        if status_detail.get('success'):
                            print(f"   Общий прогресс: {status_detail.get('data', {}).get('progress', 0)*100:.1f}%")
                
        except Exception as e:
            print(f"   Ошибка получения деталей разговора: {str(e)}")
        
        print()
        print("=== Тестирование анализа пауз завершено ===")


if __name__ == "__main__":
    print("Запуск тестирования анализа пауз...")
    print("Убедитесь, что сервер запущен на http://localhost:8000")
    print("И что есть разговоры с завершенной транскрипцией")
    print()
    
    asyncio.run(test_pause_analysis())