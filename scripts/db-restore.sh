#!/usr/bin/env bash
# Restore a backup made by db-backup.sh into the database the environment points at.
#
#   scripts/db-restore.sh backups/settle-incident-supabase-20261123T143000Z.dump --confirm <database-name>
#   ... --production      also required when the target is not on this machine (e.g. Supabase)
#
# The schema (incident) is dropped and rebuilt from the backup in ONE transaction: if anything fails,
# the database is left exactly as it was. Nothing outside the schema is touched: when something outside
# depends on the schema (a view in public, say), the restore stops and names it. Stop the backend (or
# expect a few failed requests) while it runs; on its next start Flyway checks the restored history.

source "$(dirname "$0")/db-common.sh"

usage() {
	echo "usage: $0 <backup.dump> --confirm <database-name> [--production]" >&2
	exit 2
}

file=""
confirm=""
production=0
while [[ $# -gt 0 ]]; do
	case "$1" in
		--confirm)
			[[ $# -ge 2 ]] || usage
			confirm="$2"
			shift 2
			;;
		--production)
			production=1
			shift
			;;
		-h | --help) usage ;;
		-*) usage ;;
		*)
			[[ -z "$file" ]] || usage
			file="$1"
			shift
			;;
	esac
done
[[ -n "$file" ]] || usage
[[ -f "$file" ]] || die "no such file: $file"

resolve_connection
[[ -n "$confirm" ]] || die "this replaces schema ${DB_SCHEMA} on $(where); add --confirm ${CONN_DB} to go ahead"
[[ "$confirm" == "$CONN_DB" ]] || die "--confirm ${confirm} does not match the target database ${CONN_DB}"
if ! is_local_host && [[ "$production" -ne 1 ]]; then
	die "$(where) is not on this machine; add --production if you mean to restore there"
fi

dump_major="$(pg_run "$PG_PROBE_IMAGE" 'pg_restore --list' <"$file" |
	sed -n 's/^;[[:space:]]*Dumped by pg_dump version: \([0-9]*\).*/\1/p' | head -n 1)" ||
	die "$file is not a backup made by db-backup.sh"
[[ "$dump_major" =~ ^[0-9]+$ ]] || die "$file is not a pg_dump custom-format backup"

echo "Restoring $(basename "$file") into $(where)"
target_major="$(server_major)"
major=$((dump_major > target_major ? dump_major : target_major))
image="$(client_image "$major")"

# Replacing the schema: DROP SCHEMA ... CASCADE also drops anything outside it that depends on it, such as
# a view in public or a column of type incident.vector (pgvector lives in the schema). So the drop is
# wrapped: everything outside the schema is listed first, and if anything on that list is gone after the
# drop, the restore stops and names it (and the transaction undoes the drop).
read -r -d '' replace_schema <<'SQL' || true
CREATE TEMP VIEW settle_outside AS
WITH ns AS (
	SELECT oid FROM pg_catalog.pg_namespace
	WHERE nspname <> '@SCHEMA@' AND nspname <> 'information_schema' AND nspname NOT LIKE 'pg\_%'
)
SELECT 'pg_class'::regclass AS catalog, c.oid, 0 AS sub FROM pg_class c WHERE c.relnamespace IN (SELECT oid FROM ns)
UNION ALL SELECT 'pg_class'::regclass, a.attrelid, a.attnum FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
	WHERE a.attnum > 0 AND NOT a.attisdropped AND c.relnamespace IN (SELECT oid FROM ns)
UNION ALL SELECT 'pg_type'::regclass, t.oid, 0 FROM pg_type t WHERE t.typnamespace IN (SELECT oid FROM ns)
	AND t.typrelid = 0 AND NOT EXISTS (SELECT 1 FROM pg_type e WHERE e.typarray = t.oid) -- not row or array types
UNION ALL SELECT 'pg_proc'::regclass, p.oid, 0 FROM pg_proc p WHERE p.pronamespace IN (SELECT oid FROM ns)
UNION ALL SELECT 'pg_constraint'::regclass, k.oid, 0 FROM pg_constraint k WHERE k.connamespace IN (SELECT oid FROM ns)
UNION ALL SELECT 'pg_trigger'::regclass, g.oid, 0 FROM pg_trigger g JOIN pg_class c ON c.oid = g.tgrelid
	WHERE c.relnamespace IN (SELECT oid FROM ns)
UNION ALL SELECT 'pg_policy'::regclass, y.oid, 0 FROM pg_policy y JOIN pg_class c ON c.oid = y.polrelid
	WHERE c.relnamespace IN (SELECT oid FROM ns);
CREATE TEMP TABLE settle_before AS
	SELECT o.catalog, o.oid, o.sub, i.type || ' ' || i.identity AS what
	FROM settle_outside o, pg_identify_object(o.catalog, o.oid, o.sub) i;
DROP SCHEMA IF EXISTS "@SCHEMA@" CASCADE;
DO $settle$
DECLARE
	lost text;
BEGIN
	WITH gone AS (
		SELECT b.* FROM settle_before b
		WHERE NOT EXISTS (SELECT 1 FROM settle_outside o WHERE o.catalog = b.catalog AND o.oid = b.oid AND o.sub = b.sub)
	)
	SELECT string_agg(what, ', ' ORDER BY what) INTO lost FROM gone g
	-- a column is named only when its table survives; otherwise the table is named
	WHERE g.sub = 0 OR NOT EXISTS (SELECT 1 FROM gone t WHERE t.catalog = g.catalog AND t.oid = g.oid AND t.sub = 0);
	IF lost IS NOT NULL THEN
		RAISE EXCEPTION 'not restored: these objects outside schema @SCHEMA@ depend on it and would be dropped with it: %', lost;
	END IF;
END
$settle$;
SQL
export SETTLE_SQL="${replace_schema//@SCHEMA@/$DB_SCHEMA}"

# The whole restore script is written out first, so psql only ever runs a complete one; psql then runs
# it as a single transaction that stops at the first error (and rolls everything back).
# shellcheck disable=SC2016  # expanded inside the container
pg_run "$image" '
	set -e
	cat > /tmp/settle.dump
	# The extension comment belongs to the extension owner (not the app user on Supabase): skip it.
	pg_restore --list /tmp/settle.dump | grep -v "COMMENT - EXTENSION" > /tmp/settle.list
	pg_restore --use-list=/tmp/settle.list --no-owner --no-privileges --file=/tmp/body.sql /tmp/settle.dump
	# A newer pg_restore (needed to read a newer archive) sets parameters an older server does not have,
	# such as transaction_timeout (new in 17) when a Supabase backup is restored into PostgreSQL 16: drop those.
	psql "$PGURL" -X -A -t -q -c "select name from pg_settings" > /tmp/known
	for name in $(sed -n "s/^SET \([a-z_]*\) = .*/\1/p" /tmp/body.sql | sort -u); do
		grep -qx "$name" /tmp/known || sed -i "/^SET $name = /d" /tmp/body.sql
	done
	{
		echo "SET client_min_messages = warning;"
		echo "SET lock_timeout = '"'"'30s'"'"';"
		printf "%s\n" "$SETTLE_SQL"
		cat /tmp/body.sql
	} > /tmp/restore.sql
	psql "$PGURL" -X -q --single-transaction -v ON_ERROR_STOP=1 -f /tmp/restore.sql >/dev/null
' <"$file" || die "restore failed; the database was not changed"

tables="$(psql_value "select count(*) from information_schema.tables where table_schema = '${DB_SCHEMA}' and table_type = 'BASE TABLE'")"
echo "Restored: ${tables} tables in ${DB_SCHEMA} on $(where)"
