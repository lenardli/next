import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from app.services.llm_service import call_llm_api
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)


class PauseAnalysis:
    """Результат анализа пауз в разговоре"""
    
    def __init__(self):
        self.total_pauses: int = 0
        self.long_pauses: List[Dict] = []  # Паузы 10+ секунд
        self.hold_periods: List[Dict] = []  # Периоды Hold с музыкой
        self.silence_periods: List[Dict] = []  # Периоды тишины
        self.conversation_flow: str = ""  # Общая оценка потока разговора
        self.recommendations: List[str] = []  # Рекомендации
        self.analysis_metadata: Dict = {}


async def analyze_conversation_pauses(whisperx_result: Dict) -> Tuple[Optional[PauseAnalysis], Optional[str]]:
    """
    Анализирует паузы в разговоре на основе результатов WhisperX
    
    Args:
        whisperx_result: Результат транскрибации с временными метками
        
    Returns:
        Tuple[PauseAnalysis | None, error_message | None]
    """
    try:
        if not whisperx_result or "result" not in whisperx_result:
            return None, "Нет данных транскрибации для анализа"
        
        segments = whisperx_result["result"]
        total_duration = whisperx_result.get("duration", 0)
        
        if not segments:
            return None, "Нет сегментов для анализа пауз"
        
        # Извлекаем временные промежутки между сегментами
        pause_data = _extract_pause_intervals(segments, total_duration)
        
        # Создаем промпт для LLM анализа
        analysis_prompt = _create_pause_analysis_prompt(pause_data, segments)
        
        # Вызываем LLM для анализа
        llm_response, error = await call_llm_api(
            system_prompt=_get_pause_analysis_system_prompt(),
            user_content=analysis_prompt
        )
        
        if error:
            logger.error(f"Ошибка LLM при анализе пауз: {error}")
            return None, f"Ошибка анализа LLM: {error}"
        
        # Парсим ответ LLM
        analysis_result = _parse_llm_pause_response(llm_response, pause_data)
        
        if not analysis_result:
            return None, "Не удалось распарсить результат анализа пауз"
        
        logger.info(f"Анализ пауз завершен: {analysis_result.total_pauses} пауз найдено")
        return analysis_result, None
        
    except Exception as e:
        logger.error(f"Ошибка анализа пауз: {str(e)}")
        return None, f"Неожиданная ошибка анализа пауз: {str(e)}"


def _extract_pause_intervals(segments: List[Dict], total_duration: float) -> Dict:
    """Извлекает промежутки между сегментами речи"""
    
    pauses = []
    
    for i in range(len(segments) - 1):
        current_end = segments[i].get("end", 0)
        next_start = segments[i + 1].get("start", 0)
        
        pause_duration = next_start - current_end
        
        if pause_duration > 0.5:  # Учитываем паузы больше 0.5 секунд
            pauses.append({
                "start": current_end,
                "end": next_start,
                "duration": pause_duration,
                "before_speaker": segments[i].get("speaker", "unknown"),
                "after_speaker": segments[i + 1].get("speaker", "unknown"),
                "before_text": segments[i].get("text", "").strip()[-50:],  # Последние 50 символов
                "after_text": segments[i + 1].get("text", "").strip()[:50]   # Первые 50 символов
            })
    
    # Добавляем паузу в начале если есть
    if segments and segments[0].get("start", 0) > 1.0:
        pauses.insert(0, {
            "start": 0,
            "end": segments[0]["start"],
            "duration": segments[0]["start"],
            "before_speaker": "silence",
            "after_speaker": segments[0].get("speaker", "unknown"),
            "before_text": "",
            "after_text": segments[0].get("text", "").strip()[:50]
        })
    
    # Добавляем паузу в конце если есть
    if segments and total_duration > 0:
        last_end = segments[-1].get("end", 0)
        if total_duration - last_end > 1.0:
            pauses.append({
                "start": last_end,
                "end": total_duration,
                "duration": total_duration - last_end,
                "before_speaker": segments[-1].get("speaker", "unknown"),
                "after_speaker": "silence",
                "before_text": segments[-1].get("text", "").strip()[-50:],
                "after_text": ""
            })
    
    return {
        "total_duration": total_duration,
        "speech_segments": len(segments),
        "pauses": pauses,
        "longest_pause": max(pauses, key=lambda x: x["duration"])["duration"] if pauses else 0
    }


