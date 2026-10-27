#!/bin/bash
# managed by project-template: change it upstream

# Runs once, on the first start of an empty compose volume. Staging and prod roles come from infra or the managed DB.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v migrator_password="$MIGRATOR_PASSWORD" -v app_password="$APP_PASSWORD" <<'SQL'
CREATE ROLE migrator LOGIN CREATEDB PASSWORD :'migrator_password';
CREATE ROLE app LOGIN PASSWORD :'app_password';
SQL

for db in $DB_NAMES; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres -v db="$db" <<'SQL'
CREATE DATABASE :"db" OWNER migrator;
SQL
done
