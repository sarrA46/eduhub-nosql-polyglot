"""
Couche d'accès aux 3 SGBD + fonctions métier qui touchent plusieurs bases.
Les connexions sont créées une seule fois (pattern "singleton" via lru_cache).
"""
import time
import uuid
from datetime import datetime
from functools import lru_cache

import redis
from cassandra.cluster import Cluster
from pymongo import MongoClient

from config import (CASSANDRA_HOSTS, CASSANDRA_KEYSPACE, CASSANDRA_PORT, MONGO_DB, MONGO_URI,
                    REDIS_HOST, REDIS_PORT)


@lru_cache(maxsize=1)
def mongo_db():
    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)[MONGO_DB]


@lru_cache(maxsize=1)
def redis_client():
    return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def connect_cassandra(keyspace=None, retries=30, wait=5):
    """Cassandra met 1 à 2 min à démarrer : on réessaie."""
    for attempt in range(1, retries + 1):
        try:
            cluster = Cluster(CASSANDRA_HOSTS, port=CASSANDRA_PORT)
            session = cluster.connect(keyspace) if keyspace else cluster.connect()
            return session
        except Exception as exc:  # noqa: BLE001
            print(f"[Cassandra] tentative {attempt}/{retries} échouée ({type(exc).__name__}), nouvel essai...")
            time.sleep(wait)
    raise RuntimeError("Impossible de se connecter à Cassandra")


@lru_cache(maxsize=1)
def cassandra_session():
    return connect_cassandra(CASSANDRA_KEYSPACE)


# ---------------------------------------------------------------------------
# Points gagnés par type d'événement (alimentent le classement Redis)
# ---------------------------------------------------------------------------
POINTS = {"video_play": 0, "video_complete": 10, "resource_download": 1, "forum_post": 5}


def points_for(event_type, score=None):
    if event_type == "quiz_submit":
        return (score or 0) // 10
    return POINTS.get(event_type, 0)


# ---------------------------------------------------------------------------
# Fonctions métier multi-bases
# ---------------------------------------------------------------------------
def log_event(user_id, course_id, lesson_id, event_type, duration_sec=0, score=None):
    """
    Enregistre une action d'un étudiant, en TEMPS RÉEL, dans :
      - Cassandra : journal d'événements + compteurs
      - Redis     : classement, tendances, visiteurs uniques du jour
    """
    now = datetime.utcnow()
    day = now.date()
    event_id = uuid.uuid4()

    s = cassandra_session()
    s.execute("""INSERT INTO events_by_user (user_id,event_time,event_id,course_id,lesson_id,event_type,duration_sec,score)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
              (user_id, now, event_id, course_id, lesson_id, event_type, duration_sec, score))
    s.execute("""INSERT INTO events_by_course_day (course_id,day,event_time,event_id,user_id,lesson_id,event_type,duration_sec,score)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
              (course_id, day, now, event_id, user_id, lesson_id, event_type, duration_sec, score))
    s.execute("UPDATE daily_activity SET total = total + 1 WHERE day=%s AND event_type=%s", (day, event_type))
    s.execute("""UPDATE course_daily_stats SET views = views + %s, completions = completions + %s,
                 quiz_submissions = quiz_submissions + %s, watch_seconds = watch_seconds + %s
                 WHERE course_id=%s AND day=%s""",
              (1 if event_type == "video_play" else 0,
               1 if event_type == "video_complete" else 0,
               1 if event_type == "quiz_submit" else 0,
               duration_sec or 0, course_id, day))
    if event_type == "video_complete":
        s.execute("INSERT INTO lesson_progress (user_id,course_id,lesson_id,completed_at) VALUES (%s,%s,%s,%s)",
                  (user_id, course_id, lesson_id, now))

    r = redis_client()
    pipe = r.pipeline()
    pipe.pfadd(f"dau:{day.isoformat()}", user_id)
    if event_type == "video_play":
        pipe.zincrby("trending:courses:7d", 1, course_id)
    pts = points_for(event_type, score)
    if pts:
        pipe.zincrby("leaderboard:global", pts, user_id)
        pipe.zincrby(f"leaderboard:course:{course_id}", pts, user_id)
    pipe.execute()
    return {"event_id": str(event_id), "time": now.isoformat(timespec="seconds"), "points": pts}


def enroll(user_id, course_id, price_paid=0.0):
    """Inscription : écriture MongoDB (+ mise à jour du compteur dénormalisé)."""
    db = mongo_db()
    last = db.enrollments.find_one(sort=[("enrollment_id", -1)])
    new_id = (last["enrollment_id"] if last else 0) + 1
    db.enrollments.insert_one({
        "enrollment_id": new_id, "user_id": user_id, "course_id": course_id,
        "enrolled_at": datetime.utcnow(), "progress_pct": 0, "status": "active", "price_paid": price_paid,
    })  # lève DuplicateKeyError si déjà inscrit (index unique user_id+course_id)
    db.courses.update_one({"course_id": course_id}, {"$inc": {"students_count": 1}})
    return new_id


def check_rate_limit(user_id, limit=20, window_sec=60):
    """Anti-abus avec Redis : max `limit` actions par fenêtre glissante simplifiée."""
    r = redis_client()
    key = f"ratelimit:{user_id}:{int(time.time() // window_sec)}"
    n = r.incr(key)
    if n == 1:
        r.expire(key, window_sec)
    return n <= limit
