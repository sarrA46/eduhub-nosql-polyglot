-- Colonnes dans l'ordre exact du fichier events.csv
COPY eduhub.events_by_user (event_id, user_id, course_id, event_type, event_time, duration_sec, event_date)
  FROM '/imports/events.csv' WITH HEADER = TRUE;

COPY eduhub.events_by_course (event_id, user_id, course_id, event_type, event_time, duration_sec, event_date)
  FROM '/imports/events.csv' WITH HEADER = TRUE;

COPY eduhub.events_by_type_day (event_id, user_id, course_id, event_type, event_time, duration_sec, event_date)
  FROM '/imports/events.csv' WITH HEADER = TRUE;
