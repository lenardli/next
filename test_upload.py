# Тестирование API загрузки аудио

import requests
import json

# Базовый URL API
BASE_URL = "http://localhost:8000"

def test_upload_api():
    """Тест загрузки аудио через API"""
    
    # Тестовый URL аудиофайла (замените на реальный)
    test_audio_url = "https://www.soundjay.com/misc/sounds/bell-ringing-05.wav"
    
    # Данные для запроса
    data = {
        "audio_url": test_audio_url,
        "webhook_url": "https://example.com/webhook"  # опционально
    }
    
    try:
        # Отправляем POST запрос
        response = requests.post(f"{BASE_URL}/api/upload", json=data)
        
        print(f"Статус ответа: {response.status_code}")
        print(f"Ответ сервера: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                conversation_id = result["data"]["conversation_id"]
                print(f"✅ Аудио успешно загружено! ID разговора: {conversation_id}")
                
                # Тестируем получение информации о разговоре
                info_response = requests.get(f"{BASE_URL}/api/conversations/{conversation_id}")
                print(f"Информация о разговоре: {json.dumps(info_response.json(), indent=2, ensure_ascii=False)}")
            else:
                print(f"❌ Ошибка загрузки: {result.get('error')}")
        else:
            print(f"❌ HTTP ошибка: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Ошибка тестирования: {str(e)}")

def test_health():
    """Тест health endpoint"""
    try:
        response = requests.get(f"{BASE_URL}/health")
        print(f"Health check: {response.json()}")
    except Exception as e:
        print(f"Ошибка health check: {str(e)}")

if __name__ == "__main__":
    print("=== Тестирование NextContact API ===")
    print("1. Проверка health endpoint...")
    test_health()
    
    print("\n2. Тестирование загрузки аудио...")
    test_upload_api()