def _get_pause_analysis_system_prompt() -> str:
    """Системный промпт для анализа пауз"""
    return """Ты эксперт по анализу разговоров между оператором и клиентом.
Твоя задача - проанализировать паузы в разговоре и определить:

1. ДЛИННЫЕ ПАУЗЫ (10+ секунд):
   - Причина: обдумывание, поиск информации, технические проблемы
   - Влияние на качество разговора
   - Кто инициировал паузу

2. HOLD РЕЖИМЫ (с музыкой):
   - Периоды, когда клиент поставлен на удержание
   - Причина постановки на Hold
   - Продолжительность ожидания

3. КРИТИЧЕСКИЕ МОМЕНТЫ:
   - Паузы после важных вопросов клиента
   - Неестественно долгие молчания
   - Паузы, которые могли испортить впечатление

4. РЕКОМЕНДАЦИИ:
   - Как можно было улучшить динамику разговора
   - Альтернативы длинным паузам

Отвечай строго в JSON формате."""


def _create_pause_analysis_prompt(pause_data: Dict, segments: List[Dict]) -> str:
    """Создает промпт для анализа пауз"""
    
    # Готовим данные о паузах для анализа
    significant_pauses = [p for p in pause_data["pauses"] if p["duration"] >= 3.0]
    long_pauses = [p for p in pause_data["pauses"] if p["duration"] >= 10.0]
    
    prompt = f"""Проанализируй паузы в разговоре между оператором и клиентом.

ОБЩАЯ ИНФОРМАЦИЯ:
- Общая длительность: {pause_data['total_duration']:.1f} секунд
- Всего речевых сегментов: {pause_data['speech_segments']}
- Всего пауз ≥3 сек: {len(significant_pauses)}
- Длинных пауз ≥10 сек: {len(long_pauses)}
- Самая длинная пауза: {pause_data['longest_pause']:.1f} секунд

ЗНАЧИТЕЛЬНЫЕ ПАУЗЫ (≥3 секунд):"""
    
    for i, pause in enumerate(significant_pauses[:10]):  # Ограничиваем до 10 пауз
        prompt += f"""
Пауза {i+1}:
  - Время: {pause['start']:.1f}s - {pause['end']:.1f}s ({pause['duration']:.1f}s)
  - До паузы ({pause['before_speaker']}): "{pause['before_text']}"
  - После паузы ({pause['after_speaker']}): "{pause['after_text']}"
"""
    
    prompt += """
КОНТЕКСТ РАЗГОВОРА (первые и последние сегменты):"""
    
    # Добавляем контекст начала разговора
    for seg in segments[:3]:
        prompt += f"""
  {seg.get('speaker', 'unknown')} ({seg.get('start', 0):.1f}s): "{seg.get('text', '')[:100]}"
"""
    
    prompt += "\n  ... (средняя часть разговора) ...\n"
    
    # Добавляем контекст конца разговора
    for seg in segments[-3:]:
        prompt += f"""
  {seg.get('speaker', 'unknown')} ({seg.get('start', 0):.1f}s): "{seg.get('text', '')[:100]}"
"""
    
    prompt += """

Проанализируй эти паузы и верни результат в точно таком JSON формате:
{
  "long_pauses": [
    {
      "start_time": число,
      "end_time": число, 
      "duration": число,
      "reason": "строка - причина паузы",
      "speaker_before": "строка",
      "speaker_after": "строка",
      "impact": "строка - влияние на разговор",
      "category": "thinking|searching|hold|technical|awkward"
    }
  ],
  "hold_periods": [
    {
      "start_time": число,
      "duration": число,
      "reason": "строка - причина Hold",
      "with_music": boolean
    }
  ],
  "conversation_flow": "строка - общая оценка динамики разговора",
  "recommendations": [
    "строка - рекомендация 1",
    "строка - рекомендация 2"
  ],
  "summary": {
    "total_pauses": число,
    "problematic_pauses": число,
    "overall_quality": "excellent|good|fair|poor"
  }
}"""
    
    return prompt


