"""
Requêtes analytiques d'EduHub, réparties selon la force de chaque SGBD :
  - MongoDB   : analyses métier (pipelines d'agrégation avec $lookup, $group...)
  - Cassandra : analyses d'engagement sur le journal d'événements (time-series)
  - Redis     : indicateurs temps réel (classements, tendances, visiteurs uniques)
"""
from datetime import timedelta

import pandas as pd
from cassandra.concurrent import execute_concurrent_with_args

from config import REFERENCE_NOW
from services import cassandra_session, mongo_db, redis_client


# ============================ MONGODB ============================
def _agg(collection, pipeline):
    return pd.DataFrame(list(mongo_db()[collection].aggregate(pipeline)))


def kpis():
    """KPIs globaux de la plateforme."""
    db = mongo_db()
    total = db.enrollments.count_documents({})
    completed = db.enrollments.count_documents({"status": "completed"})
    revenue = list(db.enrollments.aggregate([{"$group": {"_id": None, "v": {"$sum": "$price_paid"}}}]))
    rating = list(db.reviews.aggregate([{"$group": {"_id": None, "v": {"$avg": "$rating"}}}]))
    return {
        "students": db.users.count_documents({"role": "student"}),
        "courses": db.courses.count_documents({}),
        "enrollments": total,
        "revenue": round(revenue[0]["v"], 2) if revenue else 0,
        "completion_rate": round(100 * completed / total, 1) if total else 0,
        "avg_rating": round(rating[0]["v"], 2) if rating else 0,
    }


def revenue_by_category():
    return _agg("enrollments", [
        {"$lookup": {"from": "courses", "localField": "course_id", "foreignField": "course_id", "as": "c"}},
        {"$unwind": "$c"},
        {"$group": {"_id": "$c.category", "revenue": {"$sum": "$price_paid"}, "enrollments": {"$sum": 1}}},
        {"$project": {"_id": 0, "category": "$_id", "revenue": {"$round": ["$revenue", 2]}, "enrollments": 1}},
        {"$sort": {"revenue": -1}},
    ])


def monthly_enrollments():
    return _agg("enrollments", [
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$enrolled_at"}},
                    "enrollments": {"$sum": 1}, "revenue": {"$sum": "$price_paid"}}},
        {"$project": {"_id": 0, "month": "$_id", "enrollments": 1, "revenue": {"$round": ["$revenue", 2]}}},
        {"$sort": {"month": 1}},
    ])


def completion_by_course():
    return _agg("enrollments", [
        {"$group": {"_id": "$course_id", "total": {"$sum": 1},
                    "completed": {"$sum": {"$cond": [{"$eq": ["$status", "completed"]}, 1, 0]}},
                    "dropped": {"$sum": {"$cond": [{"$eq": ["$status", "dropped"]}, 1, 0]}},
                    "avg_progress": {"$avg": "$progress_pct"}}},
        {"$lookup": {"from": "courses", "localField": "_id", "foreignField": "course_id", "as": "c"}},
        {"$unwind": "$c"},
        {"$project": {"_id": 0, "course_id": "$_id", "title": "$c.title", "category": "$c.category",
                      "total": 1, "completed": 1, "dropped": 1,
                      "completion_rate": {"$round": [{"$multiply": [{"$divide": ["$completed", "$total"]}, 100]}, 1]},
                      "avg_progress": {"$round": ["$avg_progress", 1]}}},
        {"$sort": {"completion_rate": -1}},
    ])


def top_rated_courses(min_reviews=10, limit=10):
    """Utilise les champs dénormalisés rating_avg / rating_count (lecture directe, sans jointure)."""
    cur = mongo_db().courses.find({"rating_count": {"$gte": min_reviews}},
                                  {"_id": 0, "course_id": 1, "title": 1, "category": 1, "rating_avg": 1,
                                   "rating_count": 1, "students_count": 1}).sort("rating_avg", -1).limit(limit)
    return pd.DataFrame(list(cur))


def top_instructors(limit=10):
    return _agg("enrollments", [
        {"$lookup": {"from": "courses", "localField": "course_id", "foreignField": "course_id", "as": "c"}},
        {"$unwind": "$c"},
        {"$group": {"_id": "$c.instructor_id", "revenue": {"$sum": "$price_paid"}, "students": {"$sum": 1}}},
        {"$lookup": {"from": "users", "localField": "_id", "foreignField": "user_id", "as": "u"}},
        {"$unwind": "$u"},
        {"$project": {"_id": 0, "instructor": "$u.full_name", "revenue": {"$round": ["$revenue", 2]}, "students": 1}},
        {"$sort": {"revenue": -1}}, {"$limit": limit},
    ])


