import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import analytics as an
import services as sv

app = FastAPI(title="EduHub API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/kpis")
def get_kpis():
    return an.kpis()


@app.get("/api/enrollments")
def get_enrollments():
    return an.monthly_enrollments().to_dict("records")


@app.get("/api/revenue")
def get_revenue():
    return an.revenue_by_category().to_dict("records")


@app.get("/api/engagement")
def get_engagement(days: int = 90):
    return an.platform_activity(days).to_dict("records")


@app.get("/api/realtime")
def get_realtime():
    dau = an.daily_active_users(30)

    return {
        "redis": an.redis_info(),
        "active_users": dau.to_dict("records"),
        "top_students": an.top_students(10).to_dict("records"),
        "trending_courses": an.trending_courses(10).to_dict("records"),
    }


@app.post("/api/events")
def create_event(data: dict):
    result = sv.log_event(
        int(data["user_id"]),
        int(data["course_id"]),
        int(data["lesson_id"]),
        data["event_type"],
        duration_sec=data.get("duration_sec", 120),
        score=data.get("score"),
    )

    return {"success": True, "result": result}
@app.get("/api/courses")
def get_courses():
    courses = sv.mongo_db().courses.find(
        {},
        {
            "_id": 0,
            "course_id": 1,
            "title": 1,
            "category": 1,
            "level": 1,
            "description": 1,
            "students_count": 1,
            "rating_avg": 1,
            "rating_count": 1,
            "price": 1,
        },
    )
    return list(courses)


@app.get("/api/courses/{course_id}")
def get_course(course_id: int):
    course = sv.mongo_db().courses.find_one({"course_id": course_id}, {"_id": 0})
    return course or {"error": "Cours introuvable"}


@app.get("/api/students")
def get_students():
    students = sv.mongo_db().users.find(
        {"role": "student"},
        {
            "_id": 0,
            "user_id": 1,
            "full_name": 1,
            "email": 1,
            "country": 1,
            "role": 1,
            "signup_date": 1,
        },
    )
    return list(students)
