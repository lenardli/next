import json
import time
import aiohttp
from typing import Tuple, Dict, Any
from app.core.config import settings
from app.schemas.analysis import LLMRequest, LLMResponse
import logging

logger = logging.getLogger(__name__)

# URL LLM API из vision.md
LLM_API_URL = settings.llm_api_url


async def call_llm(system_prompt: str, user_content: str) -> Tuple[str, str]:
    """
    Стандартизированный паттерн вызова LLM согласно conventions.md
    
    Args:
        system_prompt: Системный промпт с инструкциями
        user_content: Пользовательский контент для анализа
        
    Returns:
        Tuple[response_content, error_message]
    """
    try:
        start_time = time.time()
        
        # Подготавливаем payload согласно conventions.md
        payload = {
            "id": "-1",
            "dialog": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "gen_profile": "VANILLA"
        }
        
        headers = {"Content-Type": "application/json"}
        
        logger.info(f"Отправляем запрос к LLM API: {LLM_API_URL}")
        
        # Отправляем запрос с timeout 10000ms согласно conventions.md
        async with aiohttp.ClientSession() as session:
            async with session.post(
                LLM_API_URL,
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=10000)  # 10000ms timeout
            ) as response:
                
                if response.status != 200:
                    error_msg = f"LLM API вернул ошибку: HTTP {response.status}"
                    logger.error(error_msg)
                    return "", error_msg
                
                response.raise_for_status()
                
                # Получаем ответ
                response_data = await response.json()
                processing_time = time.time() - start_time
                
                logger.info(f"Ответ от LLM получен за {processing_time:.2f}с")
                
                # Извлекаем контент из ответа
                # Предполагаем, что LLM возвращает поле 'content' или 'text'
                content = ""
                if isinstance(response_data, dict):
                    content = response_data.get('content', response_data.get('text', str(response_data)))
                else:
                    content = str(response_data)
                
                logger.info(f"LLM ответ: {content[:100]}...")
                return content, ""
                
    except aiohttp.ClientError as e:
        error_msg = f"Ошибка сети при обращении к LLM: {str(e)}"
        logger.error(error_msg)
        return "", error_msg
    except json.JSONDecodeError as e:
        error_msg = f"Ошибка парсинга ответа от LLM: {str(e)}"
        logger.error(error_msg)
        return "", error_msg
    except Exception as e:
        error_msg = f"Неожиданная ошибка при вызове LLM: {str(e)}"
        logger.error(error_msg)
        return "", error_msg


def create_dialog_analysis_prompt() -> str:
    """Создает промпт для анализа диалога"""
    return """Ты - эксперт по анализу диалогов между операторами и клиентами. Проанализируй диалог и выполни:

1. Определи роли участников:
   - Кто является оператором/сотрудником службы поддержки
   - Кто является клиентом
   - Укажи уверенность в определении (0.0-1.0)

2. Создай краткое саммари разговора (2-3 предложения)

3. Выдели ключевые темы разговора

4. Определи запрос клиента и ответ оператора

5. Оцени статус решения проблемы: "решено", "частично решено", "не решено", "требует дополнительной работы"

Верни результат в JSON формате:
{
  "roles": [
    {"speaker_id": "SPEAKER_00", "role": "operator", "confidence": 0.9, "reasoning": "использует профессиональную лексику"},
    {"speaker_id": "SPEAKER_01", "role": "client", "confidence": 0.8, "reasoning": "задает вопросы о проблеме"}
  ],
  "summary": {
    "brief_summary": "Краткое описание",
    "key_topics": ["тема1", "тема2"],
    "client_request": "Описание запроса клиента",
    "operator_response": "Описание ответа оператора", 
    "resolution_status": "решено"
  }
}"""


def create_role_identification_prompt() -> str:
    """Создает промпт для определения ролей участников"""
    return """Проанализируй диалог и определи роли участников разговора.

Критерии для оператора:
- Использует вежливые обращения и стандартные фразы
- Предлагает решения и инструкции
- Задает уточняющие вопросы о проблеме
- Использует профессиональную терминологию

Критерии для клиента:
- Описывает проблему или запрос
- Задает вопросы о том, как что-то исправить
- Может выражать недовольство или благодарность
- Использует менее формальную речь

Верни результат в JSON формате с определением роли для каждого спикера."""


def create_summary_prompt() -> str:
    """Создает промпт для генерации саммари"""
    return """Создай краткое саммари диалога между оператором и клиентом.

Включи:
1. Суть проблемы или запроса клиента
2. Основные шаги решения, предложенные оператором  
3. Результат взаимодействия
4. Ключевые темы разговора

Саммари должно быть кратким (2-3 предложения) но информативным."""