def rating_distribution():
    return _agg("reviews", [{"$group": {"_id": "$rating", "count": {"$sum": 1}}},
                            {"$project": {"_id": 0, "rating": "$_id", "count": 1}}, {"$sort": {"rating": 1}}])


def students_by_country():
    return _agg("users", [{"$match": {"role": "student"}}, {"$group": {"_id": "$country", "students": {"$sum": 1}}},
                          {"$project": {"_id": 0, "country": "$_id", "students": 1}}, {"$sort": {"students": -1}}])


def status_funnel():
    return _agg("enrollments", [{"$group": {"_id": "$status", "count": {"$sum": 1}}},
                                {"$project": {"_id": 0, "status": "$_id", "count": 1}}])


# ============================ CASSANDRA ============================
def user_timeline(user_id, limit=20):
    rows = cassandra_session().execute("SELECT event_time, course_id, lesson_id, event_type, duration_sec, score "
                                       "FROM events_by_user WHERE user_id=%s LIMIT %s", (user_id, limit))
    return pd.DataFrame(list(rows))


def course_stats(course_id, days=60):
    """Compteurs quotidiens d'un cours (partition unique => lecture très rapide)."""
    rows = cassandra_session().execute("SELECT day, views, completions, quiz_submissions, watch_seconds "
                                       "FROM course_daily_stats WHERE course_id=%s LIMIT %s", (course_id, days))
    df = pd.DataFrame([{"day": pd.Timestamp(r.day.date()), "views": r.views, "completions": r.completions,
                        "quiz_submissions": r.quiz_submissions, "watch_hours": round((r.watch_seconds or 0) / 3600, 2)}
                       for r in rows])
    return df.sort_values("day") if not df.empty else df


def course_events_on_day(course_id, day):
    rows = cassandra_session().execute("SELECT event_time, user_id, event_type, duration_sec, score "
                                       "FROM events_by_course_day WHERE course_id=%s AND day=%s LIMIT 100", (course_id, day))
    return pd.DataFrame(list(rows))


def completed_lessons(user_id, course_id):
    return cassandra_session().execute("SELECT count(*) FROM lesson_progress WHERE user_id=%s AND course_id=%s",
                                       (user_id, course_id)).one()[0]


def platform_activity(days=90):
    """Activité globale par jour/type : 1 requête par jour (partition) exécutée en parallèle."""
    s = cassandra_session()
    stmt = s.prepare("SELECT day, event_type, total FROM daily_activity WHERE day=?")
    base = REFERENCE_NOW.date()
    results = execute_concurrent_with_args(s, stmt, [(base - timedelta(days=i),) for i in range(days)], concurrency=20)
    rows = [{"day": pd.Timestamp(r.day.date()), "event_type": r.event_type, "total": r.total}
            for ok, res in results if ok for r in res]
    return pd.DataFrame(rows)


# ============================ REDIS ============================
def top_students(n=10, course_id=None):
    r = redis_client()
    key = f"leaderboard:course:{course_id}" if course_id else "leaderboard:global"
    data = r.zrevrange(key, 0, n - 1, withscores=True)
    return pd.DataFrame([{"rank": i + 1, "student": r.hget(f"user:{uid}", "name") or uid, "points": int(pts)}
                         for i, (uid, pts) in enumerate(data)])


def trending_courses(n=10):
    r = redis_client()
    data = r.zrevrange("trending:courses:7d", 0, n - 1, withscores=True)
    return pd.DataFrame([{"course": r.hget(f"course:{cid}", "title") or cid, "plays_7d": int(v)} for cid, v in data])


def daily_active_users(days=30):
    r = redis_client()
    base = REFERENCE_NOW.date()
    rows = [{"day": pd.Timestamp(base - timedelta(days=i)), "dau": r.pfcount(f"dau:{(base - timedelta(days=i)).isoformat()}")}
            for i in range(days)]
    return pd.DataFrame(rows).sort_values("day")


def redis_info():
    r = redis_client()
    info = r.info()
    return {"keys": r.dbsize(), "memory": info.get("used_memory_human"), "uptime_s": info.get("uptime_in_seconds")}


if __name__ == "__main__":
    print("KPIs :", kpis())
    print(revenue_by_category().head())
    print(top_students(5))
    print(trending_courses(5))
    print(platform_activity(30).tail())
