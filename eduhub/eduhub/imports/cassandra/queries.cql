-- docker exec eduhub-cassandra cqlsh -f /imports/queries.cql
USE eduhub;

-- 1. Enregistrer un événement (dans les 3 tables)
INSERT INTO events_by_user (user_id, event_time, event_id, course_id, event_type, duration_sec, event_date)
VALUES ('U0050', '2026-05-01 10:00:00', 'E999999', 'C001', 'quiz_done', 120, '2026-05-01');
INSERT INTO events_by_course (course_id, event_time, event_id, user_id, event_type, duration_sec, event_date)
VALUES ('C001', '2026-05-01 10:00:00', 'E999999', 'U0050', 'quiz_done', 120, '2026-05-01');
INSERT INTO events_by_type_day (event_type, event_date, event_time, event_id, user_id, course_id, duration_sec)
VALUES ('quiz_done', '2026-05-01', '2026-05-01 10:00:00', 'E999999', 'U0050', 'C001', 120);

-- 2. Événements d'un utilisateur (10 derniers)
SELECT * FROM events_by_user WHERE user_id = 'U0050' LIMIT 10;

-- 3. Événements d'un utilisateur sur une période
SELECT event_time, event_type, course_id FROM events_by_user
WHERE user_id = 'U0050' AND event_time >= '2026-03-01' AND event_time < '2026-05-02';

-- 4. Événements d'un cours
SELECT * FROM events_by_course WHERE course_id = 'C001' LIMIT 10;

-- 5. Événements d'un type pour un jour
SELECT * FROM events_by_type_day WHERE event_type = 'quiz_done' AND event_date = '2026-05-01';

-- 6. Comptage des événements d'un utilisateur
SELECT count(*) FROM events_by_user WHERE user_id = 'U0050';