def _parse_llm_pause_response(llm_response: str, pause_data: Dict) -> Optional[PauseAnalysis]:
    """Парсит ответ LLM и создает объект PauseAnalysis"""
    
    try:
        # Извлекаем JSON из ответа LLM
        json_start = llm_response.find("{")
        json_end = llm_response.rfind("}") + 1
        
        if json_start == -1 or json_end == 0:
            logger.error("JSON не найден в ответе LLM")
            return None
        
        json_str = llm_response[json_start:json_end]
        response_data = json.loads(json_str)
        
        # Создаем объект результата
        analysis = PauseAnalysis()
        
        # Заполняем длинные паузы
        analysis.long_pauses = response_data.get("long_pauses", [])
        
        # Заполняем Hold периоды
        analysis.hold_periods = response_data.get("hold_periods", [])
        
        # Общая оценка
        analysis.conversation_flow = response_data.get("conversation_flow", "")
        analysis.recommendations = response_data.get("recommendations", [])
        
        # Подсчитываем статистику
        summary = response_data.get("summary", {})
        analysis.total_pauses = summary.get("total_pauses", len(pause_data.get("pauses", [])))
        
        # Добавляем метаданные
        analysis.analysis_metadata = {
            "analyzed_at": datetime.utcnow().isoformat(),
            "total_duration": pause_data.get("total_duration", 0),
            "speech_segments": pause_data.get("speech_segments", 0),
            "longest_pause": pause_data.get("longest_pause", 0),
            "overall_quality": summary.get("overall_quality", "unknown"),
            "problematic_pauses": summary.get("problematic_pauses", 0)
        }
        
        # Периоды тишины (все паузы, которые не Hold)
        all_pauses = pause_data.get("pauses", [])
        hold_times = [(h["start_time"], h["start_time"] + h["duration"]) for h in analysis.hold_periods]
        
        analysis.silence_periods = []
        for pause in all_pauses:
            # Проверяем, не пересекается ли пауза с Hold периодом
            is_hold = any(
                pause["start"] >= h_start and pause["end"] <= h_end 
                for h_start, h_end in hold_times
            )
            
            if not is_hold and pause["duration"] >= 3.0:
                analysis.silence_periods.append({
                    "start_time": pause["start"],
                    "end_time": pause["end"],
                    "duration": pause["duration"],
                    "context": f"После: {pause['before_text']} | Перед: {pause['after_text']}"
                })
        
        logger.info(f"Успешно распарсен анализ пауз: {len(analysis.long_pauses)} длинных пауз, {len(analysis.hold_periods)} Hold периодов")
        return analysis
        
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка парсинга JSON от LLM: {str(e)}")
        logger.error(f"Ответ LLM: {llm_response[:500]}...")
        return None
    except Exception as e:
        logger.error(f"Ошибка обработки ответа LLM: {str(e)}")
        return None


async def format_pause_analysis_for_storage(analysis: PauseAnalysis) -> Dict:
    """Форматирует результат анализа пауз для сохранения в БД"""
    
    return {
        "pause_analysis": {
            "total_pauses": analysis.total_pauses,
            "long_pauses": analysis.long_pauses,
            "hold_periods": analysis.hold_periods,
            "silence_periods": analysis.silence_periods,
            "conversation_flow": analysis.conversation_flow,
            "recommendations": analysis.recommendations,
            "metadata": analysis.analysis_metadata
        },
        "analysis_type": "pause_analysis",
        "analysis_version": "1.0",
        "analyzed_at": datetime.utcnow().isoformat()
    }