"""
Générateur de données EduHub (Faker + random, graine fixe => reproductible).

Produit dans /data :
  users.csv        : utilisateurs (étudiants + formateurs)
  courses.json     : cours avec modules et leçons imbriqués (structure documentaire)
  enrollments.csv  : inscriptions (user_id, course_id)
  reviews.csv      : avis/notes sur les cours
  events.csv       : logs d'activité (lecture vidéo, quiz, forum...) -> gros volume

Les identifiants user_id / course_id / lesson_id sont COHÉRENTS entre tous les
fichiers : ils servent de clés de liaison entre MongoDB, Cassandra et Redis.
"""
import csv
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

SEED = 42
N_USERS = 600
N_INSTRUCTORS = 25
MAX_ENROLL_PER_STUDENT = 8

START = datetime(2025, 1, 1)
NOW = datetime(2026, 11, 30, 23, 59, 59)

random.seed(SEED)
Faker.seed(SEED)
fake = Faker("fr_FR")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

CATALOGUE = {
    "Programmation": ["Python pour débutants", "JavaScript moderne", "Java et programmation objet",
                      "Algorithmique et structures de données", "Développement web avec React"],
    "Data Science": ["Introduction à la Data Science", "Machine Learning avec scikit-learn",
                     "Deep Learning avec PyTorch", "Visualisation de données", "Statistiques pour l'analyse"],
    "Bases de données": ["SQL de A à Z", "MongoDB en pratique", "Cassandra et données distribuées",
                         "Redis et le temps réel", "Modélisation NoSQL"],
    "Cloud & DevOps": ["Docker et conteneurs", "Kubernetes pour débutants", "CI/CD avec GitHub Actions",
                       "AWS : les fondamentaux", "Linux et scripting Bash"],
    "Cybersécurité": ["Introduction à la cybersécurité", "Sécurité des applications web",
                      "Cryptographie appliquée", "Tests d'intrusion éthiques", "Sécurité des réseaux"],
    "Design & UX": ["Principes du design UX", "Figma de zéro à pro", "Design d'interfaces mobiles",
                    "Théorie des couleurs", "Recherche utilisateur"],
    "Langues": ["Anglais professionnel", "Français des affaires", "Espagnol débutant",
                "Allemand niveau A1", "Arabe littéraire"],
    "Business & Marketing": ["Marketing digital", "Gestion de projet Agile", "Entrepreneuriat",
                             "Finance pour non-financiers", "SEO et référencement"],
}
LEVELS = ["Débutant", "Intermédiaire", "Avancé"]
COUNTRIES = ["Tunisie", "France", "Maroc", "Algérie", "Canada", "Belgique", "Sénégal"]
COUNTRY_W = [35, 25, 12, 10, 8, 5, 5]
COMMENTS = {
    5: ["Excellent cours, très clair !", "Je recommande vivement.", "Parfait pour progresser rapidement."],
    4: ["Très bon cours, quelques passages un peu rapides.", "Contenu riche et bien structuré."],
    3: ["Correct mais manque d'exercices pratiques.", "Cours moyen, certaines parties dépassées."],
    2: ["Trop théorique, peu d'exemples.", "Qualité audio décevante."],
    1: ["Contenu insuffisant par rapport au prix.", "Je ne recommande pas."],
}


