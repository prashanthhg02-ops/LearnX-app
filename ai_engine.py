import openai
import os
from typing import Dict, List, Any
import json
from sentence_transformers import SentenceTransformer, util
from dotenv import load_dotenv
from database import get_db, Student, LearningPath, Progress, Mentor
import numpy as np
from sqlalchemy.orm import Session

load_dotenv()

openai.api_key = os.getenv("OPENAI_API_KEY")

model = SentenceTransformer('all-MiniLM-L6-v2')

MENTORS_DEMO = [
    {
        "name": "Dr. Anjali Sharma",
        "expertise": ["DSA", "Algorithms", "C++"],
        "availability": "Mon/Wed/Fri",
        "rating": 4.8,
        "email": "anjali.sharma@university.edu"
    },
    {
        "name": "Prof. Rajesh Kumar",
        "expertise": ["Database", "SQL", "MongoDB"],
        "availability": "Tue/Thu",
        "rating": 4.6,
        "email": "rajesh.kumar@university.edu"
    },
    {
        "name": "Ms. Priya Verma",
        "expertise": ["Operating Systems", "C++", "System Design"],
        "availability": "Weekends",
        "rating": 4.9,
        "email": "priya.verma@university.edu"
    },
    {
        "name": "Dr. Amit Patel",
        "expertise": ["Machine Learning", "Python", "Data Science"],
        "availability": "Mon-Thu",
        "rating": 4.7,
        "email": "amit.patel@university.edu"
    },
    {
        "name": "Mr. Vikram Singh",
        "expertise": ["Web Development", "React", "Node.js"],
        "availability": "Fri-Sun",
        "rating": 4.8,
        "email": "vikram.singh@university.edu"
    },
    {
        "name": "Prof. Neha Gupta",
        "expertise": ["Computer Networks", "Cloud Computing"],
        "availability": "Mon/Tue/Wed",
        "rating": 4.5,
        "email": "neha.gupta@university.edu"
    }
]

def seed_mentors(db: Session):
    """Seed demo mentors if none exist"""
    if db.query(Mentor).count() == 0:
        for mentor_data in MENTORS_DEMO:
            mentor = Mentor(
                name=mentor_data["name"],
                expertise=json.dumps(mentor_data["expertise"]),
                availability=mentor_data["availability"],
                rating=mentor_data["rating"],
                email=mentor_data["email"]
            )
            db.add(mentor)
        db.commit()

def generate_learning_path_ai(student_data: Dict[str, Any]) -> Dict[str, List[str]]:
    """Generate personalized learning path using OpenAI"""
    try:
        weak_subjects_str = ", ".join(student_data["weak_subjects"])
        prompt = f"""
        Student in year {student_data['year']}, weak in [{weak_subjects_str}], goal is "{student_data['goal']}".

        Generate a 4-week personalized learning path with 3-4 topics per week.
        Focus on weak subjects first, then supporting topics.

        Return ONLY valid JSON:
        {{
            "week1": ["Topic 1", "Topic 2", "Topic 3"],
            "week2": ["Topic 1", "Topic 2", "Topic 3", "Topic 4"],
            "week3": ["Topic 1", "Topic 2", "Topic 3"],
            "week4": ["Topic 1", "Topic 2", "Topic 3"]
        }}
        """
        
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500
        )
        
        content = response.choices[0].message.content.strip()
        # Extract JSON from response
        start = content.find('{')
        end = content.rfind('}') + 1
        json_str = content[start:end]
        return json.loads(json_str)
        
    except Exception as e:
        print(f"OpenAI error: {e}")
        return generate_fallback_path(student_data)

def generate_fallback_path(student_data: Dict[str, Any]) -> Dict[str, List[str]]:
    """Rule-based fallback learning path"""
    weak_subjects = student_data["weak_subjects"]
    base_subjects = ["DSA", "OS", "DBMS", "CN", "ML", "Web", "Cloud", "Aptitude"]
    
    path = {
        "week1": [f"Basics of {s}" for s in weak_subjects[:3]],
        "week2": [f"Intermediate {s}" for s in weak_subjects],
        "week3": ["Practice Problems", "Mock Tests", "Revision"],
        "week4": ["Advanced Topics", "Project Work", "Interview Prep"]
    }
    
    if len(weak_subjects) == 0:
        path["week1"] = ["Introduction to DSA", "Basic OS Concepts", "DBMS Basics"]
    
    return path

def match_mentors_ai(student_weak_subjects: List[str], db: Session) -> List[Dict]:
    """Match top 3 mentors using semantic similarity"""
    try:
        # Get all mentors
        mentors = db.query(Mentor).all()
        
        if not mentors:
            seed_mentors(db)
            mentors = db.query(Mentor).all()
        
        student_embedding = model.encode(" ".join(student_weak_subjects))
        
        mentor_scores = []
        for mentor in mentors:
            expertise_list = json.loads(mentor.expertise)
            mentor_embedding = model.encode(" ".join(expertise_list))
            similarity = util.cos_sim(student_embedding, mentor_embedding)[0][0].item()
            mentor_scores.append((mentor, similarity))
        
        # Sort by similarity and take top 3
        mentor_scores.sort(key=lambda x: x[1], reverse=True)
        top_mentors = mentor_scores[:3]
        
        return [
            {
                "id": m[0].id,
                "name": m[0].name,
                "expertise": json.loads(m[0].expertise),
                "availability": m[0].availability,
                "rating": m[0].rating,
                "email": m[0].email,
                "similarity": m[1]
            }
            for m in top_mentors
        ]
        
    except Exception as e:
        print(f"Matching error: {e}")
        # Fallback: return first 3 mentors
        mentors = db.query(Mentor).limit(3).all()
        return [{"name": m.name, "expertise": json.loads(m.expertise), "availability": m.availability, "rating": m.rating, "email": m.email} for m in mentors]

def calculate_risk_alert(student_id: int, db: Session) -> Dict[str, str]:
    """Calculate risk level based on progress"""
    progress_items = db.query(Progress).filter(Progress.student_id == student_id).all()
    total = len(progress_items)
    if total == 0:
        return {"risk_level": "MEDIUM", "message": "No progress data. Start your learning journey!", "recommended_action": "Complete Week 1 topics"}
    
    completed = len([p for p in progress_items if p.is_completed])
    percentage = (completed / total) * 100
    
    if percentage < 30:
        return {
            "risk_level": "HIGH",
            "message": "High risk of falling behind!",
            "recommended_action": "Focus on Week 1 basics immediately. Request mentor session."
        }
    elif percentage < 60:
        return {
            "risk_level": "MEDIUM", 
            "message": "Medium risk. Pick up pace!",
            "recommended_action": "Complete current week's topics. Practice daily."
        }
    else:
        return {
            "risk_level": "LOW",
            "message": "Great progress! Keep it up!",
            "recommended_action": "Review completed topics. Prepare for interviews."
        }

