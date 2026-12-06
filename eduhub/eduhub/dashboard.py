"""
EduHub - Dashboard (front-end Streamlit)
Lit les 4 bases NoSQL et affiche les KPIs.
Lancer :  python -m streamlit run dashboard.py
"""
import datetime as dt
import uuid

import pandas as pd
import streamlit as st
from cassandra.cluster import Cluster
from neo4j import GraphDatabase
from pymongo import MongoClient
import redis

st.set_page_config(page_title="EduHub Dashboard", page_icon="🎓", layout="wide")


# ======================= Connexions (créées une seule fois) =======================
@st.cache_resource
def get_mongo():
    return MongoClient("localhost", 27017, serverSelectionTimeoutMS=3000)["eduhub"]


@st.cache_resource
def get_redis():
    return redis.Redis(host="localhost", port=6379, decode_responses=True)


@st.cache_resource
def get_cassandra():
    cluster = Cluster(["127.0.0.1"], port=9042)
    return cluster.connect("eduhub")


@st.cache_resource
def get_neo4j():
    return GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))


def mongo_agg(coll, pipeline):
    return pd.DataFrame(list(get_mongo()[coll].aggregate(pipeline)))


def cypher(query, **params):
    with get_neo4j().session() as s:
        return pd.DataFrame(s.run(query, **params).data())


# ======================= Requêtes (mises en cache 60 s) =======================
@st.cache_data(ttl=60)
def kpi_counts():
    db = get_mongo()
    return {
        "users": db.users.count_documents({}),
        "courses": db.courses.count_documents({}),
        "ratings": db.ratings.count_documents({}),
        "sessions": sum(1 for _ in get_redis().scan_iter("session:*")),
        "events": get_cassandra().execute("SELECT count(*) FROM events_by_user").one()[0],
        "follows": int(cypher("MATCH ()-[r:FOLLOWS]->() RETURN count(r) AS n")["n"][0]),
    }


@st.cache_data(ttl=60)
def cassandra_events():
    """Scan complet de events_by_user (OK pour la démo, 5000 lignes)."""
    rows = get_cassandra().execute(
        "SELECT user_id, course_id, event_type, event_time, duration_sec FROM events_by_user")
    df = pd.DataFrame(list(rows))
    df["jour"] = pd.to_datetime(df["event_time"]).dt.date
    return df


@st.cache_data(ttl=60)
def user_names():
    docs = get_mongo().users.find({}, {"_id": 0, "user_id": 1, "first_name": 1, "last_name": 1})
    return {d["user_id"]: f'{d["first_name"]} {d["last_name"]}' for d in docs}


@st.cache_data(ttl=60)
def course_titles():
    docs = get_mongo().courses.find({}, {"_id": 0, "course_id": 1, "title": 1})
    return {d["course_id"]: d["title"] for d in docs}


# ======================= Barre latérale : état des connexions =======================
st.sidebar.title("🎓 EduHub")
st.sidebar.caption("Persistance polyglotte : MongoDB · Redis · Cassandra · Neo4j")
st.sidebar.subheader("État des bases")
for nom, test in [
    ("MongoDB", lambda: get_mongo().command("ping")),
    ("Redis", lambda: get_redis().ping()),
    ("Cassandra", lambda: get_cassandra().execute("SELECT now() FROM system.local")),
    ("Neo4j", lambda: get_neo4j().verify_connectivity()),
]:
    try:
        test()
        st.sidebar.success(nom + " : connecté")
    except Exception as e:
        st.sidebar.error(f"{nom} : erreur ({type(e).__name__})")
if st.sidebar.button("🔄 Rafraîchir les données"):
    st.cache_data.clear()

st.title("📊 EduHub – Tableau de bord")

tab0, tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Vue d'ensemble", "MongoDB", "Redis", "Cassandra", "Neo4j", "Cohérence"])

# ======================= Vue d'ensemble =======================
with tab0:
    k = kpi_counts()
    c = st.columns(6)
    c[0].metric("Utilisateurs (Mongo)", k["users"])
    c[1].metric("Cours (Mongo)", k["courses"])
    c[2].metric("Notes (Mongo)", k["ratings"])
    c[3].metric("Sessions (Redis)", k["sessions"])
    c[4].metric("Événements (Cassandra)", k["events"])
    c[5].metric("Relations (Neo4j)", k["follows"])
    st.info("Chaque base fournit les indicateurs pour lesquels son modèle est le plus adapté.")

