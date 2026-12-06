DROP KEYSPACE IF EXISTS eduhub;

CREATE KEYSPACE eduhub
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE eduhub;

-- Q1 : événements d'un utilisateur (les plus récents d'abord)
CREATE TABLE events_by_user (
  user_id      text,
  event_time   timestamp,
  event_id     text,
  course_id    text,
  event_type   text,
  duration_sec int,
  event_date   date,
  PRIMARY KEY ((user_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- Q2 : événements d'un cours
CREATE TABLE events_by_course (
  course_id    text,
  event_time   timestamp,
  event_id     text,
  user_id      text,
  event_type   text,
  duration_sec int,
  event_date   date,
  PRIMARY KEY ((course_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- Q3 : événements d'un type pour un jour donné
CREATE TABLE events_by_type_day (
  event_type   text,
  event_date   date,
  event_time   timestamp,
  event_id     text,
  user_id      text,
  course_id    text,
  duration_sec int,
  PRIMARY KEY ((event_type, event_date), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
