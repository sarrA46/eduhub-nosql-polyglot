#!/usr/bin/env bash
export MSYS_NO_PATHCONV=1   # évite la conversion de chemins sous Git Bash (Windows)
# Vérification de cohérence entre les 4 bases
echo "--- MongoDB ---"
docker exec eduhub-mongo mongosh --quiet eduhub --eval \
 'print("users="+db.users.countDocuments()+" courses="+db.courses.countDocuments()+" ratings="+db.ratings.countDocuments())'
echo "--- Redis ---"
docker exec eduhub-redis sh -c 'echo "sessions: $(redis-cli --scan --pattern "session:*" | wc -l)"; redis-cli ZCARD trending:courses'
echo "--- Cassandra ---"
docker exec eduhub-cassandra cqlsh -e "SELECT count(*) FROM eduhub.events_by_user; SELECT count(*) FROM eduhub.events_by_course; SELECT count(*) FROM eduhub.events_by_type_day;"
echo "--- Neo4j ---"
docker exec eduhub-neo4j cypher-shell -u neo4j -p password "MATCH (u:User) RETURN count(u) AS users"
echo "--- Cohérence : attendu users=200 (Mongo = Neo4j), events identiques dans les 3 tables ---"
