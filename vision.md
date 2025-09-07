# NextContact - Техническое видение

## Обзор архитектуры

### Архитектура системы
```
Frontend (Web UI) → FastAPI Backend → Local LLM + PostgreSQL
                                  ↓
                              Multi-threaded Processing
```

## Технологический стек

### Backend фреймворк
- **FastAPI**: Современный, быстрый веб-фреймворк для Python
- **Uvicorn**: ASGI сервер для продакшн развертывания
- **Pydantic**: Валидация и сериализация данных

### Слой базы данных
- **PostgreSQL**: Основная база данных для хранения данных
- **SQLAlchemy**: ORM для операций с базой данных
- **Alembic**: Миграции базы данных
- **asyncpg**: Асинхронный драйвер PostgreSQL

### AI/ML компоненты
- **Локальная LLM**: Самостоятельно размещенная языковая модель (варианты: Llama 2/3, Mistral, CodeLlama)
- **WhisperX**: Локальная модель транскрибации с диаризацией спикеров (http://127.0.0.1:7700/transcribe)
- **Обработка текста**: Пользовательский NLP пайплайн с локальной LLM для анализа диалогов

### Параллелизм и производительность
- **AsyncIO**: Асинхронное программирование для I/O операций
- **Threading**: Многопоточная обработка для CPU-интенсивных задач
- **Очередь задач**: Фоновая обработка заданий (Celery + Redis/RabbitMQ)
- **Connection Pooling**: Оптимизация подключений к базе данных

### Frontend
- **Минималистичный Web UI**: HTML5 + CSS3 + Vanilla JavaScript
- **Загрузка файлов**: Интерфейс перетаскивания аудиофайлов
- **Обновления в реальном времени**: WebSocket соединения для отслеживания прогресса

## Основные компоненты

### 1. Пайплайн обработки аудио
```python
Загрузка по URL → Скачивание в локальную папку → WhisperX транскрибация → LLM анализ → POST результатов
```

**Алгоритм обработки:**
1. Получение ссылки на аудиофайл
2. Скачивание файла в локальную папку
3. Отправка запроса к WhisperX API (http://127.0.0.1:7700/transcribe)
4. Получение результата с диаризацией спикеров
5. Передача результата в LLM для дальнейшего анализа
6. Отправка финальных результатов POST запросом

**Формат ответа WhisperX:**
```python
result = [
    {'speaker': 'SPEAKER_00', 'text': 'текст', 'start': 0.151, 'end': 1.392},
    {'speaker': 'SPEAKER_01', 'text': 'ответ', 'start': 2.553, 'end': 4.123}
]
```

### 2. Сервис транскрибации (WhisperX)
```python
# Запрос к WhisperX API
start_time = time.time()
response = requests.post(
    url="http://127.0.0.1:7700/transcribe",
    json={"audio_url": audio_url, "url_path": url_path}, 
    timeout=1000
)
response.raise_for_status()

# Обработка ответа
response_data = json.loads(response.text)
text = response_data["text"]          # Полный текст
result = response_data["result"]      # Диаризация с временными метками
duration = response_data["duration"]  # Длительность
```

**Возможности WhisperX:**
- Локальная обработка (приватность данных)
- Автоматическая диаризация спикеров
- Точные временные метки для каждого сегмента
- Поддержка русского языка

### 3. LLM анализ текста

#### Анализ выполняется в 3 этапа с отдельными промптами:

**Этап 1: Транскрибация и саммари**
```python
# Промпт для /api/transcribe/{id}
def transcribe_analysis(whisperx_result):
    system_prompt = """Ты - эксперт по анализу диалогов. Проанализируй диалог между оператором и клиентом:
1. Создай полную расшифровку с временными метками
2. Определи роли: кто оператор, кто клиент
3. Создай краткое саммари разговора
4. Добавь теги к стандартным фразам (#Приветствие, #Постановка_на_удержание, #Благодарность_за_ожидание)

Формат ответа:
01:30 Клиент: текст
01:50 Оператор: текст"""
    
    user_content = f"Данные транскрипции: {json.dumps(whisperx_result)}"
    return call_llm(system_prompt, user_content)
```

**Этап 2: Анализ пауз и Hold**
```python
# Промпт для /api/analyze-pauses/{id}
def analyze_pauses(whisperx_result):
    system_prompt = """Ты - эксперт по анализу пауз в диалогах. Анализируй паузы в диалоге:
1. Найди все паузы длительностью от 10 секунд
2. Определи режимы Hold (с музыкой) vs обычные паузы
3. Укажи точные тайминги

Формат: Hold с 2:30-4:45, Пауза с 1:50-2:07"""
    
    user_content = f"Данные транскрипции: {json.dumps(whisperx_result)}"
    return call_llm(system_prompt, user_content)
```

**Этап 3: Анализ тональности и триггеров**
```python
# Промпт для /api/analyze-sentiment/{id}
def analyze_sentiment(whisperx_result):
    system_prompt = """Ты - эксперт по анализу тональности и эмоций. Проанализируй тональность диалога:

Триггеры сотрудника:
- #Раздраженный_тон, #Повышенный_тон
- #Нежелание_помочь ("я не знаю", "не в моих полномочиях")
- #Перебивает

Триггеры клиента:
- #Жалоба_на_работу
- #Угроза ("обращусь в суд", "роспотребнадзор")
- #Непонимание, #Благодарность

Реакции сотрудника на триггеры клиента (оценка уместности)

Формат: 01:32 - #Тег - пояснение"""
    
    user_content = f"Данные транскрипции: {json.dumps(whisperx_result)}"
    return call_llm(system_prompt, user_content)
```

### 4. Схема хранения данных
```sql
-- Таблица разговоров
CREATE TABLE conversations (
    id SERIAL PRIMARY KEY,
    audio_url VARCHAR(500),
    local_file_path VARCHAR(255),
    upload_timestamp TIMESTAMP,
    duration_seconds FLOAT,
    status VARCHAR(50), -- 'uploaded', 'transcribing', 'analyzing', 'completed'
    
    -- Результаты анализа
    transcription_text TEXT,
    summary_text TEXT,
    pause_analysis JSONB,
    sentiment_analysis JSONB,
    whisperx_result JSONB, -- исходный результат от WhisperX
    
    -- Финальные результаты
    final_analysis JSONB,
    webhook_sent BOOLEAN DEFAULT FALSE,
    webhook_url VARCHAR(500),
    
    created_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);

-- Таблица триггеров и реакций (расширяемая)
CREATE TABLE trigger_phrases (
    id SERIAL PRIMARY KEY,
    category VARCHAR(50), -- 'employee_negative', 'client_threat', etc.
    phrase_pattern VARCHAR(255),
    tag_name VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### 5. API эндпоинты

#### Основные эндпоинты
```python
POST /api/upload          # Загрузка аудиофайла
GET  /api/status/{id}     # Статус обработки
GET  /api/conversations   # Список всех разговоров
GET  /api/conversation/{id} # Получить конкретный разговор
DELETE /api/conversation/{id} # Удалить разговор
```

#### Специализированные эндпоинты анализа
```python
POST /api/transcribe/{id}      # 1) Полная транскрибация и саммари
POST /api/analyze-pauses/{id}  # 2) Анализ пауз и Hold
POST /api/analyze-sentiment/{id} # 3) Анализ тональности и триггеров
POST /api/process-complete/{id}  # Финальная отправка результатов
```

## Детальный рабочий процесс

### Алгоритм обработки аудио
1. **Получение ссылки**: POST запрос с `audio_url`
2. **Скачивание**: Загрузка файла в локальную папку
3. **WhisperX транскрибация**: 
   ```python
   response = requests.post(
       url="http://127.0.0.1:7700/transcribe",
       json={"audio_url": audio_url, "url_path": url_path},
       timeout=1000
   )
   ```
4. **LLM анализ**: Поэтапная обработка через локальную LLM
5. **Финальная отправка**: POST запрос с результатами

### Интеграция с LLM
```python
# Локальная LLM API конфигурация
LLM_API_URL = 'http://mr-gpu00.market.local:7870/api/v1/generate'

# Универсальный метод обращения к локальной LLM
def call_llm(system_prompt, user_content):
    payload = {
        "id": "-1",
        "dialog": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_content
            }
        ],
        "gen_profile": "VANILLA"
    }
    headers = {"Content-Type": "application/json"}
    
    response = requests.post(
        LLM_API_URL,
        json=payload,
        headers=headers,
        timeout=10000
    )
    return response.json()

