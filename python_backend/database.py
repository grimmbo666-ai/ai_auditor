"""
База данных для сохранения истории проверок
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import json
import os

Base = declarative_base()

class AuditReport(Base):
    """Модель отчёта"""
    __tablename__ = 'audit_reports'
    
    id = Column(Integer, primary_key=True)
    file_name = Column(String(255), nullable=False)
    quality_score = Column(Float, nullable=False)
    total_issues = Column(Integer, nullable=False)
    critical_count = Column(Integer, nullable=False)
    warning_count = Column(Integer, nullable=False)
    info_count = Column(Integer, nullable=False)
    issues_json = Column(Text, nullable=False)  # JSON строка
    created_at = Column(DateTime, default=datetime.now)
    
    def to_dict(self):
        return {
            'id': self.id,
            'file_name': self.file_name,
            'quality_score': self.quality_score,
            'total_issues': self.total_issues,
            'critical_count': self.critical_count,
            'warning_count': self.warning_count,
            'info_count': self.info_count,
            'issues': json.loads(self.issues_json) if self.issues_json else [],
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

# Создаём базу данных
DATABASE_URL = "sqlite:///./auditor.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Инициализация БД"""
    Base.metadata.create_all(bind=engine)
    print("✅ База данных инициализирована")

def get_db():
    """Получение сессии БД"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

