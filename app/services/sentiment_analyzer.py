import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from app.services.llm_service import call_llm_api
from app.services.trigger_phrase_service import trigger_service
from app.models.trigger_phrase import TriggerType, SeverityLevel
import logging

logger = logging.getLogger(__name__)


class SentimentAnalysis:
    """Результат анализа тональности разговора"""
    
    def __init__(self):
        self.overall_sentiment: str = ""  # positive, negative, neutral
        self.employee_sentiment: str = ""
        self.client_sentiment: str = ""
        
        # Обнаруженные триггеры
        self.detected_triggers: List[Dict] = []
        self.trigger_summary: Dict = {}
        
        # Анализ реакций сотрудника
        self.employee_reactions: List[Dict] = []
        self.reaction_quality: str = ""  # excellent, good, fair, poor
        
        # Критические моменты
        self.critical_moments: List[Dict] = []
        self.escalation_points: List[Dict] = []
        
        # Рекомендации
        self.recommendations: List[str] = []
        self.training_suggestions: List[str] = []
        
        # Метаданные
        self.analysis_metadata: Dict = {}


async def analyze_conversation_sentiment(whisperx_result: Dict, existing_analysis: Dict = None) -> Tuple[Optional[SentimentAnalysis], Optional[str]]:
    """
    Анализирует тональность разговора используя LLM + триггер-фразы
    
    Args:
        whisperx_result: Результат транскрибации с временными метками
        existing_analysis: Существующий анализ (dialog_analysis, pause_analysis)
        
    Returns:
        Tuple[SentimentAnalysis | None, error_message | None]
    """
    try:
        if not whisperx_result or "result" not in whisperx_result:
            return None, "Нет данных транскрибации для анализа тональности"
        
        segments = whisperx_result["result"]
        if not segments:
            return None, "Нет сегментов для анализа тональности"
        
        # Этап 1: Поиск триггер-фраз в тексте
        trigger_analysis = await _analyze_triggers_in_conversation(segments)
        
        # Этап 2: LLM анализ тональности и реакций
        llm_analysis, error = await _perform_llm_sentiment_analysis(
            segments, trigger_analysis, existing_analysis
        )
        
        if error:
            logger.error(f"Ошибка LLM анализа тональности: {error}")
            return None, f"Ошибка LLM анализа: {error}"
        
        # Этап 3: Объединение результатов
        sentiment_result = _combine_sentiment_analysis(trigger_analysis, llm_analysis)
        
        if not sentiment_result:
            return None, "Не удалось объединить результаты анализа тональности"
        
        logger.info(f"Анализ тональности завершен: найдено {len(sentiment_result.detected_triggers)} триггеров")
        return sentiment_result, None
        
    except Exception as e:
        logger.error(f"Ошибка анализа тональности: {str(e)}")
        return None, f"Неожиданная ошибка анализа тональности: {str(e)}"


async def _analyze_triggers_in_conversation(segments: List[Dict]) -> Dict:
    """Анализирует триггер-фразы в сегментах разговора"""
    
    trigger_analysis = {
        "triggers_by_speaker": {},
        "triggers_by_type": {},
        "triggers_by_severity": {},
        "timeline": [],
        "total_triggers": 0
    }
    
    for segment in segments:
        speaker = segment.get("speaker", "unknown")
        text = segment.get("text", "")
        timestamp = segment.get("start", 0)
        
        # Определяем тип говорящего для более точного поиска
        speaker_type = _determine_speaker_type(speaker, segments)
        
        # Ищем триггеры в этом сегменте
        found_triggers = await trigger_service.search_triggers_in_text(text, speaker_type)
        
        for trigger in found_triggers:
            # Добавляем информацию о времени и контексте
            trigger_event = {
                **trigger,
                "timestamp": timestamp,
                "speaker": speaker,
                "speaker_type": speaker_type,
                "context_text": text,
                "segment_index": segments.index(segment)
            }
            
            # Группируем по говорящему
            if speaker not in trigger_analysis["triggers_by_speaker"]:
                trigger_analysis["triggers_by_speaker"][speaker] = []
            trigger_analysis["triggers_by_speaker"][speaker].append(trigger_event)
            
            # Группируем по типу
            trigger_type = trigger["type"]
            if trigger_type not in trigger_analysis["triggers_by_type"]:
                trigger_analysis["triggers_by_type"][trigger_type] = []
            trigger_analysis["triggers_by_type"][trigger_type].append(trigger_event)
            
            # Группируем по серьезности
            severity = trigger["severity"]
            if severity not in trigger_analysis["triggers_by_severity"]:
                trigger_analysis["triggers_by_severity"][severity] = []
            trigger_analysis["triggers_by_severity"][severity].append(trigger_event)
            
            # Добавляем в хронологию
            trigger_analysis["timeline"].append(trigger_event)
            trigger_analysis["total_triggers"] += 1
    
    # Сортируем хронологию по времени
    trigger_analysis["timeline"].sort(key=lambda x: x["timestamp"])
    
    return trigger_analysis


