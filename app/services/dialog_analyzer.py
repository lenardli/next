import json
from typing import Dict, Any, List, Tuple
from app.services.llm_service import call_llm, create_dialog_analysis_prompt, create_role_identification_prompt, create_summary_prompt
from app.schemas.analysis import DialogAnalysisResult, DialogRole, DialogSummary
import logging

logger = logging.getLogger(__name__)


async def analyze_dialog_structure(whisperx_result: Dict[str, Any]) -> Tuple[DialogAnalysisResult, str]:
    """
    Анализирует структуру диалога с помощью LLM
    
    Args:
        whisperx_result: Результат от WhisperX с сегментами диалога
        
    Returns:
        Tuple[DialogAnalysisResult, error_message]
    """
    try:
        # Извлекаем сегменты диалога
        segments = whisperx_result.get("result", [])
        if not segments:
            return None, "Нет сегментов для анализа"
        
        # Форматируем диалог для LLM
        formatted_dialog = format_dialog_for_analysis(segments)
        
        # Создаем промпт для анализа
        system_prompt = create_dialog_analysis_prompt()
        
        # Вызываем LLM
        llm_response, error = await call_llm(system_prompt, formatted_dialog)
        if error:
            return None, f"Ошибка LLM: {error}"
        
        # Парсим ответ LLM
        analysis_result = parse_llm_analysis_response(llm_response)
        if not analysis_result:
            return None, "Не удалось распарсить ответ LLM"
        
        # Создаем структурированный диалог
        structured_dialog = create_structured_dialog(segments, analysis_result["roles"])
        
        # Формируем финальный результат
        result = DialogAnalysisResult(
            roles=[
                DialogRole(
                    speaker_id=role["speaker_id"],
                    role=role["role"],
                    confidence=role["confidence"],
                    reasoning=role["reasoning"]
                )
                for role in analysis_result["roles"]
            ],
            summary=DialogSummary(**analysis_result["summary"]),
            structured_dialog=structured_dialog,
            analysis_metadata={
                "total_segments": len(segments),
                "analysis_version": "1.0",
                "llm_model": "local"
            }
        )
        
        logger.info(f"Анализ диалога завершен: {len(segments)} сегментов, {len(analysis_result['roles'])} ролей")
        return result, ""
        
    except Exception as e:
        error_msg = f"Ошибка анализа диалога: {str(e)}"
        logger.error(error_msg)
        return None, error_msg


def format_dialog_for_analysis(segments: List[Dict]) -> str:
    """Форматирует сегменты диалога для анализа LLM"""
    formatted_lines = []
    
    for segment in segments:
        speaker = segment.get("speaker", "UNKNOWN")
        text = segment.get("text", "").strip()
        start = segment.get("start", 0)
        
        # Форматируем время в MM:SS
        minutes = int(start // 60)
        seconds = int(start % 60)
        timestamp = f"{minutes:02d}:{seconds:02d}"
        
        if text:
            formatted_lines.append(f"{timestamp} {speaker}: {text}")
    
    return "\n".join(formatted_lines)


def parse_llm_analysis_response(llm_response: str) -> Dict[str, Any]:
    """Парсит ответ LLM в структурированный формат"""
    try:
        # Пытаемся извлечь JSON из ответа
        response_text = llm_response.strip()
        
        # Ищем JSON блок в ответе
        start_idx = response_text.find("{")
        end_idx = response_text.rfind("}") + 1
        
        if start_idx >= 0 and end_idx > start_idx:
            json_text = response_text[start_idx:end_idx]
            return json.loads(json_text)
        
        # Если JSON не найден, пытаемся парсить весь ответ
        return json.loads(response_text)
        
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка парсинга JSON от LLM: {str(e)}")
        logger.error(f"Ответ LLM: {llm_response}")
        
        # Возвращаем базовую структуру при ошибке парсинга
        return create_fallback_analysis(llm_response)
    except Exception as e:
        logger.error(f"Неожиданная ошибка парсинга ответа LLM: {str(e)}")
        return create_fallback_analysis(llm_response)


def create_fallback_analysis(llm_response: str) -> Dict[str, Any]:
    """Создает базовый анализ при ошибке парсинга"""
    return {
        "roles": [
            {
                "speaker_id": "SPEAKER_00",
                "role": "operator",
                "confidence": 0.5,
                "reasoning": "Определено по умолчанию"
            },
            {
                "speaker_id": "SPEAKER_01", 
                "role": "client",
                "confidence": 0.5,
                "reasoning": "Определено по умолчанию"
            }
        ],
        "summary": {
            "brief_summary": "Диалог между оператором и клиентом (анализ выполнен с ограниченной точностью)",
            "key_topics": ["общение", "поддержка"],
            "client_request": "Запрос клиента не удалось определить точно",
            "operator_response": "Ответ оператора не удалось определить точно",
            "resolution_status": "не определено"
        }
    }


def create_structured_dialog(segments: List[Dict], roles: List[Dict]) -> List[Dict[str, Any]]:
    """Создает структурированный диалог с определенными ролями"""
    
    # Создаем маппинг speaker_id -> role
    role_mapping = {role["speaker_id"]: role["role"] for role in roles}
    
    structured = []
    for segment in segments:
        speaker_id = segment.get("speaker", "UNKNOWN")
        role = role_mapping.get(speaker_id, "unknown")
        
        # Определяем удобочитаемое имя роли
        display_role = "Оператор" if role == "operator" else "Клиент" if role == "client" else "Неизвестно"
        
        structured_segment = {
            "speaker_id": speaker_id,
            "role": role,
            "display_role": display_role,
            "text": segment.get("text", "").strip(),
            "start": segment.get("start", 0),
            "end": segment.get("end", 0),
            "timestamp": format_timestamp(segment.get("start", 0))
        }
        
        structured.append(structured_segment)
    
    return structured


def format_timestamp(seconds: float) -> str:
    """Форматирует секунды в MM:SS формат"""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes:02d}:{secs:02d}"


