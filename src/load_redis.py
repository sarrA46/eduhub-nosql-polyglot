"""
Chargement Redis (données "chaudes") :
  user:{id}                 HASH   nom de l'utilisateur (affichage)
  course:{id}               HASH   cache du catalogue
  leaderboard:global        ZSET   points de tous les étudiants
  leaderboard:course:{id}   ZSET   points par cours
  trending:courses:7d       ZSET   nb de lectures vidéo sur les 7 derniers jours
  dau:{YYYY-MM-DD}          HLL    visiteurs uniques / jour (HyperLogLog)
  session:{token}           HASH   sessions avec TTL 30 min
"""
import csv
import json
import secrets
from collections import defaultdict
from datetime import datetime, timedelta

from config import DATA_DIR, REFERENCE_NOW
from services import points_for, redis_client


def main():
    r = redis_client()
    r.flushdb()

    # --- Cache utilisateurs / catalogue ---
    with open(DATA_DIR / "users.csv", encoding="utf-8") as f:
        users = list(csv.DictReader(f))
    pipe = r.pipeline()
    for u in users:
        pipe.hset(f"user:{u['user_id']}", mapping={"name": u["full_name"], "country": u["country"], "role": u["role"]})
    with open(DATA_DIR / "courses.json", encoding="utf-8") as f:
        for c in json.load(f):
            pipe.hset(f"course:{c['course_id']}", mapping={
                "title": c["title"], "category": c["category"], "price": c["price"], "level": c["level"]})
    pipe.execute()

    # --- Agrégats temps réel calculés depuis le journal d'événements ---
    week_start = REFERENCE_NOW - timedelta(days=7)
    glob, per_course, trending = defaultdict(int), defaultdict(int), defaultdict(int)
    pipe = r.pipeline()
    with open(DATA_DIR / "events.csv", encoding="utf-8") as f:
        for ev in csv.DictReader(f):
            t = datetime.fromisoformat(ev["event_time"])
            uid, cid = ev["user_id"], ev["course_id"]
            pipe.pfadd(f"dau:{t.date().isoformat()}", uid)
            pts = points_for(ev["event_type"], int(ev["score"]) if ev["score"] else None)
            if pts:
                glob[uid] += pts
                per_course[(cid, uid)] += pts
            if ev["event_type"] == "video_play" and t >= week_start:
                trending[cid] += 1
    pipe.execute()

    r.zadd("leaderboard:global", dict(glob))
    for (cid, uid), pts in per_course.items():
        r.zadd(f"leaderboard:course:{cid}", {uid: pts})
    if trending:
        r.zadd("trending:courses:7d", dict(trending))

    # --- Sessions d'exemple avec expiration automatique (TTL) ---
    for u in users[100:110]:
        token = secrets.token_hex(8)
        r.hset(f"session:{token}", mapping={"user_id": u["user_id"], "ip": "10.0.0.1"})
        r.expire(f"session:{token}", 1800)

    print(f"[Redis] clés: {r.dbsize()} | classement global: {r.zcard('leaderboard:global')} étudiants "
          f"| cours tendance: {r.zcard('trending:courses:7d')}")


if __name__ == "__main__":
    main()
