"""
Démonstration CRUD (Create / Read / Update / Delete) sur les 3 SGBD.
Lancer : python src/crud_demo.py
"""
import uuid
from datetime import datetime

from services import cassandra_session, mongo_db, redis_client

NEW_USER = 9001


def demo_mongo():
    print("\n===== MongoDB =====")
    db = mongo_db()
    db.users.delete_many({"user_id": NEW_USER})
    # CREATE
    db.users.insert_one({"user_id": NEW_USER, "full_name": "Test Étudiant", "email": "test9001@example.com",
                         "role": "student", "country": "Tunisie", "signup_date": datetime.utcnow()})
    # READ : recherche + projection
    print("READ   :", db.users.find_one({"user_id": NEW_USER}, {"_id": 0, "full_name": 1, "country": 1}))
    # UPDATE : $set sur un champ
    db.users.update_one({"user_id": NEW_USER}, {"$set": {"country": "France"}})
    print("UPDATE :", db.users.find_one({"user_id": NEW_USER}, {"_id": 0, "country": 1}))
    # READ avancé : recherche plein texte dans le catalogue
    print("TEXT   :", [c["title"] for c in db.courses.find({"$text": {"$search": "docker"}}, {"title": 1, "_id": 0})])
    # DELETE
    db.users.delete_one({"user_id": NEW_USER})
    print("DELETE :", db.users.count_documents({"user_id": NEW_USER}), "document restant")


def demo_cassandra():
    print("\n===== Cassandra =====")
    s = cassandra_session()
    eid, now = uuid.uuid4(), datetime.utcnow()
    # CREATE (INSERT = UPSERT en Cassandra)
    s.execute("""INSERT INTO events_by_user (user_id,event_time,event_id,course_id,lesson_id,event_type,duration_sec)
                 VALUES (%s,%s,%s,%s,%s,%s,%s)""", (NEW_USER, now, eid, 1, 1, "video_play", 120))
    # READ : toujours par clé de partition
    print("READ   :", [tuple(r)[:6] for r in s.execute("SELECT * FROM events_by_user WHERE user_id=%s LIMIT 3", (NEW_USER,))])
    # UPDATE (la clé primaire complète est obligatoire)
    s.execute("UPDATE events_by_user SET duration_sec=300 WHERE user_id=%s AND event_time=%s AND event_id=%s",
              (NEW_USER, now, eid))
    print("UPDATE :", s.execute("SELECT duration_sec FROM events_by_user WHERE user_id=%s LIMIT 1", (NEW_USER,)).one())
    # DELETE
    s.execute("DELETE FROM events_by_user WHERE user_id=%s", (NEW_USER,))
    print("DELETE :", s.execute("SELECT * FROM events_by_user WHERE user_id=%s", (NEW_USER,)).one())


def demo_redis():
    print("\n===== Redis =====")
    r = redis_client()
    # CREATE
    r.hset("demo:user:1", mapping={"name": "Amine", "points": 0})
    r.set("demo:token", "abc123", ex=60)  # expire dans 60 s
    # READ
    print("READ   :", r.hgetall("demo:user:1"), "| TTL token =", r.ttl("demo:token"), "s")
    # UPDATE (opérations atomiques)
    r.hincrby("demo:user:1", "points", 25)
    r.zadd("demo:board", {"amine": 25, "sara": 40})
    print("UPDATE :", r.hgetall("demo:user:1"), "| classement:", r.zrevrange("demo:board", 0, -1, withscores=True))
    # DELETE
    r.delete("demo:user:1", "demo:token", "demo:board")
    print("DELETE :", r.exists("demo:user:1"), "clé restante")


if __name__ == "__main__":
    demo_mongo()
    demo_cassandra()
    demo_redis()