def rand_dt(a, b):
    return a + timedelta(seconds=random.randint(0, max(1, int((b - a).total_seconds()))))


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def main():
    # ---------------- USERS ----------------
    users = []
    for uid in range(1, N_USERS + 1):
        is_instr = uid <= N_INSTRUCTORS
        signup = rand_dt(datetime(2024, 1, 1), datetime(2024, 12, 31)) if is_instr \
            else rand_dt(START, datetime(2026, 10, 15))
        users.append({
            "user_id": uid,
            "full_name": fake.name(),
            "email": f"user{uid}@{fake.free_email_domain()}",
            "role": "instructor" if is_instr else "student",
            "country": random.choices(COUNTRIES, COUNTRY_W)[0],
            "signup_date": signup,
        })

    # ---------------- COURSES (documents imbriqués) ----------------
    courses, course_id, lesson_id = [], 0, 0
    for category, titles in CATALOGUE.items():
        for title in titles:
            course_id += 1
            modules = []
            for m in range(1, random.randint(3, 5) + 1):
                lessons = []
                for k in range(1, random.randint(3, 6) + 1):
                    lesson_id += 1
                    ltype = random.choices(["video", "quiz", "reading"], [6, 2, 2])[0]
                    lessons.append({
                        "lesson_id": lesson_id,
                        "title": f"Leçon {m}.{k} - {fake.sentence(nb_words=3)[:-1]}",
                        "type": ltype,
                        "duration_min": random.randint(5, 25) if ltype == "video" else random.randint(3, 10),
                    })
                modules.append({"module_id": m, "title": f"Module {m}", "lessons": lessons})
            level = random.choice(LEVELS)
            courses.append({
                "course_id": course_id,
                "title": title,
                "category": category,
                "level": level,
                "language": "Français" if category != "Langues" else random.choice(["Français", "Anglais"]),
                "price": random.choice([0, 19, 29, 49, 69, 99]),
                "instructor_id": random.randint(1, N_INSTRUCTORS),
                "created_at": iso(rand_dt(datetime(2024, 6, 1), datetime(2024, 12, 31))),
                "tags": [category.lower(), level.lower()],
                "modules": modules,
            })
    by_id = {c["course_id"]: c for c in courses}
    quality = {c["course_id"]: random.uniform(3.2, 4.8) for c in courses}
    popularity = [random.random() ** 2 + 0.05 for _ in courses]  # quelques cours très populaires
    cids = [c["course_id"] for c in courses]

    # ---------------- ENROLLMENTS ----------------
    enrollments, eid = [], 0
    for u in users:
        if u["role"] != "student":
            continue
        chosen = set()
        k = random.randint(1, MAX_ENROLL_PER_STUDENT)
        while len(chosen) < k:
            chosen.add(random.choices(cids, popularity)[0])
        for cid in sorted(chosen):
            eid += 1
            r = random.random()
            if r < 0.35:
                status, progress = "completed", 100
            elif r < 0.80:
                status, progress = "active", random.randint(5, 95)
            else:
                status, progress = "dropped", random.randint(0, 60)
            price = by_id[cid]["price"]
            enrollments.append({
                "enrollment_id": eid,
                "user_id": u["user_id"],
                "course_id": cid,
                "enrolled_at": rand_dt(u["signup_date"], NOW - timedelta(days=5)),
                "progress_pct": progress,
                "status": status,
                "price_paid": round(price * random.choice([1, 1, 1, 0.8, 0.5]), 2),
            })

    # ---------------- REVIEWS ----------------
    reviews, rid = [], 0
    for e in enrollments:
        if e["progress_pct"] >= 50 and random.random() < 0.5:
            rid += 1
            rating = int(min(5, max(1, round(random.gauss(quality[e["course_id"]], 0.8)))))
            reviews.append({
                "review_id": rid, "user_id": e["user_id"], "course_id": e["course_id"],
                "rating": rating, "comment": random.choice(COMMENTS[rating]),
                "created_at": min(NOW, e["enrolled_at"] + timedelta(days=random.randint(3, 60))),
            })

    # ---------------- EVENTS (logs d'activité) ----------------
    events = []
    for e in enrollments:
        lessons = [l for m in by_id[e["course_id"]]["modules"] for l in m["lessons"]]
        done = round(e["progress_pct"] / 100 * len(lessons))
        t = e["enrolled_at"]
        for les in lessons[:done]:
            t += timedelta(hours=random.randint(1, 60), minutes=random.randint(0, 59))
            if t > NOW:
                break
            base = {"user_id": e["user_id"], "course_id": e["course_id"], "lesson_id": les["lesson_id"]}
            if les["type"] == "video":
                dur = int(les["duration_min"] * 60 * random.uniform(0.6, 1.1))
                events.append({**base, "event_type": "video_play", "event_time": t, "duration_sec": dur, "score": ""})
                events.append({**base, "event_type": "video_complete", "event_time": min(NOW, t + timedelta(seconds=dur)),
                               "duration_sec": dur, "score": ""})
            elif les["type"] == "quiz":
                events.append({**base, "event_type": "quiz_submit", "event_time": t, "duration_sec": random.randint(120, 900),
                               "score": random.randint(30, 100)})
            else:
                events.append({**base, "event_type": "resource_download", "event_time": t, "duration_sec": 0, "score": ""})
            if random.random() < 0.1:
                events.append({**base, "event_type": "forum_post", "event_time": min(NOW, t + timedelta(minutes=30)),
                               "duration_sec": random.randint(60, 600), "score": ""})
    events.sort(key=lambda x: x["event_time"])
    for ev in events:
        ev["event_id"] = str(uuid.UUID(int=random.getrandbits(128), version=4))

    # ---------------- ÉCRITURE ----------------
    def write_csv(name, rows, fields):
        with open(DATA_DIR / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in rows:
                w.writerow({k: (iso(v) if isinstance(v, datetime) else v) for k, v in r.items() if k in fields})

    write_csv("users.csv", users, ["user_id", "full_name", "email", "role", "country", "signup_date"])
    write_csv("enrollments.csv", enrollments,
              ["enrollment_id", "user_id", "course_id", "enrolled_at", "progress_pct", "status", "price_paid"])
    write_csv("reviews.csv", reviews, ["review_id", "user_id", "course_id", "rating", "comment", "created_at"])
    write_csv("events.csv", events,
              ["event_id", "user_id", "course_id", "lesson_id", "event_type", "event_time", "duration_sec", "score"])
    with open(DATA_DIR / "courses.json", "w", encoding="utf-8") as f:
        json.dump(courses, f, ensure_ascii=False, indent=2)

    print(f"users={len(users)} courses={len(courses)} lessons={lesson_id} "
          f"enrollments={len(enrollments)} reviews={len(reviews)} events={len(events)}")


if __name__ == "__main__":
    main()
