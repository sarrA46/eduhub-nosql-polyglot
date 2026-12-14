# 🎓 EduHub — Plateforme d'éducation en ligne
**Projet Gestion et Exploration des Données — MongoDB · Cassandra · Redis**

---

## 1. Domaine et spécification des besoins

### 1.1 Domaine
EduHub est une plateforme de cours en ligne (type Udemy / Coursera) : des **formateurs** publient des cours structurés
(modules → leçons : vidéo, quiz, lecture), des **étudiants** s'inscrivent, suivent les leçons, passent des quiz,
postent sur le forum et notent les cours.

### 1.2 Fonctionnalités principales
| Acteur | Fonctionnalités |
|---|---|
| Étudiant | S'inscrire, consulter le catalogue, rechercher un cours (texte), s'inscrire à un cours, regarder une leçon, passer un quiz, télécharger une ressource, poster sur le forum, noter un cours, voir son classement |
| Formateur | Publier un cours, suivre ses inscrits, son chiffre d'affaires et les notes reçues |
| Administrateur | Suivre les KPIs globaux, l'engagement, les cours tendance, détecter les abus (rate limiting) |

### 1.3 Besoins d'analyse et de reporting (KPIs)
| Domaine | KPIs | Tableau de bord |
|---|---|---|
| Business | Nb étudiants / cours / inscriptions, **chiffre d'affaires** (global, par catégorie, par formateur, par mois), **taux de complétion** par cours, note moyenne, distribution des notes, répartition par pays, statut des inscriptions (actif / terminé / abandonné) | Onglet *Business* |
| Engagement | Activité quotidienne par type d'événement, vues / complétions / quiz par cours et par jour, heures de visionnage, historique d'un étudiant, progression par leçon | Onglet *Engagement* |
| Temps réel | **Classement** des étudiants, **cours tendance** (7 j), **visiteurs uniques / jour**, limitation de débit | Onglet *Temps réel* |

---

## 2. Jeux de données

Générateur Python (`Faker`, graine fixe `42` ⇒ reproductible) : `data_generator/generate_data.py`.

