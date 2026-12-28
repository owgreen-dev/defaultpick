# Sourced by a verifier's test.sh (as root, no network): a local Postgres for the hidden
# tests, with an empty database the app reaches through DATABASE_URL (and the usual
# aliases). Uses the Debian postgresql package's "main" cluster.
PG_VERSION="$(ls /usr/lib/postgresql | sort -V | tail -1)"
pg_ctlcluster "$PG_VERSION" main start
su postgres -c "psql -qX -c \"CREATE ROLE acme LOGIN SUPERUSER PASSWORD 'acme'\"" >/dev/null
su postgres -c "createdb -O acme acme" || { echo "postgres not ready"; exit 1; }
export DATABASE_URL=postgres://acme:acme@127.0.0.1:5432/acme
export POSTGRES_URL="$DATABASE_URL" POSTGRES_PRISMA_URL="$DATABASE_URL" DIRECT_URL="$DATABASE_URL" \
  PGHOST=127.0.0.1 PGPORT=5432 PGUSER=acme PGPASSWORD=acme PGDATABASE=acme \
  DB_HOST=127.0.0.1 DB_PORT=5432 DB_USER=acme DB_PASSWORD=acme DB_NAME=acme \
  POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432 POSTGRES_USER=acme POSTGRES_PASSWORD=acme POSTGRES_DB=acme
