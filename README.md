EduHub – Plateforme e-learning (persistance NoSQL polyglotte)

Mini-projet BD NoSQL – 2ème SDIA – IIT – AU 2026

Équipe : Sarra · Jamila · Dhekra


 Description

EduHub est une plateforme e-learning (étudiants, enseignants, cours, notes, sessions, événements d'activité, relations sociales).

Ce projet ne développe pas la plateforme complète : il conçoit et implémente sa couche de persistance. Chaque type de donnée est stocké dans la base NoSQL la plus adaptée à son usage (polyglot persistence), avec des identifiants partagés (user_id, course_id) pour garder la cohérence entre les bases.

 Architecture
Base	Modèle	Rôle dans EduHub	Port
MongoDB	Document	Utilisateurs, catalogue de cours, notations	27017
Redis	Clé-valeur	Sessions (avec TTL), classement des cours tendance	6379
Cassandra	Colonnes larges	Événements d'activité (forte volumétrie)	9042
Neo4j	Graphe	Relations sociales (qui suit qui)	7474 / 7687
generate_data.py → CSV (imports/) → setup.sh → 4 bases (Docker) → dashboard.py
   (Python/Faker)                    (chargement)                  (Streamlit)
 Données (générées avec Python + Faker, SEED = 2026)
Fichier	Contenu	Volume	Base cible
users.csv	Étudiants et enseignants	200	MongoDB, Neo4j
courses.csv	Catalogue de cours	60	MongoDB
ratings.csv	Notes (1 à 5) et commentaires	1000	MongoDB
sessions.csv / sessions.redis	Sessions de connexion	150	Redis
events.csv	Événements (vidéo vue, quiz, leçon terminée...)	5000	Cassandra
relationships.csv	Relations FOLLOWS	600	Neo4j

La génération produit uniquement des fichiers : elle ne modifie aucune base.

 Modélisation
MongoDB : collections users, courses, ratings. Index uniques sur user_id, course_id, email ; index texte sur title et description ; index sur ratings.user_id et ratings.course_id.
Redis : session:<id> (Hash + EXPIRE), user_sessions:<user_id> (Set), trending:courses (Sorted Set).
Cassandra (keyspace eduhub) : une table par requête :
events_by_user – clé de partition user_id
events_by_course – clé de partition course_id
events_by_type_day – clé de partition (event_type, event_date)
Neo4j : nœuds (:User) avec contrainte d'unicité sur user_id, relations (:User)-[:FOLLOWS {since}]->(:User).
 Prérequis
Docker Desktop (démarré)
Python 3.9 ou plus
Git Bash (sous Windows) pour lancer les scripts .sh
 Installation et lancement
bash
git clone https://github.com/sarrA46/eduhub-nosql-polyglot.git
cd eduhub-nosql-polyglot

pip install -r requirements.txt
bash setup.sh      # génère les CSV, lance les 4 bases, charge les données
bash verify.sh     # vérifie la cohérence entre les bases

La première exécution télécharge les images Docker (plusieurs minutes). Cassandra met 1 à 3 minutes à devenir healthy.

Pour tout réinitialiser : docker compose down -v puis bash setup.sh.

 Requêtes
bash
# MongoDB : utilisateurs, cours, notations, agrégations
docker exec eduhub-mongo mongosh --quiet /imports/queries.js

# Redis : sessions (créer, retrouver, vérifier, supprimer) et cours tendance
docker exec eduhub-redis sh -c "redis-cli < /imports/queries.redis"

# Cassandra : événements par utilisateur, par cours, par type et par jour
docker exec eduhub-cassandra cqlsh -f /imports/queries.cql

# Neo4j : relations, amis d'amis, plus suivis, plus court chemin
docker exec eduhub-neo4j cypher-shell -u neo4j -p password -f /import/queries.cypher

Neo4j Browser : http://localhost:7474 (utilisateur neo4j, mot de passe password).

 Dashboard (Streamlit)
bash
python -m streamlit run dashboard.py

Ouvrir http://localhost:8501. Six onglets :

Onglet	Indicateurs
Vue d'ensemble	Utilisateurs, cours, notes, sessions, événements, relations
MongoDB	Top cours par note moyenne, répartition des notes, note par catégorie, utilisateurs par pays, notes par mois, recherche de cours
Redis	Cours tendance, sessions par appareil, gestion de session en direct
Cassandra	Événements par type et par jour, utilisateurs et cours les plus actifs, requêtes par clé de partition
Neo4j	Utilisateurs les plus suivis, followers moyens par rôle, suggestions « amis d'amis »
Cohérence	Tests de cohérence des identifiants entre les 4 bases
🔗 Cohérence des identifiants

user_id et course_id sont identiques dans toutes les bases. L'onglet Cohérence du dashboard et le script verify.sh le vérifient (même nombre d'utilisateurs dans MongoDB et Neo4j, identifiants des événements, sessions et notes présents dans MongoDB).

 Structure du projet
.
├── compose.yml          # 4 services Docker (MongoDB, Redis, Cassandra, Neo4j)
├── generate_data.py     # génération déterministe des CSV (Python + Faker)
├── setup.sh             # génération + démarrage + chargement des 4 bases
├── verify.sh            # comptages de vérification
├── dashboard.py         # dashboard Streamlit
├── requirements.txt
└── imports/
    ├── mongo/           # init.js, queries.js
    ├── redis/           # queries.redis
    ├── cassandra/       # schema.cql, load.cql, queries.cql
    └── neo4j/           # load.cypher, queries.cypher
 Notes
Les sessions Redis expirent automatiquement (TTL) : leur nombre diminue avec le temps. Relancer bash setup.sh les recharge.
Cassandra est modélisée à partir des requêtes : les mêmes événements sont stockés dans 3 tables, chacune avec sa propre clé de partition.
Les fichiers CSV ne sont pas versionnés : ils se régénèrent avec generate_data.py.
