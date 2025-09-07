from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, Boolean, Float, JSON, func
from app.core.database import Base


class Conversation(Base):
    __tablename__ = "conversations"
    
    id = Column(Integer, primary_key=True, index=True)
    audio_url = Column(String(500))
    local_file_path = Column(String(255))
    upload_timestamp = Column(TIMESTAMP, server_default=func.now())
    duration_seconds = Column(Float)
    status = Column(String(50), default="uploaded")  # uploaded, transcribing, analyzing, completed
    
    # Результаты анализа
    transcription_text = Column(Text)
    summary_text = Column(Text)
    pause_analysis = Column(JSON)
    sentiment_analysis = Column(JSON)
    whisperx_result = Column(JSON)  # исходный результат от WhisperX
    
    # Финальные результаты
    final_analysis = Column(JSON)
    webhook_sent = Column(Boolean, default=False)
    webhook_url = Column(String(500))
    
    created_at = Column(TIMESTAMP, server_default=func.now())
    completed_at = Column(TIMESTAMP)