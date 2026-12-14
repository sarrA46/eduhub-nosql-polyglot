"""Chargement MongoDB : users, courses (documents imbriqués), enrollments, reviews + index."""
import csv
import json
from datetime import datetime

from pymongo import ASCENDING, DESCENDING, UpdateOne

from config import DATA_DIR
from services import mongo_db


def read_csv(name, int_fields=(), float_fields=(), date_fields=()):
    rows = []
    with open(DATA_DIR / name, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for k in int_fields:
                r[k] = int(r[k])
            for k in float_fields:
                r[k] = float(r[k])
            for k in date_fields:
                r[k] = datetime.fromisoformat(r[k])
            rows.append(r)
    return rows


def main():
    db = mongo_db()
    for c in ("users", "courses", "enrollments", "reviews"):
        db[c].drop()  # rechargement idempotent

    users = read_csv("users.csv", int_fields=["user_id"], date_fields=["signup_date"])
    db.users.insert_many(users)

    with open(DATA_DIR / "courses.json", encoding="utf-8") as f:
        courses = json.load(f)
    for c in courses:
        c["created_at"] = datetime.fromisoformat(c["created_at"])
        c["rating_avg"], c["rating_count"], c["students_count"] = 0.0, 0, 0
    db.courses.insert_many(courses)

    db.enrollments.insert_many(read_csv("enrollments.csv",
                                        int_fields=["enrollment_id", "user_id", "course_id", "progress_pct"],
                                        float_fields=["price_paid"], date_fields=["enrolled_at"]))
    db.reviews.insert_many(read_csv("reviews.csv", int_fields=["review_id", "user_id", "course_id", "rating"],
                                    date_fields=["created_at"]))

    # ---- Index (justifiés par les requêtes de l'appli) ----
    db.users.create_index("user_id", unique=True)
    db.users.create_index("email", unique=True)
    db.courses.create_index("course_id", unique=True)
    db.courses.create_index([("category", ASCENDING), ("rating_avg", DESCENDING)])
    db.courses.create_index([("title", "text"), ("tags", "text")],
                            default_language="french",
                            language_override="text_lang")  # évite le conflit avec notre champ "language"
    db.enrollments.create_index([("user_id", ASCENDING), ("course_id", ASCENDING)], unique=True)
    db.enrollments.create_index("course_id")
    db.reviews.create_index([("course_id", ASCENDING), ("created_at", DESCENDING)])
    db.reviews.create_index([("user_id", ASCENDING), ("course_id", ASCENDING)], unique=True)

    # ---- Dénormalisation : on stocke note moyenne et nb d'inscrits dans le cours ----
    ratings = db.reviews.aggregate([{"$group": {"_id": "$course_id", "avg": {"$avg": "$rating"}, "n": {"$sum": 1}}}])
    students = db.enrollments.aggregate([{"$group": {"_id": "$course_id", "n": {"$sum": 1}}}])
    ops = [UpdateOne({"course_id": r["_id"]}, {"$set": {"rating_avg": round(r["avg"], 2), "rating_count": r["n"]}})
           for r in ratings]
    ops += [UpdateOne({"course_id": s["_id"]}, {"$set": {"students_count": s["n"]}}) for s in students]
    db.courses.bulk_write(ops)

    for c in ("users", "courses", "enrollments", "reviews"):
        print(f"[MongoDB] {c}: {db[c].count_documents({})} documents")


if __name__ == "__main__":
    main()
