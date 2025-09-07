#!/usr/bin/env python3
"""
Тестирование анализа тональности для Iteration 7
"""

import asyncio
import aiohttp
import json
from datetime import datetime


BASE_URL = "http://localhost:8000"


async def test_sentiment_analysis():
    """Тестирует анализ тональности разговоров"""
    
    async with aiohttp.ClientSession() as session:
        
        print("=== Тестирование анализа тональности (Iteration 7) ===")
        print(f"Время тестирования: {datetime.now()}")
        print()
        
        # 1. Проверка триггер-фраз
        print("1. Проверка базы триггер-фраз...")
        try:
            async with session.get(f"{BASE_URL}/api/triggers") as response:
                status = response.status
                triggers_data = await response.json()
                
                print(f"   HTTP Статус: {status}")
                print(f"   Успех: {triggers_data.get('success', False)}")
                
                if triggers_data.get('success') and triggers_data.get('data'):
                    trigger_count = len(triggers_data['data'])
                    print(f"   Количество активных триггеров: {trigger_count}")
                    
                    # Показываем примеры триггеров по типам
                    triggers_by_type = {}
                    for trigger in triggers_data['data']:
                        t_type = trigger['type']
                        if t_type not in triggers_by_type:
                            triggers_by_type[t_type] = []
                        triggers_by_type[t_type].append(trigger)
                    
                    print("   Триггеры по типам:")
                    for t_type, triggers in triggers_by_type.items():
                        print(f"     {t_type}: {len(triggers)} фраз")
                        # Показываем первые 2 примера
                        for trigger in triggers[:2]:
                            print(f"       - \"{trigger['phrase']}\" (серьезность: {trigger['severity']})")
                
        except Exception as e:
            print(f"   Ошибка проверки триггеров: {str(e)}")
        
        print()
        
        # 2. Найти разговор с завершенной транскрипцией
        print("2. Поиск разговора с транскрипцией...")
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
                            print(f"   Есть анализ: {conv.get('has_analysis', False)}")
                            break
                
                if not conversation_id:
                    print("   ⚠️  Нет разговоров с завершенной транскрипцией")
                    print("   Для тестирования анализа тональности нужен разговор с транскрипцией")
                    return
                    
        except Exception as e:
            print(f"   Ошибка поиска разговоров: {str(e)}")
            return
        
        print()
        
        # 3. Проверить текущий статус анализа тональности
        print("3. Проверка статуса анализа тональности...")
        try:
            async with session.get(f"{BASE_URL}/api/analyze-sentiment/{conversation_id}/status") as response:
                status = response.status
                status_data = await response.json()
                
                print(f"   HTTP Статус: {status}")
                print(f"   Успех: {status_data.get('success', False)}")
                
                if status_data.get('data'):
                    data = status_data['data']
                    print(f"   Статус анализа: {data.get('status', 'N/A')}")
                    print(f"   Есть анализ тональности: {data.get('has_sentiment_analysis', False)}")
                    
                    if data.get('analysis_summary'):
                        summary = data['analysis_summary']
                        print(f"   Общая тональность: {summary.get('overall_sentiment', 'N/A')}")
                        print(f"   Тональность сотрудника: {summary.get('employee_sentiment', 'N/A')}")
                        print(f"   Тональность клиента: {summary.get('client_sentiment', 'N/A')}")
                        print(f"   Обнаружено триггеров: {summary.get('triggers_detected', 0)}")
                        print(f"   Критических моментов: {summary.get('critical_moments_count', 0)}")
                        print(f"   Качество взаимодействия: {summary.get('interaction_quality', 'N/A')}")
                        print(f"   Требует внимания: {summary.get('requires_attention', False)}")
                
        except Exception as e:
            print(f"   Ошибка проверки статуса: {str(e)}")
        
        print()
        
        # 4. Запустить анализ тональности
        print("4. Запуск анализа тональности...")
        try:
            async with session.post(f"{BASE_URL}/api/analyze-sentiment/{conversation_id}") as response:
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
                        print(f"   Включает анализ:")
                        for analysis_type in metadata.get('analysis_includes', []):
                            print(f"     - {analysis_type}")
                        print(f"   Ссылка статуса: {metadata.get('check_status_url', 'N/A')}")
                else:
                    print(f"   Ошибка: {analysis_data.get('error', 'Неизвестная ошибка')}")
                
        except Exception as e:
            print(f"   Ошибка запуска анализа: {str(e)}")
        
        print()
        
        # 5. Ожидание и проверка результатов
        print("5. Ожидание завершения анализа тональности...")
        max_attempts = 12  # Увеличиваем время ожидания для анализа тональности
        attempt = 0
        
        while attempt < max_attempts:
            await asyncio.sleep(20)  # Ждем 20 секунд между проверками
            attempt += 1
            
            try:
                async with session.get(f"{BASE_URL}/api/analyze-sentiment/{conversation_id}/status") as response:
                    status_data = await response.json()
                    
                    if status_data.get('data'):
                        data = status_data['data']
                        status_text = data.get('status', 'unknown')
                        
                        print(f"   Попытка {attempt}: Статус = {status_text}")
                        
                        if status_text == "completed":
                            print("   ✅ Анализ тональности завершен!")
                            
                            if data.get('analysis_summary'):
                                summary = data['analysis_summary']
                                print(f"   📊 Результаты анализа тональности:")
                                print(f"      Общая тональность: {summary.get('overall_sentiment', 'N/A')}")
                                print(f"      Сотрудник: {summary.get('employee_sentiment', 'N/A')}")
                                print(f"      Клиент: {summary.get('client_sentiment', 'N/A')}")
                                print(f"      Триггеров обнаружено: {summary.get('triggers_detected', 0)}")
                                print(f"      Критических моментов: {summary.get('critical_moments_count', 0)}")
                                print(f"      Точек эскалации: {summary.get('escalation_points_count', 0)}")
                                print(f"      Качество взаимодействия: {summary.get('interaction_quality', 'N/A')}")
                                print(f"      Требует внимания: {summary.get('requires_attention', False)}")
                                print(f"      Рекомендаций: {data.get('recommendations_count', 0)}")
                                print(f"      Предложений для тренинга: {data.get('training_suggestions_count', 0)}")
                            
                            # Показываем сводку по триггерам
                            if data.get('trigger_summary'):
                                trigger_summary = data['trigger_summary']
                                print(f"   🎯 Сводка по триггерам:")
                                print(f"      Всего: {trigger_summary.get('total', 0)}")
                                
                                if trigger_summary.get('by_type'):
                                    print("      По типам:")
                                    for t_type, count in trigger_summary['by_type'].items():
                                        print(f"        {t_type}: {count}")
                                
                                if trigger_summary.get('by_severity'):
                                    print("      По серьезности:")
                                    for severity, count in trigger_summary['by_severity'].items():
                                        print(f"        {severity}: {count}")
                            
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
        
        # 6. Проверка триггеров по типам
        print("6. Анализ триггеров по типам...")
        try:
            trigger_types = [
                "employee_negative", "employee_unwilling", "client_complaint", 
                "client_threat", "client_gratitude", "client_frustration"
            ]
            
            for trigger_type in trigger_types:
                async with session.get(f"{BASE_URL}/api/triggers?trigger_type={trigger_type}") as response:
                    triggers_data = await response.json()
                    
                    if triggers_data.get('success') and triggers_data.get('data'):
                        count = len(triggers_data['data'])
                        print(f"   {trigger_type}: {count} триггеров")
                        
                        # Показываем статистику использования
                        detected_count = sum(1 for t in triggers_data['data'] if t.get('detection_count', 0) > 0)
                        if detected_count > 0:
                            print(f"     (из них {detected_count} уже обнаруживались)")
                
        except Exception as e:
            print(f"   Ошибка анализа триггеров по типам: {str(e)}")
        
        print()
        print("=== Тестирование анализа тональности завершено ===")


if __name__ == "__main__":
    print("Запуск тестирования анализа тональности...")
    print("Убедитесь, что сервер запущен на http://localhost:8000")
    print("И что есть разговоры с завершенной транскрипцией")
    print()
    
    asyncio.run(test_sentiment_analysis())