# Пример вызова для анализа транскрипции
def analyze_transcription(whisperx_result):
    system_prompt = """Ты - эксперт по анализу диалогов между операторами и клиентами. 
    Проанализируй диалог и выполни полную расшифровку с временными метками."""
    
    user_content = f"Данные транскрипции: {json.dumps(whisperx_result)}"
    
    return call_llm(system_prompt, user_content)
```

### Система тегов и триггеров
**Расширяемая база триггеров:**
- Стандартные фразы операторов
- Негативные маркеры со стороны сотрудников
- Триггеры клиентов (угрозы, жалобы, благодарности)
- Анализ реакций сотрудников на триггеры

**Возможность расширения:**
- Добавление новых фраз через админ-панель
- Категоризация триггеров по типам
- Настройка весов и приоритетов

### Интеграция с внешними системами
```python
# Финальная отправка результатов
def send_final_results(conversation_id, results):
    webhook_url = get_webhook_url()  # настраиваемый URL
    
    final_payload = {
        "conversation_id": conversation_id,
        "transcription": results["transcription"],
        "summary": results["summary"],
        "pause_analysis": results["pauses"],
        "sentiment_analysis": results["sentiment"],
        "triggers": results["triggers"],
        "reactions": results["reactions"]
    }
    
    response = requests.post(
        webhook_url,
        json=final_payload,
        timeout=30
    )
    
    # Обновление статуса в БД
    update_conversation_status(conversation_id, "webhook_sent")