# ======================= MongoDB =======================
with tab1:
    st.subheader("Catalogue et notations (modèle document)")
    left, right = st.columns(2)

    with left:
        st.markdown("**Top 10 cours par note moyenne (≥ 10 avis)**")
        df = mongo_agg("ratings", [
            {"$group": {"_id": "$course_id", "moyenne": {"$avg": "$score"}, "avis": {"$sum": 1}}},
            {"$match": {"avis": {"$gte": 10}}},
            {"$sort": {"moyenne": -1}}, {"$limit": 10},
            {"$lookup": {"from": "courses", "localField": "_id",
                         "foreignField": "course_id", "as": "c"}},
            {"$project": {"_id": 0, "cours": {"$first": "$c.title"},
                          "moyenne": {"$round": ["$moyenne", 2]}, "avis": 1}},
        ])
        st.dataframe(df, hide_index=True)

    with right:
        st.markdown("**Répartition des notes (1 à 5)**")
        df = mongo_agg("ratings", [{"$group": {"_id": "$score", "nombre": {"$sum": 1}}},
                                   {"$sort": {"_id": 1}}])
        st.bar_chart(df.rename(columns={"_id": "note"}).set_index("note"))

    left, right = st.columns(2)
    with left:
        st.markdown("**Note moyenne par catégorie**")
        df = mongo_agg("ratings", [
            {"$lookup": {"from": "courses", "localField": "course_id",
                         "foreignField": "course_id", "as": "c"}},
            {"$group": {"_id": {"$first": "$c.category"}, "moyenne": {"$avg": "$score"}}},
            {"$sort": {"moyenne": -1}},
        ])
        st.bar_chart(df.rename(columns={"_id": "categorie"}).set_index("categorie"))
    with right:
        st.markdown("**Utilisateurs par pays**")
        df = mongo_agg("users", [{"$group": {"_id": "$country", "nombre": {"$sum": 1}}},
                                 {"$sort": {"nombre": -1}}])
        st.bar_chart(df.rename(columns={"_id": "pays"}).set_index("pays"))

    st.markdown("**Évolution du nombre de notes par mois**")
    df = mongo_agg("ratings", [
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$created_at"}},
                    "notes": {"$sum": 1}}}, {"$sort": {"_id": 1}}])
    st.line_chart(df.rename(columns={"_id": "mois"}).set_index("mois"))

    st.markdown("**Recherche d'un cours (index texte)**")
    q = st.text_input("Mot-clé", "Python")
    if q:
        res = list(get_mongo().courses.find({"$text": {"$search": q}},
                                            {"_id": 0, "course_id": 1, "title": 1,
                                             "level": 1, "price": 1}))
        st.dataframe(pd.DataFrame(res), hide_index=True)

