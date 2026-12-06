"""
EduHub - Génération déterministe des données (Python + Faker).
Produit uniquement des fichiers CSV / scripts texte, sans toucher aucune base.
Usage : python generate_data.py
"""
import csv
import os
import random
from collections import Counter
from datetime import datetime, timedelta

from faker import Faker

SEED = 2026
REF_DATE = datetime(2026, 5, 1, 12, 0, 0)   # date de référence : 01/05/2026

N_USERS, N_COURSES = 200, 60
N_RATINGS, N_SESSIONS, N_EVENTS, N_RELS = 1000, 150, 5000, 600

random.seed(SEED)
Faker.seed(SEED)
fake = Faker("fr_FR")

OUT = "imports"
for d in ("mongo", "redis", "cassandra", "neo4j"):
    os.makedirs(f"{OUT}/{d}", exist_ok=True)


def fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def copy_to(filename, *dests):
    src = f"{OUT}/_all/{filename}"
    for d in dests:
        with open(src, "rb") as a, open(f"{OUT}/{d}/{filename}", "wb") as b:
            b.write(a.read())


os.makedirs(f"{OUT}/_all", exist_ok=True)

# ---------------- USERS ----------------
countries = ["Tunisie", "France", "Maroc", "Algérie", "Canada", "Belgique"]
users = []
for i in range(1, N_USERS + 1):
    role = "teacher" if i <= 20 else "student"
    first, last = fake.first_name(), fake.last_name()
    created = REF_DATE - timedelta(days=random.randint(30, 900))
    users.append([
        f"U{i:04d}", first, last,
        f"{first.lower()}.{last.lower()}{i}@eduhub.tn".replace(" ", ""),
        role, random.choice(countries), fake.city(), fmt(created),
    ])
write_csv(f"{OUT}/_all/users.csv",
          ["user_id", "first_name", "last_name", "email", "role",
           "country", "city", "created_at"], users)
teacher_ids = [u[0] for u in users if u[4] == "teacher"]
student_ids = [u[0] for u in users if u[4] == "student"]
all_ids = [u[0] for u in users]

# ---------------- COURSES ----------------
catalog = {
    "Programmation": ["Python", "Java", "JavaScript", "C++", "PHP"],
    "Data": ["SQL", "MongoDB", "Machine Learning", "Power BI", "Big Data"],
    "Réseaux": ["Cisco CCNA", "Linux", "Cybersécurité", "Docker", "Cloud AWS"],
    "Langues": ["Anglais", "Français", "Allemand", "Espagnol", "Arabe"],
    "Gestion": ["Marketing digital", "Gestion de projet", "Comptabilité",
                "Entrepreneuriat", "Excel"],
}
levels = ["debutant", "intermediaire", "avance"]
languages = ["fr", "en", "ar"]
courses = []
cid = 1
for cat, topics in catalog.items():
    for t in topics:
        for lvl in levels:
            if cid > N_COURSES:
                break
            tags = "|".join(random.sample(
                [t.lower(), cat.lower(), lvl, "certificat", "projet", "video", "quiz"], 3))
            courses.append([
                f"C{cid:03d}", f"{t} - niveau {lvl}", cat, lvl,
                random.choice(languages), random.choice(teacher_ids),
                random.choice([45, 60, 90, 120, 180, 240, 300]),
                random.choice([0, 0, 29, 49, 79, 99]), tags,
                fake.sentence(nb_words=12),
            ])
            cid += 1
courses = courses[:N_COURSES]
write_csv(f"{OUT}/_all/courses.csv",
          ["course_id", "title", "category", "level", "language", "teacher_id",
           "duration_min", "price", "tags", "description"], courses)
course_ids = [c[0] for c in courses]

# ---------------- RATINGS (1 note max par couple user/cours) ----------------
pairs = set()
while len(pairs) < N_RATINGS:
    pairs.add((random.choice(student_ids), random.choice(course_ids)))