| Fichier | Contenu | Volume |
|---|---|---|
| `users.csv` | 25 formateurs + 575 étudiants (pays, date d'inscription) | 600 |
| `courses.json` | 40 cours, 8 catégories, **modules et leçons imbriqués** | 40 cours / 722 leçons |
| `enrollments.csv` | inscriptions avec progression, statut, prix payé | ≈ 2 600 |
| `reviews.csv` | avis (note 1-5 + commentaire) | ≈ 800 |
| `events.csv` | **journal d'activité** (video_play, video_complete, quiz_submit, resource_download, forum_post) | ≈ 48 000 |

**Identifiants partagés** (cohérents dans tous les fichiers et toutes les bases) :
`user_id`, `course_id`, `lesson_id`.

Le générateur respecte les règles métier : un étudiant ne note que les cours auxquels il est inscrit et dont il a
suivi ≥ 50 %, les événements sont postérieurs à la date d'inscription, un cours « terminé » a 100 % de progression, etc.

---

## 3. Choix des SGBD (polyglot persistence)

```
                 ┌────────────────────────────┐
                 │  Générateur de données     │  CSV / JSON (user_id, course_id, lesson_id)
                 └──────────────┬─────────────┘
          ┌─────────────────────┼─────────────────────┐
          ▼                     ▼                     ▼
   ┌────────────┐        ┌────────────┐        ┌────────────┐
   │  MongoDB   │        │ Cassandra  │        │   Redis    │
   │  Données   │        │  Journal   │        │  Données   │
   │  métier    │        │  d'activité│        │  chaudes   │
   └─────┬──────┘        └─────┬──────┘        └─────┬──────┘
         └──────────── analytics.py / services.py ───┘
                              │
                     Dashboard Streamlit
```

| SGBD | Rôle dans EduHub | Pourquoi ce choix |
|---|---|---|
| **MongoDB** (document) | Utilisateurs, **catalogue de cours**, inscriptions, avis | Un cours est naturellement un **document hiérarchique** (modules → leçons) lu d'un seul bloc ; schéma flexible (types de leçons différents) ; **pipelines d'agrégation** puissants (`$lookup`, `$group`) pour le reporting ; index texte pour la recherche |
| **Cassandra** (colonnes larges) | **Journal d'événements** (logs), compteurs, progression | Volume d'écriture énorme et croissant (chaque clic = 1 ligne) ; écritures très rapides (LSM-tree), scalabilité horizontale, données **séries temporelles** ; requêtes connues à l'avance (modélisation orientée requêtes) ; **compteurs** natifs |
| **Redis** (clé-valeur en mémoire) | Classements, cours tendance, visiteurs uniques, sessions, anti-abus, cache | Latence < 1 ms ; structures adaptées : **Sorted Set** (classement), **HyperLogLog** (unique visitors, 12 Ko/jour), **TTL** (sessions), `INCR` atomique (rate limiting) |

**Pourquoi pas un seul SGBD ?** Aucun ne couvre à la fois (a) des documents riches interrogés en agrégation,
(b) des millions d'événements en écriture continue et (c) des classements temps réel. Chaque base fait ce
qu'elle fait de mieux ; les identifiants communs servent de « clé de jointure » applicative.

**Environnement reproductible** : `docker-compose.yml` (mongo:7, cassandra:4.1, redis:7, volumes persistants).

---

## 4. Modélisation par SGBD

### 4.1 MongoDB — 4 collections
```jsonc
// courses : DOCUMENT IMBRIQUÉ (embedding) - on lit un cours entier en 1 requête
{ "course_id": 12, "title": "Docker et conteneurs", "category": "Cloud & DevOps", "level": "Débutant",
  "price": 49, "instructor_id": 7, "tags": ["cloud & devops","débutant"],
  "rating_avg": 4.3, "rating_count": 18, "students_count": 77,        // champs DÉNORMALISÉS
  "modules": [ { "module_id": 1, "title": "Module 1",
                 "lessons": [ { "lesson_id": 301, "title": "...", "type": "video", "duration_min": 14 } ] } ] }

// enrollments : RÉFÉRENCES (user_id, course_id) - relation N-N, volume élevé
{ "enrollment_id": 55, "user_id": 140, "course_id": 12, "enrolled_at": ISODate, "progress_pct": 60,
  "status": "active", "price_paid": 39.2 }
```
`users` (user_id, full_name, email, role, country, signup_date) et `reviews` (user_id, course_id, rating, comment, created_at).

**Embedding vs référence :** les leçons sont **embarquées** (toujours lues avec le cours, bornées en taille) ;
les inscriptions et avis sont **référencés** (non bornés, interrogés indépendamment).
**Dénormalisation :** `rating_avg`, `rating_count`, `students_count` sont stockés dans le cours pour afficher le catalogue sans jointure.

**Index :** `user_id` (unique), `email` (unique), `(user_id, course_id)` unique sur inscriptions et avis
(empêche les doublons), `(category, rating_avg)`, index **texte** `(title, tags)`, `course_id`.

### 4.2 Cassandra — une table par requête
| Table | Clé de partition / clustering | Requête servie |
|---|---|---|
| `events_by_user` | `(user_id)` / `event_time DESC, event_id` | Historique récent d'un étudiant |
| `events_by_course_day` | `(course_id, day)` / `event_time DESC, event_id` | Activité d'un cours un jour donné |
| `course_daily_stats` | `(course_id)` / `day DESC` — compteurs | Courbe quotidienne d'un cours |
| `daily_activity` | `(day)` / `event_type` — compteur | Activité globale de la plateforme |
| `lesson_progress` | `(user_id, course_id)` / `lesson_id` | Leçons terminées par étudiant et cours |

Points clés : **bucketing par jour** dans la clé de partition (évite les partitions illimitées), **duplication
volontaire** des événements dans 2 tables (une par axe de lecture), **tables de compteurs** pré-agrégées à l'écriture,
`event_id` en clustering pour garantir l'unicité de deux événements simultanés.

### 4.3 Redis — structures et clés
| Clé | Type | Usage |
|---|---|---|
| `leaderboard:global`, `leaderboard:course:{id}` | ZSET | Classement par points (`ZINCRBY`, `ZREVRANGE`) |
| `trending:courses:7d` | ZSET | Cours les plus lus sur 7 jours |
| `dau:{YYYY-MM-DD}` | HyperLogLog | Visiteurs uniques/jour (`PFADD`, `PFCOUNT`) — estimation ~0,8 % d'erreur |
| `session:{token}` | HASH + TTL 1800 s | Sessions qui expirent seules |
| `ratelimit:{user}:{minute}` | STRING + EXPIRE | Max 20 actions/min/utilisateur |
| `user:{id}`, `course:{id}` | HASH | Cache d'affichage (noms, titres) |

**Barème de points :** video_complete = 10, quiz = score/10, forum_post = 5, téléchargement = 1.

---

## 5. Installation et exécution

Prérequis : Docker, Python ≥ 3.10.

```bash
./run.sh                    # tout-en-un
```
ou étape par étape :
```bash
pip install -r requirements.txt
docker compose up -d                       # attendre ~1-2 min que Cassandra démarre
python data_generator/generate_data.py     # 1. génération CSV/JSON
python src/load_mongo.py                   # 2. chargement MongoDB
python src/load_cassandra.py               #    chargement Cassandra (crée le schéma)
python src/load_redis.py                   #    chargement Redis
python src/crud_demo.py                    # 3. démo CRUD sur les 3 bases
python src/analytics.py                    # 4. requêtes analytiques en console
streamlit run dashboard/app.py             # 5. dashboard : http://localhost:8501
```

### Arborescence
```
eduhub/
├── docker-compose.yml        # 3 SGBD
├── run.sh · requirements.txt · README.md
├── data_generator/generate_data.py
├── data/                     # CSV + JSON générés
├── cassandra/schema.cql      # schéma CQL commenté
├── src/
│   ├── config.py             # paramètres de connexion
│   ├── services.py           # connexions + log_event / enroll / rate limit (multi-bases)
│   ├── load_mongo.py · load_cassandra.py · load_redis.py
│   ├── crud_demo.py          # Create/Read/Update/Delete x 3 SGBD
│   └── analytics.py          # requêtes analytiques
└── dashboard/app.py          # dashboard Streamlit (bonus front-end)
```

---

## 6. Requêtes et analyses (exemples)

**MongoDB** — CA par catégorie (jointure + agrégation) :
```js
db.enrollments.aggregate([
  { $lookup: { from: "courses", localField: "course_id", foreignField: "course_id", as: "c" } },
  { $unwind: "$c" },
  { $group: { _id: "$c.category", revenue: { $sum: "$price_paid" }, n: { $sum: 1 } } },
  { $sort: { revenue: -1 } } ])
```
Autres : taux de complétion par cours (`$cond`), top formateurs (double `$lookup`), inscriptions par mois
(`$dateToString`), recherche plein texte (`$text`), cours les mieux notés (champs dénormalisés).

**Cassandra (CQL)** :
```sql
SELECT * FROM events_by_user WHERE user_id = 100 LIMIT 20;                      -- historique
SELECT * FROM events_by_course_day WHERE course_id = 3 AND day = '2026-11-15';  -- cours / jour
SELECT day, views, completions FROM course_daily_stats WHERE course_id = 3 LIMIT 30;
SELECT count(*) FROM lesson_progress WHERE user_id = 100 AND course_id = 3;
```
**Redis** :
```
ZREVRANGE leaderboard:global 0 9 WITHSCORES      # top 10
ZREVRANGE trending:courses:7d 0 4 WITHSCORES     # cours tendance
PFCOUNT dau:2026-11-29                           # visiteurs uniques
```

## 7. Dashboards (bonus front-end)
Application **Streamlit + Plotly**, 4 onglets : *Business* (MongoDB, 6 KPIs + 8 graphiques/tables), *Engagement*
(Cassandra, activité globale, analyse par cours, historique étudiant), *Temps réel* (Redis : classement, tendance,
DAU), *Simulateur* : une action saisie est écrite en direct dans Cassandra + Redis (`log_event`) avec rate limiting,
et l'inscription est écrite dans MongoDB — **démonstration vivante de l'architecture multi-bases**.

---

## 8. Guide de soutenance (maîtrise du code)

**Questions probables et réponses**

1. *Pourquoi 3 SGBD ?* → Polyglot persistence : chaque besoin (documents riches, logs massifs, temps réel) a sa techno ; voir §3.
2. *Pourquoi Cassandra n'a pas de JOIN / pourquoi dupliquer les données ?* → Modèle orienté requêtes : on conçoit une table par lecture pour qu'elle touche **une seule partition**. Le stockage est bon marché, la latence non.
3. *À quoi sert `(course_id, day)` comme clé de partition ?* → Borner la taille des partitions (une partition = un cours × un jour) et répartir la charge.
4. *Pourquoi les compteurs sont dans des tables séparées ?* → Contrainte Cassandra : une table de compteurs ne peut contenir que des colonnes counter (hors clé).
5. *Pourquoi embarquer les leçons dans le cours Mongo mais pas les inscriptions ?* → Embedding pour les données bornées lues ensemble ; référence pour les collections non bornées (limite 16 Mo/document, accès indépendant).
6. *Que se passe-t-il si Redis redémarre ?* → AOF activé (`--appendonly yes`) ; de plus tout est **reconstructible** depuis Cassandra/CSV (`load_redis.py`) : Redis n'est pas la source de vérité.
7. *HyperLogLog : exact ?* → Non, estimation probabiliste (~0,81 % d'erreur) mais mémoire constante (12 Ko).
8. *Comment garantir la cohérence des ids entre bases ?* → Les ids naissent dans le générateur ; en production, `log_event()` (services.py) écrit dans les deux bases avec les mêmes ids. Limite : pas de transaction distribuée ⇒ cohérence **éventuelle**.
9. *Comment éviter qu'un utilisateur s'inscrive 2 fois ?* → Index unique `(user_id, course_id)` dans MongoDB.
10. *Théorème CAP ?* → MongoDB (replica set) : CP ; Cassandra : AP avec cohérence ajustable (`QUORUM`) ; Redis (instance simple) : cohérence forte, disponibilité limitée.

**Répartition conseillée (à adapter à votre groupe)** : un membre par SGBD (modélisation + chargement + requêtes),
un membre pour le générateur + dashboard. Chacun doit savoir expliquer **ses** fichiers *et* le schéma global.

**Limites et évolutions** : cluster Cassandra à 3 nœuds (RF=3), replica set MongoDB, pub/sub Redis pour notifications,
recommandations par graphe (Neo4j) en 4ᵉ SGBD, authentification réelle.