# ======================= Redis =======================
with tab2:
    st.subheader("Sessions et cours tendance (clé-valeur)")
    r = get_redis()
    left, right = st.columns(2)

    with left:
        st.markdown("**Top 10 cours tendance** (sorted set `trending:courses`)")
        titres = course_titles()
        top = r.zrevrange("trending:courses", 0, 9, withscores=True)
        df = pd.DataFrame([{"course_id": c, "cours": titres.get(c, "?"), "vues": int(s)}
                           for c, s in top])
        st.dataframe(df, hide_index=True)

    with right:
        st.markdown("**Sessions actives par appareil**")
        keys = list(r.scan_iter("session:*"))
        pipe = r.pipeline()
        for key in keys:
            pipe.hget(key, "device")
        df = pd.Series(pipe.execute()).value_counts().rename_axis("appareil").to_frame("sessions")
        st.bar_chart(df)

    st.markdown("**Gérer une session** (créer / retrouver / vérifier / supprimer)")
    a, b, c3 = st.columns(3)
    with a:
        uid = st.text_input("user_id", "U0050")
        if st.button("Créer une session (TTL 30 min)"):
            sid = "S" + uuid.uuid4().hex[:8]
            r.hset(f"session:{sid}", mapping={"user_id": uid, "device": "desktop",
                                             "ip": "127.0.0.1",
                                             "created_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
            r.expire(f"session:{sid}", 1800)
            r.sadd(f"user_sessions:{uid}", sid)
            st.success(f"Session créée : {sid}")
    with b:
        sid = st.text_input("session_id", "S00001")
        if st.button("Retrouver / vérifier"):
            if r.exists(f"session:{sid}"):
                st.json({**r.hgetall(f"session:{sid}"), "ttl_secondes": r.ttl(f"session:{sid}")})
            else:
                st.warning("Session inexistante ou expirée")
    with c3:
        sid2 = st.text_input("session_id à supprimer", "")
        if st.button("Supprimer"):
            st.write("Supprimée" if r.delete(f"session:{sid2}") else "Introuvable")

# ======================= Cassandra =======================
with tab3:
    st.subheader("Événements d'activité (colonnes larges)")
    ev = cassandra_events()

    left, right = st.columns(2)
    with left:
        st.markdown("**Événements par type**")
        st.bar_chart(ev["event_type"].value_counts().rename_axis("type").to_frame("nombre"))
    with right:
        st.markdown("**Activité par jour**")
        st.line_chart(ev.groupby("jour").size().to_frame("evenements"))

    left, right = st.columns(2)
    with left:
        st.markdown("**Top 10 utilisateurs les plus actifs**")
        noms = user_names()
        top = ev["user_id"].value_counts().head(10).rename_axis("user_id").reset_index(name="evenements")
        top["nom"] = top["user_id"].map(noms)
        st.dataframe(top, hide_index=True)
    with right:
        st.markdown("**Top 10 cours les plus actifs**")
        titres = course_titles()
        top = ev["course_id"].value_counts().head(10).rename_axis("course_id").reset_index(name="evenements")
        top["cours"] = top["course_id"].map(titres)
        st.dataframe(top, hide_index=True)

    st.markdown("**Requêtes par clé de partition** (c'est ainsi qu'on interroge Cassandra)")
    cass = get_cassandra()
    a, b = st.columns(2)
    with a:
        u = st.text_input("Événements de l'utilisateur", "U0050", key="cu")
        rows = cass.execute("SELECT event_time, event_type, course_id, duration_sec "
                            "FROM events_by_user WHERE user_id=%s LIMIT 20", (u,))
        st.dataframe(pd.DataFrame(list(rows)), hide_index=True)
    with b:
        t = st.selectbox("Type d'événement", sorted(ev["event_type"].unique()))
        d = st.date_input("Jour", dt.date(2026, 4, 25))
        rows = cass.execute("SELECT event_time, user_id, course_id FROM events_by_type_day "
                            "WHERE event_type=%s AND event_date=%s", (t, d))
        st.dataframe(pd.DataFrame(list(rows)), hide_index=True)

# ======================= Neo4j =======================
with tab4:
    st.subheader("Réseau social (graphe)")
    left, right = st.columns(2)
    with left:
        st.markdown("**Top 10 utilisateurs les plus suivis**")
        st.dataframe(cypher("""
            MATCH (u:User)<-[r:FOLLOWS]-()
            RETURN u.user_id AS user_id, u.first_name + ' ' + u.last_name AS nom,
                   u.role AS role, count(r) AS followers
            ORDER BY followers DESC LIMIT 10"""), hide_index=True)
    with right:
        st.markdown("**Followers moyens : enseignants vs étudiants**")
        df = cypher("""
            MATCH (u:User) OPTIONAL MATCH (u)<-[r:FOLLOWS]-()
            WITH u, count(r) AS f
            RETURN u.role AS role, round(avg(f) * 100) / 100 AS followers_moyens""")
        st.bar_chart(df.set_index("role"))

    st.markdown("**Explorer un utilisateur**")
    uid = st.text_input("user_id", "U0030", key="nu")
    a, b = st.columns(2)
    with a:
        st.markdown("Suit :")
        st.dataframe(cypher("""MATCH (:User {user_id:$u})-[:FOLLOWS]->(f:User)
            RETURN f.user_id AS user_id, f.first_name AS prenom, f.role AS role""", u=uid),
                     hide_index=True)
        st.markdown("Suivi par :")
        st.dataframe(cypher("""MATCH (f:User)-[:FOLLOWS]->(:User {user_id:$u})
            RETURN f.user_id AS user_id, f.first_name AS prenom, f.role AS role""", u=uid),
                     hide_index=True)
    with b:
        st.markdown("Suggestions (amis d'amis non suivis) :")
        st.dataframe(cypher("""
            MATCH (me:User {user_id:$u})-[:FOLLOWS]->()-[:FOLLOWS]->(fof:User)
            WHERE fof <> me AND NOT (me)-[:FOLLOWS]->(fof)
            RETURN fof.user_id AS user_id, fof.first_name AS prenom, count(*) AS chemins
            ORDER BY chemins DESC LIMIT 10""", u=uid), hide_index=True)
        st.markdown("Suivis mutuels :")
        st.dataframe(cypher("""
            MATCH (me:User {user_id:$u})-[:FOLLOWS]->(f:User)-[:FOLLOWS]->(me)
            RETURN f.user_id AS user_id, f.first_name AS prenom""", u=uid), hide_index=True)

# ======================= Cohérence =======================
with tab5:
    st.subheader("Cohérence des identifiants entre les 4 bases")
    users_mongo = {d["user_id"] for d in get_mongo().users.find({}, {"user_id": 1})}
    courses_mongo = {d["course_id"] for d in get_mongo().courses.find({}, {"course_id": 1})}
    users_neo = set(cypher("MATCH (u:User) RETURN u.user_id AS id")["id"])
    ev = cassandra_events()
    r = get_redis()
    pipe = r.pipeline()
    for key in r.scan_iter("session:*"):
        pipe.hget(key, "user_id")
    users_redis = set(pipe.execute())
    ratings_users = set(get_mongo().ratings.distinct("user_id"))
    ratings_courses = set(get_mongo().ratings.distinct("course_id"))

    tests = [
        ("Utilisateurs Mongo = Neo4j", users_mongo == users_neo),
        ("user_id des sessions Redis ⊆ Mongo", users_redis <= users_mongo),
        ("user_id des événements Cassandra ⊆ Mongo", set(ev["user_id"]) <= users_mongo),
        ("course_id des événements Cassandra ⊆ Mongo", set(ev["course_id"]) <= courses_mongo),
        ("user_id des notes ⊆ Mongo users", ratings_users <= users_mongo),
        ("course_id des notes ⊆ Mongo courses", ratings_courses <= courses_mongo),
    ]
    for label, ok in tests:
        (st.success if ok else st.error)(("✅ " if ok else "❌ ") + label)