def _determine_speaker_type(speaker: str, segments: List[Dict]) -> str:
    """Определяет тип говорящего (employee/client) на основе контекста"""
    
    # Простая эвристика: тот, кто говорит первым, обычно сотрудник
    first_speakers = [seg.get("speaker") for seg in segments[:3] if seg.get("speaker")]
    
    if first_speakers and speaker == first_speakers[0]:
        return "employee"
    elif first_speakers and speaker != first_speakers[0]:
        return "client"
    else:
        return "unknown"


async def _perform_llm_sentiment_analysis(
    segments: List[Dict], 
    trigger_analysis: Dict,
    existing_analysis: Dict = None
) -> Tuple[Optional[Dict], Optional[str]]:
    """Выполняет LLM анализ тональности с учетом обнаруженных триггеров"""
    
    # Создаем промпт для LLM
    analysis_prompt = _create_sentiment_analysis_prompt(segments, trigger_analysis, existing_analysis)
    
    # Вызываем LLM
    llm_response, error = await call_llm_api(
        system_prompt=_get_sentiment_analysis_system_prompt(),
        user_content=analysis_prompt
    )
    
    if error:
        return None, error
    
    # Парсим ответ LLM
    parsed_response = _parse_llm_sentiment_response(llm_response)
    
    return parsed_response, None


def _get_sentiment_analysis_system_prompt() -> str:
    """Системный промпт для анализа тональности"""
    return """Ты эксперт по анализу тональности разговоров между оператором и клиентом.
Твоя задача - проанализировать эмоциональное состояние участников и качество взаимодействия.

АНАЛИЗИРУЙ:

1. ОБЩУЮ ТОНАЛЬНОСТЬ:
   - Позитивная, нейтральная или негативная
   - Динамика изменения тональности
   - Ключевые моменты смены настроения

2. ТОНАЛЬНОСТЬ СОТРУДНИКА:
   - Профессионализм и вежливость
   - Готовность помочь
   - Эмоциональная стабильность

3. ТОНАЛЬНОСТЬ КЛИЕНТА:
   - Удовлетворенность обслуживанием
   - Уровень фрустрации или благодарности
   - Понимание предоставляемой информации

4. РЕАКЦИИ СОТРУДНИКА НА ТРИГГЕРЫ:
   - Адекватность реакций на жалобы/угрозы
   - Способность деэскалировать конфликт
   - Эмпатия и понимание

5. КРИТИЧЕСКИЕ МОМЕНТЫ:
   - Моменты эскалации конфликта
   - Упущенные возможности улучшить ситуацию
   - Неподходящие реакции

6. РЕКОМЕНДАЦИИ:
   - Как можно было улучшить взаимодействие
   - Конкретные фразы/подходы для тренинга
   - Предотвращение похожих проблем

Отвечай строго в JSON формате."""