comments = ["Excellent cours", "Très clair", "Un peu long", "Moyen",
            "Je recommande", "Contenu à jour", "Trop difficile", "Parfait pour débuter"]
ratings = []
for i, (u, c) in enumerate(sorted(pairs), 1):
    ratings.append([f"R{i:05d}", u, c,
                    random.choices([1, 2, 3, 4, 5], [3, 5, 15, 40, 37])[0],
                    random.choice(comments),
                    fmt(REF_DATE - timedelta(days=random.randint(0, 300),
                                             minutes=random.randint(0, 1439)))])
write_csv(f"{OUT}/_all/ratings.csv",
          ["rating_id", "user_id", "course_id", "score", "comment", "created_at"], ratings)

# ---------------- EVENTS ----------------
event_types = ["video_watched", "lesson_completed", "quiz_done",
               "course_enrolled", "comment_posted", "certificate_earned"]
weights = [40, 25, 15, 10, 8, 2]
events = []
for i in range(1, N_EVENTS + 1):
    t = REF_DATE - timedelta(days=random.randint(0, 90),
                             seconds=random.randint(0, 86399))
    events.append([f"E{i:06d}", random.choice(student_ids), random.choice(course_ids),
                   random.choices(event_types, weights)[0], fmt(t),
                   random.randint(30, 3600), t.strftime("%Y-%m-%d")])
write_csv(f"{OUT}/_all/events.csv",
          ["event_id", "user_id", "course_id", "event_type", "event_time",
           "duration_sec", "event_date"], events)

# ---------------- RELATIONSHIPS ----------------
rels = set()
while len(rels) < N_RELS:
    a, b = random.sample(all_ids, 2)
    rels.add((a, b))
relationships = [[a, b, "FOLLOWS",
                  (REF_DATE - timedelta(days=random.randint(0, 500))).strftime("%Y-%m-%d")]
                 for a, b in sorted(rels)]
write_csv(f"{OUT}/_all/relationships.csv",
          ["from_user_id", "to_user_id", "type", "since"], relationships)

# ---------------- SESSIONS (CSV + commandes Redis) ----------------
devices = ["mobile", "desktop", "tablet"]
sessions = []
for i in range(1, N_SESSIONS + 1):
    created = REF_DATE - timedelta(minutes=random.randint(0, 600))
    ttl = random.choice([1800, 3600, 7200, 86400])
    sessions.append([f"S{i:05d}", random.choice(all_ids), random.choice(devices),
                     fake.ipv4(), fmt(created), ttl])
write_csv(f"{OUT}/_all/sessions.csv",
          ["session_id", "user_id", "device", "ip", "created_at", "ttl_seconds"], sessions)

with open(f"{OUT}/redis/sessions.redis", "w", encoding="utf-8") as f:
    for s in sessions:
        f.write(f'HSET session:{s[0]} user_id {s[1]} device {s[2]} ip {s[3]} '
                f'created_at "{s[4]}"\n')
        f.write(f"EXPIRE session:{s[0]} {s[5]}\n")
        f.write(f"SADD user_sessions:{s[1]} {s[0]}\n")
    # Données fréquemment consultées : classement des cours tendance
    views = Counter(e[2] for e in events if e[3] == "video_watched")
    for c, n in views.items():
        f.write(f"ZADD trending:courses {n} {c}\n")

# ---------------- Répartition dans imports/ ----------------
copy_to("users.csv", "mongo", "neo4j")
copy_to("courses.csv", "mongo")
copy_to("ratings.csv", "mongo")
copy_to("sessions.csv", "redis")
copy_to("events.csv", "cassandra")
copy_to("relationships.csv", "neo4j")

import shutil
shutil.rmtree(f"{OUT}/_all")

print("OK : users=%d courses=%d ratings=%d sessions=%d events=%d relationships=%d" % (
    len(users), len(courses), len(ratings), len(sessions), len(events), len(relationships)))
