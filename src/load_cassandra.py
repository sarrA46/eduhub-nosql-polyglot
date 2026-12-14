"""Chargement Cassandra : création du schéma puis import du journal d'événements."""
import csv
import re
import uuid
from collections import defaultdict
from datetime import datetime

from cassandra.concurrent import execute_concurrent_with_args

from config import DATA_DIR, SCHEMA_CQL
from services import connect_cassandra


def create_schema(session):
    text = SCHEMA_CQL.read_text(encoding="utf-8")
    text = re.sub(r"--.*", "", text)  # retire les commentaires
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        session.execute(stmt)


def main():
    session = connect_cassandra()
    session.default_timeout = 120   

    create_schema(session)
    session.set_keyspace("eduhub")
    for t in ("events_by_user", "events_by_course_day", "course_daily_stats", "daily_activity", "lesson_progress"):
        session.execute(f"TRUNCATE {t}")  # rechargement idempotent

    ins_user = session.prepare("""INSERT INTO events_by_user
        (user_id,event_time,event_id,course_id,lesson_id,event_type,duration_sec,score) VALUES (?,?,?,?,?,?,?,?)""")
    ins_course = session.prepare("""INSERT INTO events_by_course_day
        (course_id,day,event_time,event_id,user_id,lesson_id,event_type,duration_sec,score) VALUES (?,?,?,?,?,?,?,?,?)""")
    ins_prog = session.prepare("INSERT INTO lesson_progress (user_id,course_id,lesson_id,completed_at) VALUES (?,?,?,?)")
    upd_course = session.prepare("""UPDATE course_daily_stats SET views = views + ?, completions = completions + ?,
        quiz_submissions = quiz_submissions + ?, watch_seconds = watch_seconds + ? WHERE course_id=? AND day=?""")
    upd_daily = session.prepare("UPDATE daily_activity SET total = total + ? WHERE day=? AND event_type=?")

    p_user, p_course, p_prog = [], [], []
    stats = defaultdict(lambda: [0, 0, 0, 0])   # (course_id, day) -> [views, completions, quiz, watch]
    daily = defaultdict(int)                    # (day, type) -> total

    with open(DATA_DIR / "events.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            uid, cid, lid = int(r["user_id"]), int(r["course_id"]), int(r["lesson_id"])
            t = datetime.fromisoformat(r["event_time"])
            d = t.date()
            eid = uuid.UUID(r["event_id"])
            dur = int(r["duration_sec"])
            score = int(r["score"]) if r["score"] else None
            typ = r["event_type"]
            p_user.append((uid, t, eid, cid, lid, typ, dur, score))
            p_course.append((cid, d, t, eid, uid, lid, typ, dur, score))
            if typ == "video_complete":
                p_prog.append((uid, cid, lid, t))
            s = stats[(cid, d)]
            s[0] += typ == "video_play"
            s[1] += typ == "video_complete"
            s[2] += typ == "quiz_submit"
            s[3] += dur
            daily[(d, typ)] += 1

    # On agrège les compteurs en Python puis on envoie 1 UPDATE par clé (beaucoup moins d'écritures)
    for stmt, params, label in [(ins_user, p_user, "events_by_user"), (ins_course, p_course, "events_by_course_day"),
                                (ins_prog, p_prog, "lesson_progress")]:
        res = execute_concurrent_with_args(session, stmt, params, concurrency=10)
        print(f"[Cassandra] {label}: {sum(1 for ok, _ in res if ok)}/{len(params)} lignes")

    execute_concurrent_with_args(session, upd_course,
                                 [(v[0], v[1], v[2], v[3], cid, d) for (cid, d), v in stats.items()], concurrency=10)
    execute_concurrent_with_args(session, upd_daily,
                                 [(n, d, typ) for (d, typ), n in daily.items()], concurrency=10)
    print(f"[Cassandra] compteurs: {len(stats)} lignes course_daily_stats, {len(daily)} lignes daily_activity")


if __name__ == "__main__":
    main()
