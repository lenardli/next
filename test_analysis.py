# Тестирование LLM анализа диалогов

import requests
import json
import time

# Базовый URL API
BASE_URL = "http://localhost:8000"

def test_full_analysis_workflow():
    """Тест полного процесса: загрузка + транскрибация + анализ"""
    
    print("=== Полный тест анализа диалогов ===")
    
    # 1. Загружаем аудио
    print("1. Загружаем аудиофайл...")
    upload_data = {
        "audio_url": "https://www.soundjay.com/misc/sounds/bell-ringing-05.wav"
    }
    
    upload_response = requests.post(f"{BASE_URL}/api/upload", json=upload_data)
    if upload_response.status_code != 200 or not upload_response.json().get("success"):
        print(f"❌ Ошибка загрузки: {upload_response.json()}")
        return
    
    conversation_id = upload_response.json()["data"]["conversation_id"]
    print(f"✅ Аудио загружено, ID разговора: {conversation_id}")
    
    # 2. Запускаем транскрибацию
    print("2. Запускаем транскрибацию...")
    transcribe_response = requests.post(f"{BASE_URL}/api/transcribe/{conversation_id}")
    if transcribe_response.status_code != 200 or not transcribe_response.json().get("success"):
        print(f"❌ Ошибка транскрибации: {transcribe_response.json()}")
        return
    
    print("✅ Транскрибация запущена")
    
    # 3. Ждем завершения транскрибации
    print("3. Ждем завершения транскрибации...")
    transcription_completed = False
    for attempt in range(20):  # Максимум 3 минуты ожидания
        time.sleep(10)
        
        status_response = requests.get(f"{BASE_URL}/api/transcribe/status/{conversation_id}")
        if status_response.status_code == 200:
            status_result = status_response.json()
            if status_result.get("success"):
                status = status_result["data"]["status"]
                print(f"  Попытка {attempt + 1}: Статус транскрибации = {status}")
                
                if status == "analyzing":
                    transcription_completed = True
                    break
                elif status == "error":
                    print("❌ Ошибка при транскрибации")
                    return
    
    if not transcription_completed:
        print("❌ Превышено время ожидания транскрибации")
        return
    
    print("✅ Транскрибация завершена!")
    
    # 4. Запускаем анализ диалога
    print("4. Запускаем анализ диалога...")
    analyze_response = requests.post(f"{BASE_URL}/api/analyze/dialog/{conversation_id}")
    if analyze_response.status_code != 200:
        print(f"❌ Ошибка запуска анализа: HTTP {analyze_response.status_code}")
        return
    
    analyze_result = analyze_response.json()
    if not analyze_result.get("success"):
        print(f"❌ Ошибка запуска анализа: {analyze_result.get('error')}")
        return
    
    print("✅ Анализ диалога запущен")
    
    # 5. Мониторим статус анализа
    print("5. Мониторим статус анализа...")
    analysis_completed = False
    for attempt in range(15):  # Максимум 2.5 минуты ожидания
        time.sleep(10)
        
        status_response = requests.get(f"{BASE_URL}/api/analyze/status/{conversation_id}")
        if status_response.status_code == 200:
            status_result = status_response.json()
            if status_result.get("success"):
                status = status_result["data"]["status"]
                print(f"  Попытка {attempt + 1}: Статус анализа = {status}")
                
                if status == "completed":
                    analysis_completed = True
                    break
                elif status == "error":
                    print("❌ Ошибка при анализе")
                    return
    
    if not analysis_completed:
        print("❌ Превышено время ожидания анализа")
        return
    
    print("✅ Анализ завершен!")
    
    # 6. Получаем результат анализа
    print("6. Получаем результат анализа...")
    result_response = requests.get(f"{BASE_URL}/api/analyze/result/{conversation_id}")
    
    if result_response.status_code == 200:
        result_data = result_response.json()
        if result_data.get("success"):
            data = result_data["data"]
            analysis = data.get("analysis", {})
            dialog_analysis = analysis.get("dialog_analysis", {})
            
            print(f"✅ Результат анализа получен:")
            print(f"  - Статус: {data.get('status')}")
            print(f"  - Длительность: {data.get('duration')} сек")
            print(f"  - Саммари: {data.get('summary', '')[:100]}...")
            
            # Показываем роли участников
            roles = dialog_analysis.get("roles", [])
            if roles:
                print(f"  - Роли участников:")
                for role in roles:
                    print(f"    {role['speaker_id']}: {role['role']} (уверенность: {role['confidence']})")
            
            # Показываем ключевые темы
            summary_info = dialog_analysis.get("summary", {})
            if summary_info:
                print(f"  - Ключевые темы: {summary_info.get('key_topics', [])}")
                print(f"  - Статус решения: {summary_info.get('resolution_status')}")
                print(f"  - Запрос клиента: {summary_info.get('client_request', '')[:100]}...")
                
        else:
            print(f"❌ Ошибка получения результата: {result_data.get('error')}")
    else:
        print(f"❌ Ошибка запроса результата: {result_response.status_code}")


def test_analysis_api_endpoints():
    """Тест API endpoints анализа"""
    
    print("\n=== Тест API endpoints анализа ===")
    
    # Тест с несуществующим ID
    print("Тест анализа с несуществующим conversation_id...")
    response = requests.post(f"{BASE_URL}/api/analyze/dialog/999999")
    print(f"Ответ: {response.json()}")
    
    # Тест статуса для несуществующего ID
    print("Тест статуса анализа для несуществующего conversation_id...")
    response = requests.get(f"{BASE_URL}/api/analyze/status/999999")
    print(f"Ответ: {response.json()}")


def test_auto_analysis():
    """Тест автоматического анализа"""
    print("\n=== Тест автоматического анализа ===")
    
    # Тест автоанализа с несуществующим ID
    response = requests.post(f"{BASE_URL}/api/analyze/auto/999999")
    print(f"Автоанализ для несуществующего ID: {response.json()}")


if __name__ == "__main__":
    print("=== Тестирование анализа диалогов NextContact ===")
    
    # Проверяем доступность сервера
    try:
        health_response = requests.get(f"{BASE_URL}/health")
        if health_response.status_code == 200:
            print("✅ Сервер доступен")
        else:
            print(f"❌ Сервер недоступен: {health_response.status_code}")
            exit(1)
    except Exception as e:
        print(f"❌ Ошибка подключения к серверу: {str(e)}")
        exit(1)
    
    # Запускаем тесты
    test_analysis_api_endpoints()
    test_auto_analysis()
    
    print("\n" + "="*50)
    print("ВНИМАНИЕ: Для полного теста необходимо:")
    print("1. Запущенный WhisperX на порту 7700")
    print("2. Запущенная локальная LLM на mr-gpu00.market.local:7870")
    print("="*50)
    
    user_input = input("\nЗапустить полный тест workflow? (y/n): ")
    if user_input.lower() in ['y', 'yes', 'да']:
        test_full_analysis_workflow()
    else:
        print("Полный тест пропущен.")