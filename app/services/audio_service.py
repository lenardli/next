import os
import aiohttp
import aiofiles
from urllib.parse import urlparse
from pathlib import Path
from typing import Tuple
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

# Поддерживаемые форматы аудио
SUPPORTED_AUDIO_FORMATS = {'.mp3', '.wav', '.m4a', '.flac', '.aac', '.ogg'}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB


async def download_audio_file(audio_url: str) -> Tuple[str, str]:
    """
    Скачивает аудиофайл по URL в локальную папку
    
    Returns:
        Tuple[local_file_path, error_message]
    """
    try:
        # Создаем директории если не существуют
        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(exist_ok=True)
        
        temp_dir = Path(settings.temp_dir)
        temp_dir.mkdir(exist_ok=True)
        
        # Парсим URL для получения имени файла
        parsed_url = urlparse(audio_url)
        file_name = os.path.basename(parsed_url.path)
        
        # Если имя файла пустое, генерируем его
        if not file_name or '.' not in file_name:
            file_name = f"audio_{hash(audio_url) % 10000}.mp3"
        
        # Проверяем формат файла
        file_extension = Path(file_name).suffix.lower()
        if file_extension not in SUPPORTED_AUDIO_FORMATS:
            return "", f"Неподдерживаемый формат аудио: {file_extension}"
        
        # Путь для сохранения
        local_file_path = upload_dir / file_name
        
        # Скачиваем файл
        async with aiohttp.ClientSession() as session:
            async with session.get(audio_url) as response:
                if response.status != 200:
                    return "", f"Ошибка загрузки файла: HTTP {response.status}"
                
                # Проверяем размер файла
                content_length = response.headers.get('content-length')
                if content_length and int(content_length) > MAX_FILE_SIZE:
                    return "", f"Файл слишком большой: {content_length} байт"
                
                # Сохраняем файл
                async with aiofiles.open(local_file_path, 'wb') as f:
                    downloaded_size = 0
                    async for chunk in response.content.iter_chunked(8192):
                        downloaded_size += len(chunk)
                        if downloaded_size > MAX_FILE_SIZE:
                            # Удаляем частично загруженный файл
                            if local_file_path.exists():
                                local_file_path.unlink()
                            return "", f"Файл слишком большой: {downloaded_size} байт"
                        await f.write(chunk)
        
        # Дополнительная валидация размера
        if local_file_path.stat().st_size == 0:
            local_file_path.unlink()
            return "", "Загруженный файл пустой"
        
        logger.info(f"Файл успешно загружен: {local_file_path}")
        return str(local_file_path), ""
        
    except aiohttp.ClientError as e:
        return "", f"Ошибка сети при загрузке файла: {str(e)}"
    except Exception as e:
        return "", f"Неожиданная ошибка при загрузке файла: {str(e)}"


def cleanup_temp_files(file_path: str) -> None:
    """Удаляет временные файлы"""
    try:
        if os.path.exists(file_path):
            os.unlink(file_path)
            logger.info(f"Временный файл удален: {file_path}")
    except Exception as e:
        logger.error(f"Ошибка удаления временного файла {file_path}: {str(e)}")


def validate_audio_file(file_path: str) -> Tuple[bool, str]:
    """
    Валидирует аудиофайл
    
    Returns:
        Tuple[is_valid, error_message]
    """
    try:
        if not os.path.exists(file_path):
            return False, "Файл не найден"
        
        file_size = os.path.getsize(file_path)
        if file_size == 0:
            return False, "Файл пустой"
        
        if file_size > MAX_FILE_SIZE:
            return False, f"Файл слишком большой: {file_size} байт"
        
        # Проверяем расширение
        file_extension = Path(file_path).suffix.lower()
        if file_extension not in SUPPORTED_AUDIO_FORMATS:
            return False, f"Неподдерживаемый формат: {file_extension}"
        
        return True, ""
        
    except Exception as e:
        return False, f"Ошибка валидации файла: {str(e)}"