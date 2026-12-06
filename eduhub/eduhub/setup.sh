#!/usr/bin/env bash
export MSYS_NO_PATHCONV=1   # évite la conversion de chemins sous Git Bash (Windows)
# EduHub - installation complète. Lancer depuis le dossier du projet : bash setup.sh
set -e

echo "== 1. Génération des CSV =="
python generate_data.py || python3 generate_data.py

echo "== 2. Démarrage des 4 bases (attend le statut healthy, 1 à 3 min) =="
docker compose up -d --wait

echo "== 3. MongoDB =="
for c in users courses ratings; do
  docker exec eduhub-mongo mongoimport --db eduhub --collection $c \
    --type csv --headerline --drop --file /imports/$c.csv
done
docker exec eduhub-mongo mongosh --quiet /imports/init.js

echo "== 4. Redis =="
docker exec eduhub-redis sh -c "redis-cli < /imports/sessions.redis" > /dev/null
docker exec eduhub-redis redis-cli DBSIZE

echo "== 5. Cassandra =="
docker exec eduhub-cassandra cqlsh -f /imports/schema.cql
docker exec eduhub-cassandra cqlsh -f /imports/load.cql

echo "== 6. Neo4j =="
docker exec eduhub-neo4j cypher-shell -u neo4j -p password -f /import/load.cypher

echo "== Terminé. Lance : bash verify.sh =="
