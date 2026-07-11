from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
import uvicorn
from database import get_db, Student, LearningPath, Progress, get_student, get_or_create_learning_path
from models import (
    StudentCreate, StudentResponse, LearningPathResponse, ProgressUpdate, 
    ProgressResponse, MentorResponse, RiskAlertResponse, MentorsMatchResponse
)
from ai_engine import (
    generate_learning_path_ai, seed_mentors, match_mentors_ai, calculate_risk_alert
)
from typing import List
import json

app = FastAPI(title="LearnX API", version="1.0.0")

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def health_check():
    return {"status": "LearnX API is running!", "docs": "/docs"}

@app.post("/api/students", response_model=StudentResponse)
def create_student(student: StudentCreate, db: Session = Depends(get_db)):
    db_student = Student(
        **student.dict()
    )
    db.add(db_student)
    db.commit()
    db.refresh(db_student)
    db_student.weak_subjects = json.dumps(student.weak_subjects)
    db.commit()
    return db_student

@app.get("/api/students/{student_id}", response_model=StudentResponse)
def get_student_profile(student_id: int, db: Session = Depends(get_db)):
    student = get_student(db, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    student.weak_subjects = json.loads(student.weak_subjects)
    return student

@app.post("/api/learning-path/generate")
def generate_path(student_id: int = Query(..., description="Student ID"), db: Session = Depends(get_db)):
    student = get_student(db, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    student_data = {
        "year": student.year,
        "weak_subjects": json.loads(student.weak_subjects),
        "goal": student.goal
    }
    
    week_plan_dict = generate_learning_path_ai(student_data)
    week_plan_json = json.dumps(week_plan_dict)
    
    lp = get_or_create_learning_path(db, student_id, week_plan_json)
    
    # Create progress entries for all topics
    all_topics = []
    for week_topics in week_plan_dict.values():
        all_topics.extend(week_topics)
    
    for topic in all_topics:
        existing = db.query(Progress).filter(Progress.student_id == student_id, Progress.topic_name == topic).first()
        if not existing:
            progress = Progress(student_id=student_id, topic_name=topic)
            db.add(progress)
    
    db.commit()
    return {"message": "Learning path generated", "path_id": lp.id}

@app.get("/api/learning-path/{student_id}", response_model=LearningPathResponse)
def get_learning_path(student_id: int, db: Session = Depends(get_db)):
    lp = get_learning_path(db, student_id)
    if not lp:
        raise HTTPException(status_code=404, detail="No learning path found")
    return {
        "id": lp.id,
        "student_id": lp.student_id,
        "week_plan": json.loads(lp.week_plan),
        "progress": lp.progress
    }

@app.post("/api/progress/update")
def update_progress(update: ProgressUpdate, db: Session = Depends(get_db)):
    progress = db.query(Progress).filter(
        Progress.student_id == update.student_id, 
        Progress.topic_name == update.topic_name
    ).first()
    
    if not progress:
        raise HTTPException(status_code=404, detail="Progress entry not found")
    
    progress.is_completed = update.is_completed
    if update.is_completed:
        progress.completed_date = datetime.utcnow()
    
    # Update learning path progress
    lp = get_learning_path(db, update.student_id)
    if lp:
        all_progress = db.query(Progress).filter(Progress.student_id == update.student_id).all()
        total = len(all_progress)
        completed = len([p for p in all_progress if p.is_completed])
        lp.progress = (completed / total * 100) if total > 0 else 0.0
    
    db.commit()
    return {"message": "Progress updated"}

@app.get("/api/progress/{student_id}", response_model=List[ProgressResponse])
def get_progress(student_id: int, db: Session = Depends(get_db)):
    items = db.query(Progress).filter(Progress.student_id == student_id).all()
    return items

@app.get("/api/mentors/{student_id}", response_model=List[Dict])
def get_matched_mentors(student_id: int, db: Session = Depends(get_db)):
    student = get_student(db, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    weak_subjects = json.loads(student.weak_subjects)
    matches = match_mentors_ai(weak_subjects, db)
    return matches

@app.get("/api/risk-alert/{student_id}", response_model=Dict[str, str])
def get_risk_alert(student_id: int, db: Session = Depends(get_db)):
    return calculate_risk_alert(student_id, db)

@app.post("/api/mentors/seed")
def seed_demo_data(db: Session = Depends(get_db)):
    seed_mentors(db)
    return {"message": "Demo mentors seeded"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

