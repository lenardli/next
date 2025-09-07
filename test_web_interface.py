#!/usr/bin/env python3
"""
Тестирование веб-интерфейса для Iteration 8
"""

import asyncio
import aiohttp
from datetime import datetime


BASE_URL = "http://localhost:8000"


async def test_web_interface():
    """Тестирует веб-интерфейс NextContact"""
    
    async with aiohttp.ClientSession() as session:
        
        print("=== Тестирование веб-интерфейса (Iteration 8) ===")
        print(f"Время тестирования: {datetime.now()}")
        print()
        
        # 1. Проверка главной страницы
        print("1. Проверка главной страницы...")
        try:
            async with session.get(BASE_URL) as response:
                status = response.status
                content = await response.text()
                
                print(f"   HTTP Статус: {status}")
                
                if status == 200:
                    print("   ✅ Главная страница загружается")
                    
                    # Проверяем основные элементы
                    checks = [
                        ("NextContact" in content, "Заголовок сайта"),
                        ("upload-form" in content, "Форма загрузки"),
                        ("processing-section" in content, "Секция обработки"),
                        ("conversations-list" in content, "Список разговоров"),
                        ("/static/css/style.css" in content, "CSS стили"),
                        ("/static/js/main.js" in content, "JavaScript")
                    ]
                    
                    for check, description in checks:
                        if check:
                            print(f"   ✅ {description}")
                        else:
                            print(f"   ❌ {description}")
                            
                else:
                    print(f"   ❌ Ошибка загрузки: HTTP {status}")
                    
        except Exception as e:
            print(f"   ❌ Ошибка: {str(e)}")
        
        print()
        
        # 2. Проверка статических файлов
        print("2. Проверка статических файлов...")
        
        static_files = [
            ("/static/css/style.css", "CSS стили"),
            ("/static/js/main.js", "JavaScript"),
        ]
        
        for file_url, description in static_files:
            try:
                async with session.get(BASE_URL + file_url) as response:
                    status = response.status
                    
                    if status == 200:
                        print(f"   ✅ {description}: загружается")
                    else:
                        print(f"   ❌ {description}: HTTP {status}")
                        
            except Exception as e:
                print(f"   ❌ {description}: {str(e)}")
        
        print()
        
        # 3. Проверка Web API endpoints
        print("3. Проверка Web API endpoints...")
        
        api_endpoints = [
            ("/health-web", "Проверка здоровья веб-интерфейса"),
            ("/api/web/conversations", "API списка разговоров"),
        ]
        
        for endpoint, description in api_endpoints:
            try:
                async with session.get(BASE_URL + endpoint) as response:
                    status = response.status
                    
                    if status == 200:
                        data = await response.json()
                        print(f"   ✅ {description}: работает")
                        
                        if endpoint == "/health-web" and data.get('success'):
                            features = data.get('data', {}).get('features', [])
                            print(f"      Функции: {', '.join(features)}")
                            
                        elif endpoint == "/api/web/conversations":
                            conversations_count = len(data.get('data', []))
                            print(f"      Разговоров в системе: {conversations_count}")
                            
                    else:
                        print(f"   ❌ {description}: HTTP {status}")
                        
            except Exception as e:
                print(f"   ❌ {description}: {str(e)}")
        
        print()
        
        # 4. Проверка страницы результатов (если есть разговоры)
        print("4. Проверка страницы результатов...")
        try:
            # Сначала получаем список разговоров
            async with session.get(f"{BASE_URL}/api/conversations") as response:
                conversations_data = await response.json()
                
                if conversations_data.get('success') and conversations_data.get('data'):
                    first_conversation_id = conversations_data['data'][0]['id']
                    
                    # Проверяем страницу результатов
                    async with session.get(f"{BASE_URL}/conversation/{first_conversation_id}") as results_response:
                        status = results_response.status
                        
                        if status == 200:
                            content = await results_response.text()
                            print(f"   ✅ Страница результатов загружается (ID: {first_conversation_id})")
                            
                            # Проверяем элементы результатов
                            result_checks = [
                                ("Conversation Overview" in content, "Обзор разговора"),
                                ("results-tabs" in content, "Вкладки результатов"),
                                ("tab-content" in content, "Контент вкладок"),
                                ("actions-section" in content, "Секция действий")
                            ]
                            
                            for check, description in result_checks:
                                if check:
                                    print(f"   ✅ {description}")
                                else:
                                    print(f"   ❌ {description}")
                                    
                        else:
                            print(f"   ❌ Ошибка загрузки результатов: HTTP {status}")
                else:
                    print("   ⚠️  Нет разговоров для тестирования страницы результатов")
                    
        except Exception as e:
            print(f"   ❌ Ошибка проверки результатов: {str(e)}")
        
        print()
        
        # 5. Тест формы загрузки через Web API
        print("5. Тестирование Web API загрузки...")
        try:
            # Тестируем с пустыми данными (должно быть ошибкой)
            form_data = aiohttp.FormData()
            form_data.add_field('audio_url', '')
            
            async with session.post(f"{BASE_URL}/api/web/upload-url", data=form_data) as response:
                status = response.status
                data = await response.json()
                
                print(f"   HTTP Статус: {status}")
                
                if not data.get('success') and 'required' in data.get('error', ''):
                    print("   ✅ Валидация формы работает корректно")
                else:
                    print("   ⚠️  Неожиданный результат валидации")
                    
        except Exception as e:
            print(f"   ❌ Ошибка тестирования формы: {str(e)}")
        
        print()
        
        # 6. Проверка адаптивности (проверяем CSS медиа-запросы)
        print("6. Проверка адаптивного дизайна...")
        try:
            async with session.get(f"{BASE_URL}/static/css/style.css") as response:
                if response.status == 200:
                    css_content = await response.text()
                    
                    responsive_checks = [
                        ("@media" in css_content, "Медиа-запросы"),
                        ("max-width: 768px" in css_content, "Планшетная версия"),
                        ("max-width: 480px" in css_content, "Мобильная версия"),
                        ("grid-template-columns" in css_content, "Адаптивная сетка")
                    ]
                    
                    for check, description in responsive_checks:
                        if check:
                            print(f"   ✅ {description}")
                        else:
                            print(f"   ❌ {description}")
                            
        except Exception as e:
            print(f"   ❌ Ошибка проверки CSS: {str(e)}")
        
        print()
        print("=== Тестирование веб-интерфейса завершено ===")
        print()
        print("🌐 Для ручного тестирования откройте: http://localhost:8000")
        print("📱 Протестируйте на разных экранах для проверки адаптивности")
        print("🎯 Основные функции: загрузка аудио, отслеживание прогресса, просмотр результатов")


if __name__ == "__main__":
    print("Запуск тестирования веб-интерфейса...")
    print("Убедитесь, что сервер запущен на http://localhost:8000")
    print()
    
    asyncio.run(test_web_interface())