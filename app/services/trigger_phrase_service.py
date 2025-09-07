import json
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.models.trigger_phrase import TriggerPhrase, TriggerType, SeverityLevel
from app.core.database import AsyncSessionLocal
import logging

logger = logging.getLogger(__name__)


class TriggerPhraseService:
    """Сервис для управления триггер-фразами"""
    
    def __init__(self):
        self._cache = {}  # Кэш для часто используемых фраз
    
    async def get_active_triggers(self, trigger_types: List[TriggerType] = None) -> List[TriggerPhrase]:
        """Получает активные триггер-фразы"""
        async with AsyncSessionLocal() as db:
            query = select(TriggerPhrase).where(TriggerPhrase.is_active == True)
            
            if trigger_types:
                query = query.where(TriggerPhrase.trigger_type.in_(trigger_types))
            
            result = await db.execute(query)
            return result.scalars().all()
    
    async def search_triggers_in_text(self, text: str, speaker_type: str = "unknown") -> List[Dict]:
        """Ищет триггер-фразы в тексте"""
        text_lower = text.lower()
        found_triggers = []
        
        # Определяем релевантные типы триггеров по типу говорящего
        if speaker_type == "employee":
            relevant_types = [
                TriggerType.EMPLOYEE_NEGATIVE,
                TriggerType.EMPLOYEE_UNWILLING, 
                TriggerType.EMPLOYEE_INTERRUPT
            ]
        elif speaker_type == "client":
            relevant_types = [
                TriggerType.CLIENT_COMPLAINT,
                TriggerType.CLIENT_THREAT,
                TriggerType.CLIENT_CONFUSION,
                TriggerType.CLIENT_GRATITUDE,
                TriggerType.CLIENT_FRUSTRATION
            ]
        else:
            relevant_types = list(TriggerType)  # Все типы
        
        triggers = await self.get_active_triggers(relevant_types)
        
        for trigger in triggers:
            if self._is_trigger_match(text_lower, trigger):
                # Обновляем статистику обнаружения
                await self._update_detection_stats(trigger.id)
                
                found_triggers.append({
                    "trigger_id": trigger.id,
                    "phrase": trigger.phrase,
                    "type": trigger.trigger_type.value,
                    "severity": trigger.severity.value,
                    "description": trigger.description,
                    "context_position": text_lower.find(trigger.phrase.lower())
                })
        
        return found_triggers
    
    def _is_trigger_match(self, text: str, trigger: TriggerPhrase) -> bool:
        """Проверяет, соответствует ли текст триггеру"""
        search_text = text if trigger.case_sensitive else text.lower()
        trigger_phrase = trigger.phrase if trigger.case_sensitive else trigger.phrase.lower()
        
        if trigger.exact_match:
            # Точное совпадение (как отдельное слово)
            import re
            pattern = r'\b' + re.escape(trigger_phrase) + r'\b'
            return bool(re.search(pattern, search_text))
        else:
            # Частичное совпадение
            return trigger_phrase in search_text
    
    async def _update_detection_stats(self, trigger_id: int):
        """Обновляет статистику обнаружения триггера"""
        try:
            async with AsyncSessionLocal() as db:
                trigger = await db.get(TriggerPhrase, trigger_id)
                if trigger:
                    trigger.detection_count = (trigger.detection_count or 0) + 1
                    from datetime import datetime
                    trigger.last_detected = datetime.utcnow()
                    await db.commit()
        except Exception as e:
            logger.error(f"Ошибка обновления статистики триггера {trigger_id}: {str(e)}")
    
    async def add_trigger_phrase(
        self, 
        phrase: str,
        trigger_type: TriggerType,
        severity: SeverityLevel = SeverityLevel.MEDIUM,
        description: str = None,
        exact_match: bool = False,
        case_sensitive: bool = False,
        context_keywords: List[str] = None,
        typical_responses: List[str] = None
    ) -> TriggerPhrase:
        """Добавляет новую триггер-фразу"""
        async with AsyncSessionLocal() as db:
            trigger = TriggerPhrase(
                phrase=phrase,
                description=description,
                trigger_type=trigger_type,
                severity=severity,
                exact_match=exact_match,
                case_sensitive=case_sensitive,
                context_keywords=json.dumps(context_keywords) if context_keywords else None,
                typical_responses=json.dumps(typical_responses) if typical_responses else None,
                is_active=True,
                detection_count=0
            )
            
            db.add(trigger)
            await db.commit()
            await db.refresh(trigger)
            
            logger.info(f"Добавлена триггер-фраза: {phrase} ({trigger_type.value})")
            return trigger


