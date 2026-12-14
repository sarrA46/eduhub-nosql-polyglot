#!/usr/bin/env bash
# Lance tout le pipeline : conteneurs -> données -> chargement -> dashboard
set -e
cd "$(dirname "$0")"
pip install -r requirements.txt
docker compose up -d
echo "Génération des données..."
python data_generator/generate_data.py
echo "Chargement MongoDB..."   && python src/load_mongo.py
echo "Chargement Cassandra (patienter : démarrage ~1-2 min)..." && python src/load_cassandra.py
echo "Chargement Redis..."     && python src/load_redis.py
echo "Démo CRUD..."            && python src/crud_demo.py
streamlit run dashboard/app.py
