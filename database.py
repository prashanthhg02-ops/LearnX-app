from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime
from typing import List
import json

SQLALCHEMY_DATABASE_URL = "sqlite:///./learnx.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    year = Column(Integer)
    goal = Column(Text)
    weak_subjects = Column(Text)  # JSON string
    created_at = Column(DateTime, default=datetime.utcnow)

class LearningPath(Base):
    __tablename__ = "learning_paths"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    week_plan = Column(Text)  # JSON string
    progress = Column(Float, default=0.0)

class Progress(Base):
    __tablename__ = "progress"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    topic_name = Column(String)
    is_completed = Column(Boolean, default=False)
    completed_date = Column(DateTime, nullable=True)

class Mentor(Base):
    __tablename__ = "mentors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    expertise = Column(Text)  # JSON string
    availability = Column(String)
    rating = Column(Float)
    email = Column(String)

# Create tables
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_student(db: Session, student_id: int):
    return db.query(Student).filter(Student.id == student_id).first()

def get_learning_path(db: Session, student_id: int):
    return db.query(LearningPath).filter(LearningPath.student_id == student_id).first()

def get_or_create_learning_path(db: Session, student_id: int, week_plan: str):
    lp = get_learning_path(db, student_id)
    if lp is None:
        lp = LearningPath(student_id=student_id, week_plan=week_plan)
        db.add(lp)
        db.commit()
        db.refresh(lp)
    return lp

