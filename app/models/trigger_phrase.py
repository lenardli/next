from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, func
from app.core.database import Base


class TriggerPhrase(Base):
    __tablename__ = "trigger_phrases"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(50))  # employee_negative, client_threat, etc.
    phrase_pattern = Column(String(255))
    tag_name = Column(String(100))
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP, server_default=func.now())