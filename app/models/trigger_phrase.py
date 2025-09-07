from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class TriggerType(enum.Enum):
    """Типы триггер-фраз"""
    EMPLOYEE_NEGATIVE = "employee_negative"      # Негативные фразы сотрудника
    EMPLOYEE_UNWILLING = "employee_unwilling"    # Нежелание помочь
    EMPLOYEE_INTERRUPT = "employee_interrupt"    # Перебивание клиента
    CLIENT_COMPLAINT = "client_complaint"        # Жалобы клиента
    CLIENT_THREAT = "client_threat"              # Угрозы клиента
    CLIENT_CONFUSION = "client_confusion"        # Непонимание клиента
    CLIENT_GRATITUDE = "client_gratitude"        # Благодарность клиента
    CLIENT_FRUSTRATION = "client_frustration"    # Фрустрация клиента


class SeverityLevel(enum.Enum):
    """Уровни серьезности триггеров"""
    LOW = "low"          # Незначительный
    MEDIUM = "medium"    # Средний
    HIGH = "high"        # Высокий
    CRITICAL = "critical"  # Критический


class TriggerPhrase(Base):
    """Модель для хранения триггер-фраз для анализа тональности"""
    
    __tablename__ = "trigger_phrases"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Основная информация о триггере
    phrase = Column(String(500), nullable=False, index=True)
    description = Column(Text, nullable=True)
    trigger_type = Column(Enum(TriggerType), nullable=False, index=True)
    severity = Column(Enum(SeverityLevel), nullable=False, default=SeverityLevel.MEDIUM)
    
    # Контекстная информация
    context_keywords = Column(Text, nullable=True)  # JSON строка с ключевыми словами
    typical_responses = Column(Text, nullable=True)  # JSON строка с типичными ответами
    
    # Настройки обнаружения
    exact_match = Column(Boolean, default=False)  # Точное совпадение или частичное
    case_sensitive = Column(Boolean, default=False)  # Чувствительность к регистру
    is_active = Column(Boolean, default=True, index=True)  # Активен ли триггер
    
    # Метаданные
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(String(100), nullable=True)  # Кто добавил триггер
    
    # Статистика использования
    detection_count = Column(Integer, default=0)  # Сколько раз был обнаружен
    last_detected = Column(DateTime(timezone=True), nullable=True)
    
    def __repr__(self):
        return f"<TriggerPhrase(id={self.id}, type={self.trigger_type.value}, phrase='{self.phrase[:50]}...')>"