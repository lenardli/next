# Тестирование транскрибации WhisperX

import requests
import json
import time

# Базовый URL API
BASE_URL = "http://localhost:8000"

def test_full_transcription_workflow():
    """Тест полного процесса: загрузка + транскрибация"""
    
    print("=== Полный тест транскрибации ===")
    
    # 1. Загружаем аудио
    print("1. Загружаем аудиофайл...")
    upload_data = {
        "audio_url": "https://www.soundjay.com/misc/sounds/bell-ringing-05.wav"
    }
    
    upload_response = requests.post(f"{BASE_URL}/api/upload", json=upload_data)
    print(f"Загрузка: {upload_response.status_code}")
    
    if upload_response.status_code != 200:
        print(f"❌ Ошибка загрузки: {upload_response.text}")
        return
    
    upload_result = upload_response.json()
    if not upload_result.get("success"):
        print(f"❌ Ошибка загрузки: {upload_result.get('error')}")
        return
    
    conversation_id = upload_result["data"]["conversation_id"]
    print(f"✅ Аудио загружено, ID разговора: {conversation_id}")
    
    # 2. Запускаем транскрибацию
    print("2. Запускаем транскрибацию...")
    transcribe_response = requests.post(f"{BASE_URL}/api/transcribe/{conversation_id}")
    print(f"Запуск транскрибации: {transcribe_response.status_code}")
    
    if transcribe_response.status_code != 200:
        print(f"❌ Ошибка запуска транскрибации: {transcribe_response.text}")
        return
    
    transcribe_result = transcribe_response.json()
    if not transcribe_result.get("success"):
        print(f"❌ Ошибка запуска транскрибации: {transcribe_result.get('error')}")
        return
    
    print("✅ Транскрибация запущена")
    
    # 3. Мониторим статус
    print("3. Мониторим статус транскрибации...")
    max_attempts = 30  # Максимум 5 минут ожидания
    attempt = 0
    
    while attempt < max_attempts:
        time.sleep(10)  # Ждем 10 секунд
        attempt += 1
        
        status_response = requests.get(f"{BASE_URL}/api/transcribe/status/{conversation_id}")
        if status_response.status_code == 200:
            status_result = status_response.json()
            if status_result.get("success"):
                status = status_result["data"]["status"]
                print(f"Попытка {attempt}: Статус = {status}")
                
                if status == "analyzing":
                    print("✅ Транскрибация завершена!")
                    break
                elif status == "error":
                    print("❌ Ошибка при транскрибации")
                    return
            else:
                print(f"Ошибка получения статуса: {status_result.get('error')}")
        else:
            print(f"Ошибка запроса статуса: {status_response.status_code}")
    
    if attempt >= max_attempts:
        print("❌ Превышено время ожидания транскрибации")
        return
    
    # 4. Получаем результат
    print("4. Получаем результат транскрибации...")
    result_response = requests.get(f"{BASE_URL}/api/transcribe/result/{conversation_id}")
    
    if result_response.status_code == 200:
        result_data = result_response.json()
        if result_data.get("success"):
            data = result_data["data"]
            print(f"✅ Результат получен:")
            print(f"  - Длительность: {data.get('duration')} сек")
            print(f"  - Статус: {data.get('status')}")
            print(f"  - Транскрибация:")
            print(f"    {data.get('transcription_text', '')[:200]}...")
            
            # Показываем анализ спикеров
            whisperx_result = data.get('whisperx_result', {})
            speaker_analysis = whisperx_result.get('speaker_analysis', {})
            if speaker_analysis:
                print(f"  - Анализ спикеров:")
                for speaker, stats in speaker_analysis.get('speakers', {}).items():
                    print(f"    {speaker} ({stats['role']}): {stats['time_percentage']:.1f}% времени")
        else:
            print(f"❌ Ошибка получения результата: {result_data.get('error')}")
    else:
        print(f"❌ Ошибка запроса результата: {result_response.status_code}")


def test_transcription_api_endpoints():
    """Тест API endpoints транскрибации"""
    
    print("\n=== Тест API endpoints ===")
    
    # Тест с несуществующим ID
    print("Тест с несуществующим conversation_id...")
    response = requests.post(f"{BASE_URL}/api/transcribe/999999")
    print(f"Ответ: {response.json()}")
    
    # Тест статуса для несуществующего ID
    print("Тест статуса для несуществующего conversation_id...")
    response = requests.get(f"{BASE_URL}/api/transcribe/status/999999")
    print(f"Ответ: {response.json()}")


if __name__ == "__main__":
    print("=== Тестирование транскрибации NextContact ===")
    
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
    test_transcription_api_endpoints()
    test_full_transcription_workflow()