async def initialize_default_triggers():
    """Инициализирует базу данных стандартными триггер-фразами"""
    
    service = TriggerPhraseService()
    
    # Триггеры сотрудников (негативные)
    employee_negative_triggers = [
        ("я не знаю", TriggerType.EMPLOYEE_NEGATIVE, SeverityLevel.MEDIUM, "Сотрудник признается в незнании"),
        ("это не моя проблема", TriggerType.EMPLOYEE_NEGATIVE, SeverityLevel.HIGH, "Отказ от ответственности"),
        ("ничем не могу помочь", TriggerType.EMPLOYEE_NEGATIVE, SeverityLevel.HIGH, "Отказ помочь"),
        ("не мое дело", TriggerType.EMPLOYEE_NEGATIVE, SeverityLevel.MEDIUM, "Уклонение от ответственности"),
        ("мне все равно", TriggerType.EMPLOYEE_NEGATIVE, SeverityLevel.HIGH, "Безразличие к проблеме клиента"),
    ]
    
    # Триггеры сотрудников (нежелание помочь)
    employee_unwilling_triggers = [
        ("сами разбирайтесь", TriggerType.EMPLOYEE_UNWILLING, SeverityLevel.HIGH, "Отказ от помощи"),
        ("это ваши проблемы", TriggerType.EMPLOYEE_UNWILLING, SeverityLevel.HIGH, "Перекладывание ответственности"),
        ("не могу", TriggerType.EMPLOYEE_UNWILLING, SeverityLevel.MEDIUM, "Отказ без объяснения причин"),
        ("невозможно", TriggerType.EMPLOYEE_UNWILLING, SeverityLevel.MEDIUM, "Категорический отказ"),
        ("у нас так не принято", TriggerType.EMPLOYEE_UNWILLING, SeverityLevel.MEDIUM, "Ссылка на правила без решения"),
    ]
    
    # Триггеры сотрудников (перебивание)
    employee_interrupt_triggers = [
        ("да, но", TriggerType.EMPLOYEE_INTERRUPT, SeverityLevel.LOW, "Перебивание с возражением"),
        ("подождите", TriggerType.EMPLOYEE_INTERRUPT, SeverityLevel.LOW, "Остановка речи клиента"),
        ("стоп", TriggerType.EMPLOYEE_INTERRUPT, SeverityLevel.MEDIUM, "Грубое прерывание"),
        ("не говорите", TriggerType.EMPLOYEE_INTERRUPT, SeverityLevel.HIGH, "Запрет на речь"),
    ]
    
    # Триггеры клиентов (жалобы)
    client_complaint_triggers = [
        ("я недоволен", TriggerType.CLIENT_COMPLAINT, SeverityLevel.MEDIUM, "Прямое выражение недовольства"),
        ("это ужасно", TriggerType.CLIENT_COMPLAINT, SeverityLevel.HIGH, "Сильное недовольство"),
        ("плохое обслуживание", TriggerType.CLIENT_COMPLAINT, SeverityLevel.HIGH, "Жалоба на качество"),
        ("хочу жаловаться", TriggerType.CLIENT_COMPLAINT, SeverityLevel.HIGH, "Намерение пожаловаться"),
        ("неприемлемо", TriggerType.CLIENT_COMPLAINT, SeverityLevel.MEDIUM, "Отрицательная оценка"),
        ("возмутительно", TriggerType.CLIENT_COMPLAINT, SeverityLevel.HIGH, "Сильное возмущение"),
    ]
    
    # Триггеры клиентов (угрозы)
    client_threat_triggers = [
        ("подам в суд", TriggerType.CLIENT_THREAT, SeverityLevel.CRITICAL, "Угроза судебным разбирательством"),
        ("обращусь в прокуратуру", TriggerType.CLIENT_THREAT, SeverityLevel.CRITICAL, "Угроза государственными органами"),
        ("напишу в роспотребнадзор", TriggerType.CLIENT_THREAT, SeverityLevel.HIGH, "Угроза надзорными органами"),
        ("расскажу всем", TriggerType.CLIENT_THREAT, SeverityLevel.MEDIUM, "Угроза репутации"),
        ("вы пожалеете", TriggerType.CLIENT_THREAT, SeverityLevel.HIGH, "Прямая угроза"),
    ]
    
    # Триггеры клиентов (непонимание)
    client_confusion_triggers = [
        ("не понимаю", TriggerType.CLIENT_CONFUSION, SeverityLevel.LOW, "Прямое выражение непонимания"),
        ("объясните проще", TriggerType.CLIENT_CONFUSION, SeverityLevel.LOW, "Просьба о разъяснении"),
        ("что это значит", TriggerType.CLIENT_CONFUSION, SeverityLevel.LOW, "Запрос пояснений"),
        ("я запутался", TriggerType.CLIENT_CONFUSION, SeverityLevel.MEDIUM, "Состояние растерянности"),
        ("слишком сложно", TriggerType.CLIENT_CONFUSION, SeverityLevel.MEDIUM, "Сложность для понимания"),
    ]
    
    # Триггеры клиентов (благодарность)
    client_gratitude_triggers = [
        ("спасибо", TriggerType.CLIENT_GRATITUDE, SeverityLevel.LOW, "Выражение благодарности"),
        ("большое спасибо", TriggerType.CLIENT_GRATITUDE, SeverityLevel.LOW, "Усиленная благодарность"),
        ("очень помогли", TriggerType.CLIENT_GRATITUDE, SeverityLevel.LOW, "Признательность за помощь"),
        ("отличный сервис", TriggerType.CLIENT_GRATITUDE, SeverityLevel.LOW, "Похвала качеству"),
        ("вы молодец", TriggerType.CLIENT_GRATITUDE, SeverityLevel.LOW, "Личная благодарность сотруднику"),
    ]
    
    # Триггеры клиентов (фрустрация)
    client_frustration_triggers = [
        ("это бесит", TriggerType.CLIENT_FRUSTRATION, SeverityLevel.HIGH, "Выражение раздражения"),
        ("надоело", TriggerType.CLIENT_FRUSTRATION, SeverityLevel.MEDIUM, "Усталость от проблемы"),
        ("замучили", TriggerType.CLIENT_FRUSTRATION, SeverityLevel.HIGH, "Сильное раздражение"),
        ("сколько можно", TriggerType.CLIENT_FRUSTRATION, SeverityLevel.MEDIUM, "Нетерпение"),
        ("достали", TriggerType.CLIENT_FRUSTRATION, SeverityLevel.HIGH, "Крайнее раздражение"),
    ]
    
    # Объединяем все триггеры
    all_triggers = (
        employee_negative_triggers + employee_unwilling_triggers + 
        employee_interrupt_triggers + client_complaint_triggers +
        client_threat_triggers + client_confusion_triggers +
        client_gratitude_triggers + client_frustration_triggers
    )
    
    logger.info(f"Инициализация {len(all_triggers)} стандартных триггер-фраз...")
    
    try:
        for phrase, trigger_type, severity, description in all_triggers:
            await service.add_trigger_phrase(
                phrase=phrase,
                trigger_type=trigger_type,
                severity=severity,
                description=description,
                exact_match=False,
                case_sensitive=False
            )
        
        logger.info("Инициализация триггер-фраз завершена успешно")
        
    except Exception as e:
        logger.error(f"Ошибка инициализации триггер-фраз: {str(e)}")
        raise


# Глобальный экземпляр сервиса
trigger_service = TriggerPhraseService()