def _create_sentiment_analysis_prompt(
    segments: List[Dict], 
    trigger_analysis: Dict,
    existing_analysis: Dict = None
) -> str:
    """Создает промпт для анализа тональности"""
    
    prompt = f"""Проанализируй тональность разговора между оператором и клиентом.

ОБНАРУЖЕННЫЕ ТРИГГЕР-ФРАЗЫ ({trigger_analysis['total_triggers']} штук):"""
    
    # Добавляем информацию о триггерах по типам
    for trigger_type, triggers in trigger_analysis["triggers_by_type"].items():
        prompt += f"""

{trigger_type.upper()}:"""
        for trigger in triggers[:5]:  # Ограничиваем до 5 на тип
            prompt += f"""
  - "{trigger['phrase']}" (серьезность: {trigger['severity']})
    Говорящий: {trigger['speaker']} в {trigger['timestamp']:.1f}s
    Контекст: "{trigger['context_text'][:100]}..."
"""

    prompt += f"""

ХРОНОЛОГИЯ РАЗГОВОРА:"""
    
    # Добавляем ключевые сегменты с триггерами
    for i, event in enumerate(trigger_analysis["timeline"][:10]):  # Показываем до 10 событий
        prompt += f"""
{i+1}. {event['timestamp']:.1f}s - {event['speaker']}: "{event['phrase']}"
   Контекст: "{event['context_text'][:80]}..."
   Тип: {event['type']}, Серьезность: {event['severity']}
"""

    # Добавляем общий контекст разговора
    prompt += f"""

ПОЛНЫЙ ДИАЛОГ (ключевые моменты):"""
    
    # Берем начало, середину и конец разговора
    key_segments = segments[:3] + segments[len(segments)//2-1:len(segments)//2+2] + segments[-3:]
    
    for seg in key_segments:
        prompt += f"""
{seg.get('speaker', 'unknown')} ({seg.get('start', 0):.1f}s): "{seg.get('text', '')[:150]}"
"""

    # Добавляем информацию из предыдущих анализов
    if existing_analysis:
        prompt += f"""

ПРЕДЫДУЩИЙ АНАЛИЗ:"""
        
        if "dialog_analysis" in existing_analysis:
            dialog_analysis = existing_analysis["dialog_analysis"]
            if "summary" in dialog_analysis:
                summary = dialog_analysis["summary"]
                prompt += f"""
- Тема: {summary.get('key_topics', ['не определена'])[0] if summary.get('key_topics') else 'не определена'}
- Запрос клиента: {summary.get('client_request', 'не определен')}
- Статус решения: {summary.get('resolution_status', 'неизвестен')}
"""
        
        if "pause_analysis" in existing_analysis:
            pause_analysis = existing_analysis["pause_analysis"]
            prompt += f"""
- Качество разговора: {pause_analysis.get('metadata', {}).get('overall_quality', 'неизвестно')}
- Длинных пауз: {len(pause_analysis.get('long_pauses', []))}
"""

    prompt += """

Проанализируй эту информацию и верни результат в точно таком JSON формате:
{
  "overall_sentiment": "positive|neutral|negative",
  "employee_sentiment": "professional|neutral|unprofessional",
  "client_sentiment": "satisfied|neutral|frustrated|angry",
  "employee_reactions": [
    {
      "trigger_type": "строка",
      "trigger_phrase": "строка",
      "reaction_quality": "excellent|good|fair|poor",
      "timestamp": число,
      "description": "строка - описание реакции",
      "improvement_suggestion": "строка"
    }
  ],
  "critical_moments": [
    {
      "timestamp": число,
      "description": "строка - что произошло",
      "severity": "low|medium|high|critical",
      "missed_opportunity": "строка - что можно было сделать лучше"
    }
  ],
  "escalation_points": [
    {
      "timestamp": число,
      "reason": "строка - причина эскалации",
      "trigger": "строка - что спровоцировало",
      "resolution": "resolved|unresolved|escalated"
    }
  ],
  "recommendations": [
    "строка - общая рекомендация 1",
    "строка - общая рекомендация 2"
  ],
  "training_suggestions": [
    "строка - конкретное предложение для тренинга 1",
    "строка - конкретное предложение для тренинга 2"
  ],
  "summary": {
    "interaction_quality": "excellent|good|fair|poor",
    "employee_performance": "excellent|good|fair|poor",
    "client_satisfaction": "high|medium|low|very_low",
    "requires_attention": boolean
  }
}"""
    
    return prompt


def _parse_llm_sentiment_response(llm_response: str) -> Optional[Dict]:
    """Парсит ответ LLM для анализа тональности"""
    
    try:
        # Извлекаем JSON из ответа LLM
        json_start = llm_response.find("{")
        json_end = llm_response.rfind("}") + 1
        
        if json_start == -1 or json_end == 0:
            logger.error("JSON не найден в ответе LLM для анализа тональности")
            return None
        
        json_str = llm_response[json_start:json_end]
        response_data = json.loads(json_str)
        
        return response_data
        
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка парсинга JSON от LLM в анализе тональности: {str(e)}")
        logger.error(f"Ответ LLM: {llm_response[:500]}...")
        return None
    except Exception as e:
        logger.error(f"Ошибка обработки ответа LLM в анализе тональности: {str(e)}")
        return None


def _combine_sentiment_analysis(trigger_analysis: Dict, llm_analysis: Dict) -> Optional[SentimentAnalysis]:
    """Объединяет результаты анализа триггеров и LLM анализа"""
    
    if not llm_analysis:
        return None
    
    try:
        analysis = SentimentAnalysis()
        
        # Основные тональности
        analysis.overall_sentiment = llm_analysis.get("overall_sentiment", "neutral")
        analysis.employee_sentiment = llm_analysis.get("employee_sentiment", "neutral")
        analysis.client_sentiment = llm_analysis.get("client_sentiment", "neutral")
        
        # Триггеры из базы данных
        all_triggers = []
        for trigger_events in trigger_analysis["triggers_by_speaker"].values():
            all_triggers.extend(trigger_events)
        
        analysis.detected_triggers = all_triggers
        analysis.trigger_summary = {
            "total": trigger_analysis["total_triggers"],
            "by_type": {k: len(v) for k, v in trigger_analysis["triggers_by_type"].items()},
            "by_severity": {k: len(v) for k, v in trigger_analysis["triggers_by_severity"].items()},
            "by_speaker": {k: len(v) for k, v in trigger_analysis["triggers_by_speaker"].items()}
        }
        
        # Реакции сотрудника
        analysis.employee_reactions = llm_analysis.get("employee_reactions", [])
        
        # Критические моменты
        analysis.critical_moments = llm_analysis.get("critical_moments", [])
        analysis.escalation_points = llm_analysis.get("escalation_points", [])
        
        # Рекомендации
        analysis.recommendations = llm_analysis.get("recommendations", [])
        analysis.training_suggestions = llm_analysis.get("training_suggestions", [])
        
        # Качество реакций
        summary = llm_analysis.get("summary", {})
        analysis.reaction_quality = summary.get("employee_performance", "unknown")
        
        # Метаданные
        analysis.analysis_metadata = {
            "analyzed_at": datetime.utcnow().isoformat(),
            "interaction_quality": summary.get("interaction_quality", "unknown"),
            "client_satisfaction": summary.get("client_satisfaction", "unknown"),
            "requires_attention": summary.get("requires_attention", False),
            "triggers_detected": len(all_triggers),
            "critical_moments_count": len(analysis.critical_moments),
            "escalation_points_count": len(analysis.escalation_points)
        }
        
        logger.info(f"Объединен анализ тональности: {len(all_triggers)} триггеров, качество взаимодействия: {analysis.analysis_metadata['interaction_quality']}")
        return analysis
        
    except Exception as e:
        logger.error(f"Ошибка объединения результатов анализа тональности: {str(e)}")
        return None


async def format_sentiment_analysis_for_storage(analysis: SentimentAnalysis) -> Dict:
    """Форматирует результат анализа тональности для сохранения в БД"""
    
    return {
        "sentiment_analysis": {
            "overall_sentiment": analysis.overall_sentiment,
            "employee_sentiment": analysis.employee_sentiment,
            "client_sentiment": analysis.client_sentiment,
            
            "detected_triggers": analysis.detected_triggers,
            "trigger_summary": analysis.trigger_summary,
            
            "employee_reactions": analysis.employee_reactions,
            "reaction_quality": analysis.reaction_quality,
            
            "critical_moments": analysis.critical_moments,
            "escalation_points": analysis.escalation_points,
            
            "recommendations": analysis.recommendations,
            "training_suggestions": analysis.training_suggestions,
            
            "metadata": analysis.analysis_metadata
        },
        "analysis_type": "sentiment_analysis",
        "analysis_version": "1.0",
        "analyzed_at": datetime.utcnow().isoformat()
    }