```

### Стратегия многопоточности
- **Пул I/O потоков**: Файловые операции, запросы к базе данных
- **Пул CPU потоков**: Обработка аудио, вывод LLM
- **Фоновые воркеры**: Длительные задачи анализа
- **Управление ресурсами**: Оптимизация использования памяти и CPU

### Масштабируемость
- **Горизонтальное масштабирование**: Множественные экземпляры FastAPI за балансировщиком нагрузки
- **Оптимизация базы данных**: Индексирование, оптимизация запросов, пулинг соединений
- **Кэширование**: Redis для часто запрашиваемых данных
- **Хранение файлов**: Локальная файловая система или объектное хранилище (S3-совместимое)

## Безопасность и приватность

### Защита данных
- **Локальная обработка**: Все AI операции происходят на собственных серверах
- **Шифрование**: Шифрование базы данных в покое
- **Контроль доступа**: Аутентификация и авторизация API
- **Аудит логирование**: Отслеживание всех операций и доступа

### Обработка файлов
- **Безопасная загрузка**: Валидация типа файлов и ограничения размера
- **Временное хранение**: Автоматическая очистка обработанных файлов
- **Стратегия резервного копирования**: Регулярные резервные копии базы данных

## Рабочий процесс разработки

### Структура проекта
```
nextcontact/
├── app/
│   ├── api/              # FastAPI маршруты
│   ├── core/             # Конфигурация, безопасность
│   ├── models/           # SQLAlchemy модели
│   ├── services/         # Бизнес-логика
│   ├── workers/          # Фоновые задачи
│   └── main.py           # Точка входа приложения
├── frontend/             # Файлы Web UI
├── migrations/           # Миграции базы данных
├── tests/               # Набор тестов
├── docker/              # Конфигурации контейнеров
└── requirements.txt     # Python зависимости
```

### Развертывание
- **Docker контейнеризация**: Многоэтапные сборки для оптимизации
- **Управление окружением**: Отдельные конфигурации для dev/staging/prod
- **Проверки состояния**: Мониторинг приложения и базы данных
- **Логирование**: Структурированное логирование с агрегацией логов

## Будущие улучшения

### Функции 2-й фазы
- **Транскрибация в реальном времени**: Потоковая передача и обработка аудио в реальном времени
- **Многоязычная поддержка**: Поддержка различных языков
- **Продвинутая аналитика**: Инсайты и тренды разговоров
- **API интеграция**: Коннекторы с CRM системами
- **Мобильное приложение**: React Native или Flutter мобильный клиент

### Улучшения AI
- **Кастомное обучение моделей**: Настроенные модели для специфических доменов
- **Детекция эмоций**: Анализ эмоционального тона разговоров
- **Автоматическое тегирование**: Умная категоризация разговоров
- **Рекомендательный движок**: Предложения последующих действий