CREATE CONSTRAINT user_id_unique IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE;

MATCH (n) DETACH DELETE n;

LOAD CSV WITH HEADERS FROM 'file:///users.csv' AS row
CREATE (:User {user_id: row.user_id, first_name: row.first_name, last_name: row.last_name,
               role: row.role, country: row.country});

LOAD CSV WITH HEADERS FROM 'file:///relationships.csv' AS row
MATCH (a:User {user_id: row.from_user_id}), (b:User {user_id: row.to_user_id})
CREATE (a)-[:FOLLOWS {since: date(row.since)}]->(b);

MATCH (u:User) RETURN count(u) AS users;
MATCH ()-[r:FOLLOWS]->() RETURN count(r) AS follows;
