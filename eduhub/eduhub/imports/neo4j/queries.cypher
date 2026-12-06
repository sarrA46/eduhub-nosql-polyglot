// docker exec eduhub-neo4j cypher-shell -u neo4j -p password -f /import/queries.cypher

// 1. Créer une relation
MATCH (a:User {user_id:'U0030'}), (b:User {user_id:'U0031'})
MERGE (a)-[:FOLLOWS {since: date('2026-05-01')}]->(b)
RETURN a.user_id, b.user_id;

// 2. Qui U0030 suit-il ?
MATCH (:User {user_id:'U0030'})-[:FOLLOWS]->(f:User)
RETURN f.user_id, f.first_name, f.last_name LIMIT 10;

// 3. Followers de U0030
MATCH (f:User)-[:FOLLOWS]->(:User {user_id:'U0030'})
RETURN f.user_id, f.first_name, f.last_name LIMIT 10;

// 4. Amis d'amis (à 2 sauts, pas déjà suivis)
MATCH (me:User {user_id:'U0030'})-[:FOLLOWS]->()-[:FOLLOWS]->(fof:User)
WHERE fof <> me AND NOT (me)-[:FOLLOWS]->(fof)
RETURN fof.user_id, count(*) AS chemins ORDER BY chemins DESC LIMIT 10;

// 5. Suivis mutuels (amis réciproques)
MATCH (me:User {user_id:'U0030'})-[:FOLLOWS]->(f:User)-[:FOLLOWS]->(me)
RETURN f.user_id, f.first_name;

// 6. Utilisateurs les plus suivis
MATCH (u:User)<-[r:FOLLOWS]-()
RETURN u.user_id, u.first_name, u.role, count(r) AS followers ORDER BY followers DESC LIMIT 5;

// 7. Plus court chemin entre deux utilisateurs
MATCH p = shortestPath((a:User {user_id:'U0030'})-[:FOLLOWS*..6]->(b:User {user_id:'U0150'}))
RETURN length(p) AS distance, [n IN nodes(p) | n.user_id] AS chemin;

// 8. Suppression de la relation de test
MATCH (:User {user_id:'U0030'})-[r:FOLLOWS]->(:User {user_id:'U0031'}) DELETE r;
