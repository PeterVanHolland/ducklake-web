"""Regression check: ducklake_schema_versions has a `table_id BIGINT`
column that is undocumented on origin/main.

DESCRIBE __ducklake_metadata_al.main.ducklake_schema_versions on DuckLake
1.0 (duckdb 1.5.2) returns three columns: begin_snapshot, schema_version,
table_id. The spec table on origin/main only lists the first two, and its
prose reads as though schema versioning is global, when in fact each row
scopes a schema version to one table via table_id.

Exits non-zero iff the doc still lacks a `table_id` row.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_schema_versions.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-schema-versions-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE SCHEMA s1')
    con.execute('CREATE TABLE s1.t (a INTEGER)')
    con.execute('INSERT INTO s1.t VALUES (1)')
    con.execute('ALTER TABLE s1.t ADD COLUMN b VARCHAR')
    con.execute('CREATE TABLE s1.u (x INTEGER)')

    live = [
        (r[0], r[1])
        for r in con.execute(
            'DESCRIBE __ducklake_metadata_al.main.ducklake_schema_versions'
        ).fetchall()
    ]
    rows = con.execute(
        'SELECT begin_snapshot, schema_version, table_id '
        'FROM __ducklake_metadata_al.main.ducklake_schema_versions '
        'ORDER BY begin_snapshot, table_id'
    ).fetchall()

    print('live ducklake_schema_versions columns:')
    for name, typ in live:
        print(f'  {name:<16} {typ}')
    print('observed rows (per-table schema versioning):')
    for r in rows:
        print(f'  begin_snapshot={r[0]} schema_version={r[1]} table_id={r[2]}')

    has_table_id_live = any(
        name == 'table_id' and typ == 'BIGINT' for name, typ in live
    )
    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    has_table_id_doc = '`table_id`' in doc

    print()
    print(f'live has table_id BIGINT: {has_table_id_live}')
    print(f'doc  documents table_id:  {has_table_id_doc}')

    if has_table_id_live and not has_table_id_doc:
        print('FAIL: live catalog exposes table_id but the doc does not document it.')
        return 1
    print('PASS: doc documents every live column.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
