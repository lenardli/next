import json
import time
import aiohttp
from typing import Tuple, Dict, Any
from app.core.config import settings
from app.schemas.transcription import WhisperXResponse, WhisperXSegment
import logging

logger = logging.getLogger(__name__)


async def transcribe_audio(audio_url: str, local_file_path: str) -> Tuple[WhisperXResponse, str]:
    """
    Отправляет аудиофайл на транскрибацию в WhisperX
    
    Returns:
        Tuple[WhisperXResponse, error_message]
    """
    try:
        start_time = time.time()
        
        # Подготавливаем данные для WhisperX API
        payload = {
            "audio_url": audio_url,
            "url_path": local_file_path
        }
        
        logger.info(f"Отправляем запрос к WhisperX для {audio_url}")
        
        # Отправляем запрос к WhisperX API
        async with aiohttp.ClientSession() as session:
            async with session.post(
                settings.whisperx_api_url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=1000)  # 1000 секунд timeout
            ) as response:
                
                if response.status != 200:
                    error_msg = f"WhisperX API вернул ошибку: HTTP {response.status}"
                    logger.error(error_msg)
                    return None, error_msg
                
                response.raise_for_status()
                
                # Получаем и парсим ответ
                response_text = await response.text()
                response_data = json.loads(response_text)
                
                processing_time = time.time() - start_time
                logger.info(f"Ответ от WhisperX для {audio_url}: статус {response.status}, время {processing_time:.2f}с")
                
                # Извлекаем данные из ответа
                text = response_data.get("text", "")
                result_data = response_data.get("result", [])
                duration = response_data.get("duration", 0.0)
                
                logger.info(f"Текст для {audio_url}: {text[:100]}...")
                logger.info(f"Результат для {audio_url}: {len(result_data)} сегментов")
                logger.info(f"Длительность для {audio_url}: {duration:.2f} сек")
                
                # Преобразуем результат в наши модели
                segments = []
                for segment_data in result_data:
                    try:
                        segment = WhisperXSegment(
                            speaker=segment_data.get("speaker", "UNKNOWN"),
                            text=segment_data.get("text", ""),
                            start=float(segment_data.get("start", 0.0)),
                            end=float(segment_data.get("end", 0.0))
                        )
                        segments.append(segment)
                    except Exception as e:
                        logger.warning(f"Ошибка обработки сегмента {segment_data}: {str(e)}")
                        continue
                
                # Создаем объект ответа
                whisperx_response = WhisperXResponse(
                    text=text,
                    result=segments,
                    duration=duration
                )
                
                logger.info(f"Транскрибация завершена для {audio_url}: {len(segments)} сегментов")
                return whisperx_response, ""
                
    except aiohttp.ClientError as e:
        error_msg = f"Ошибка сети при обращении к WhisperX: {str(e)}"
        logger.error(error_msg)
        return None, error_msg
    except json.JSONDecodeError as e:
        error_msg = f"Ошибка парсинга ответа от WhisperX: {str(e)}"
        logger.error(error_msg)
        return None, error_msg
    except Exception as e:
        error_msg = f"Неожиданная ошибка при транскрибации: {str(e)}"
        logger.error(error_msg)
        return None, error_msg


def format_transcription_with_timestamps(segments: list) -> str:
    """
    Форматирует сегменты с временными метками
    
    Формат: MM:SS Спикер: текст
    """
    formatted_lines = []
    
    for segment in segments:
        # Конвертируем секунды в MM:SS формат
        minutes = int(segment.start // 60)
        seconds = int(segment.start % 60)
        timestamp = f"{minutes:02d}:{seconds:02d}"
        
        # Определяем роль спикера (пока простая логика)
        speaker_role = "Оператор" if segment.speaker == "SPEAKER_00" else "Клиент"
        
        formatted_line = f"{timestamp} {speaker_role}: {segment.text.strip()}"
        formatted_lines.append(formatted_line)
    
    return "\n".join(formatted_lines)


def analyze_speakers(segments: list) -> Dict[str, Any]:
    """
    Анализирует спикеров в разговоре
    
    Returns:
        Dict с информацией о спикерах
    """
    speaker_stats = {}
    total_duration = 0
    
    for segment in segments:
        speaker = segment.speaker
        duration = segment.end - segment.start
        text_length = len(segment.text.strip())
        
        if speaker not in speaker_stats:
            speaker_stats[speaker] = {
                "total_time": 0,
                "segments_count": 0,
                "total_words": 0,
                "role": "Оператор" if speaker == "SPEAKER_00" else "Клиент"
            }
        
        speaker_stats[speaker]["total_time"] += duration
        speaker_stats[speaker]["segments_count"] += 1
        speaker_stats[speaker]["total_words"] += len(segment.text.split())
        total_duration += duration
    
    # Добавляем процентное соотношение времени говорения
    for speaker in speaker_stats:
        if total_duration > 0:
            speaker_stats[speaker]["time_percentage"] = (
                speaker_stats[speaker]["total_time"] / total_duration * 100
            )
        else:
            speaker_stats[speaker]["time_percentage"] = 0
    
    return {
        "speakers": speaker_stats,
        "total_duration": total_duration,
        "total_segments": len(segments)
    }