async def generate_conversation_summary(whisperx_result: Dict[str, Any]) -> Tuple[str, str]:
    """
    Генерирует краткое саммари разговора
    
    Returns:
        Tuple[summary_text, error_message]
    """
    try:
        segments = whisperx_result.get("result", [])
        if not segments:
            return "", "Нет сегментов для создания саммари"
        
        # Форматируем диалог
        formatted_dialog = format_dialog_for_analysis(segments)
        
        # Создаем промпт для саммари
        system_prompt = create_summary_prompt()
        
        # Вызываем LLM
        summary, error = await call_llm(system_prompt, formatted_dialog)
        if error:
            return "", f"Ошибка генерации саммари: {error}"
        
        logger.info("Саммари разговора создано успешно")
        return summary.strip(), ""
        
    except Exception as e:
        error_msg = f"Ошибка создания саммари: {str(e)}"
        logger.error(error_msg)
        return "", error_msg


async def identify_speaker_roles(whisperx_result: Dict[str, Any]) -> Tuple[List[Dict], str]:
    """
    Определяет роли спикеров в диалоге
    
    Returns:
        Tuple[roles_list, error_message]
    """
    try:
        segments = whisperx_result.get("result", [])
        if not segments:
            return [], "Нет сегментов для определения ролей"
        
        # Форматируем диалог
        formatted_dialog = format_dialog_for_analysis(segments)
        
        # Создаем промпт для определения ролей
        system_prompt = create_role_identification_prompt()
        
        # Вызываем LLM
        llm_response, error = await call_llm(system_prompt, formatted_dialog)
        if error:
            return [], f"Ошибка определения ролей: {error}"
        
        # Парсим ответ
        try:
            response_data = json.loads(llm_response)
            roles = response_data.get("roles", [])
            logger.info(f"Определены роли для {len(roles)} спикеров")
            return roles, ""
        except json.JSONDecodeError:
            logger.error("Не удалось распарсить ответ LLM для ролей")
            return create_fallback_roles(segments), ""
            
    except Exception as e:
        error_msg = f"Ошибка определения ролей: {str(e)}"
        logger.error(error_msg)
        return [], error_msg


def create_fallback_roles(segments: List[Dict]) -> List[Dict]:
    """Создает роли по умолчанию"""
    unique_speakers = list(set(seg.get("speaker", "UNKNOWN") for seg in segments))
    
    roles = []
    for i, speaker in enumerate(unique_speakers):
        role = "operator" if i == 0 else "client"  # Первый спикер = оператор
        roles.append({
            "speaker_id": speaker,
            "role": role,
            "confidence": 0.5,
            "reasoning": "Определено по умолчанию (первый спикер = оператор)"
        })
    
    return roles