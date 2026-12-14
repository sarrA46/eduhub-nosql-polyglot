-- ============================================================
-- EduHub - Schéma Cassandra (modélisation orientée REQUÊTES)
-- Règle d'or : une table par requête, on dénormalise.
-- ============================================================
CREATE KEYSPACE IF NOT EXISTS eduhub
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE eduhub;

-- Q1 : "Historique d'activité d'un étudiant (les plus récents d'abord)"
-- Partition = user_id ; clustering = temps décroissant
CREATE TABLE IF NOT EXISTS events_by_user (
  user_id      int,
  event_time   timestamp,
  event_id     uuid,
  course_id    int,
  lesson_id    int,
  event_type   text,
  duration_sec int,
  score        int,
  PRIMARY KEY ((user_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- Q2 : "Activité d'un cours un jour donné"
-- Partition composite (course_id, day) => évite les partitions géantes (bucketing par jour)
CREATE TABLE IF NOT EXISTS events_by_course_day (
  course_id    int,
  day          date,
  event_time   timestamp,
  event_id     uuid,
  user_id      int,
  lesson_id    int,
  event_type   text,
  duration_sec int,
  score        int,
  PRIMARY KEY ((course_id, day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- Q3 : "Statistiques quotidiennes d'un cours" (compteurs, alimentés à l'écriture)
CREATE TABLE IF NOT EXISTS course_daily_stats (
  course_id        int,
  day              date,
  views            counter,
  completions      counter,
  quiz_submissions counter,
  watch_seconds    counter,
  PRIMARY KEY ((course_id), day)
) WITH CLUSTERING ORDER BY (day DESC);

-- Q4 : "Activité globale de la plateforme par jour et par type d'événement"
CREATE TABLE IF NOT EXISTS daily_activity (
  day        date,
  event_type text,
  total      counter,
  PRIMARY KEY ((day), event_type)
);

-- Q5 : "Leçons terminées par un étudiant dans un cours" (progression)
CREATE TABLE IF NOT EXISTS lesson_progress (
  user_id      int,
  course_id    int,
  lesson_id    int,
  completed_at timestamp,
  PRIMARY KEY ((user_id, course_id), lesson_id)
);
