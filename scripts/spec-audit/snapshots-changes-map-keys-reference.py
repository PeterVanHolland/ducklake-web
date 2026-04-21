"""Regression check: snapshots.md enumerates the `changes` MAP keys
emitted by DuckLake 1.0.

The snapshots.md page on origin/main shows a single example with the keys
`schemas_created`, `tables_created`, `tables_inserted_into`,
`tables_deleted_from`. DuckLake 1.0 (duckdb 1.5.2) emits several more
keys that users will encounter under normal usage — in particular
`inlined_insert` / `inlined_delete` (emitted by default because data
inlining is on by default) are completely missing. `merge_adjacent`,
`tables_altered`, `views_created`/`dropped`, `schemas_dropped`,
`tables_dropped`, and `flushed_inlined` are also not mentioned.

This script drives each operation and checks the spec now lists every
observed key.

Exits non-zero iff any observed key is missing from snapshots.md.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = Path(__file__).resolve().parents[2] / 'docs/stable/duckdb/usage/snapshots.md'

EXPECTED_KEYS = [
    'schemas_created',
    'schemas_dropped',
    'tables_created',
    'tables_dropped',
    'tables_altered',
    'tables_inserted_into',
    'tables_deleted_from',
    'views_created',
    'views_dropped',
    'inlined_insert',
    'inlined_delete',
    'flushed_inlined',
    'merge_adjacent',
]


def boot(inlining_limit=0):
    con = duckdb.connect()
    con.execute('INSTALL ducklake; LOAD ducklake;')
    tmp = tempfile.mkdtemp(prefix='ducklake-snaps-keys-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT {inlining_limit})"
    )
    con.execute('USE al')
    return con


def collect_keys() -> set[str]:
    keys: set[str] = set()

    # Parquet-insert path: inlining disabled, large rowset; merge_adjacent isolated
    con = boot(inlining_limit=0)
    con.execute('CREATE TABLE t (a INTEGER)')
    con.execute('INSERT INTO t SELECT r FROM range(3) r(r)')
    con.execute('INSERT INTO t SELECT r FROM range(3, 6) r(r)')
    con.execute(
        "CALL ducklake_merge_adjacent_files('al', min_file_size => 0, max_file_size => 1000000)"
    )
    for row in con.execute(
        'SELECT changes FROM al.snapshots() ORDER BY snapshot_id'
    ).fetchall():
        keys.update(row[0].keys())
    con.close()

    # DDL + parquet delete + views + schema drop
    con = boot(inlining_limit=0)
    con.execute('CREATE SCHEMA s1')
    con.execute('CREATE TABLE s1.t (a INTEGER)')
    con.execute('INSERT INTO s1.t SELECT r FROM range(15) r(r)')
    con.execute('DELETE FROM s1.t WHERE a = 0')
    con.execute('CREATE VIEW s1.v AS SELECT * FROM s1.t')
    con.execute('ALTER TABLE s1.t ADD COLUMN b VARCHAR')
    con.execute('DROP VIEW s1.v')
    con.execute('DROP TABLE s1.t')
    con.execute('DROP SCHEMA s1')
    for row in con.execute(
        'SELECT changes FROM al.snapshots() ORDER BY snapshot_id'
    ).fetchall():
        keys.update(row[0].keys())
    con.close()

    # Inlined path: default inlining, small insert/delete
    con = boot(inlining_limit=10)
    con.execute('CREATE TABLE t (a INTEGER)')
    con.execute('INSERT INTO t VALUES (1), (2)')
    con.execute('DELETE FROM t WHERE a = 1')
    con.execute("CALL ducklake_flush_inlined_data('al')")
    for row in con.execute(
        'SELECT changes FROM al.snapshots() ORDER BY snapshot_id'
    ).fetchall():
        keys.update(row[0].keys())
    con.close()

    return keys


def main() -> int:
    observed = collect_keys()
    print('observed changes map keys:', sorted(observed))

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    missing_in_doc = [k for k in sorted(observed) if f'`{k}`' not in doc]
    print(f'keys missing from snapshots.md: {missing_in_doc}')

    if missing_in_doc:
        print(
            'FAIL: the snapshots.md page does not list one or more changes '
            'map keys that DuckLake 1.0 emits under normal usage.'
        )
        return 1
    print('PASS: snapshots.md covers every observed changes map key.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
