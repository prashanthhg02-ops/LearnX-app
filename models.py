from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime

class StudentCreate(BaseModel):
    name: str
    email: str
    year: int
    goal: str
    weak_subjects: List[str]

class StudentResponse(BaseModel):
    id: int
    name: str
    email: str
    year: int
    goal: str
    weak_subjects: List[str]
    created_at: datetime

    class Config:
        from_attributes = True

class LearningPathResponse(BaseModel):
    id: int
    student_id: int
    week_plan: Dict[str, List[str]]
    progress: float

class ProgressUpdate(BaseModel):
    student_id: int
    topic_name: str
    is_completed: bool

class ProgressResponse(BaseModel):
    id: int
    student_id: int
    topic_name: str
    is_completed: bool
    completed_date: Optional[datetime] = None

    class Config:
        from_attributes = True

class MentorResponse(BaseModel):
    id: int
    name: str
    expertise: List[str]
    availability: str
    rating: float
    email: str

    class Config:
        from_attributes = True

class RiskAlertResponse(BaseModel):
    risk_level: str  # "HIGH", "MEDIUM", "LOW"
    message: str
    recommended_action: str

class MentorsMatchResponse(BaseModel):
    matched_mentors: List[MentorResponse]

