"""Configuration centrale d'EduHub (modifiable via variables d'environnement)."""
import os
from datetime import datetime
from pathlib import Path

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = "eduhub"

CASSANDRA_HOSTS = os.getenv("CASSANDRA_HOST", "127.0.0.1").split(",")
CASSANDRA_PORT = int(os.getenv("CASSANDRA_PORT", "9042"))
CASSANDRA_KEYSPACE = "eduhub"

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SCHEMA_CQL = ROOT / "cassandra" / "schema.cql"

# "Date du jour" des données générées (les données s'arrêtent à cette date)
REFERENCE_NOW = datetime(2026, 11, 30, 23, 59, 59)
