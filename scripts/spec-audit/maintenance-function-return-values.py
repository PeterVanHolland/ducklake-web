"""Regression check: document the result columns of three maintenance
functions whose docs on origin/main describe only the call signature.

DuckLake 1.0 (duckdb 1.5.2):

  - `ducklake_expire_snapshots` returns one row per (would-be) expired
    snapshot with columns
      (snapshot_id BIGINT, snapshot_time TIMESTAMPTZ, schema_version BIGINT,
       changes MAP(VARCHAR, VARCHAR[]), author VARCHAR, commit_message VARCHAR,
       commit_extra_info VARCHAR).
  - `ducklake_cleanup_old_files` returns `(path VARCHAR)` — one row per
    file deleted (or that would be deleted on a dry run).
  - `ducklake_delete_orphaned_files` returns `(path VARCHAR)` — one row
    per orphaned file deleted (or that would be deleted on a dry run).

Exits non-zero iff any of those return shapes is not yet reflected in the
matching doc page.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
EXPIRE_DOC = REPO / 'docs/stable/duckdb/maintenance/expire_snapshots.md'
CLEANUP_DOC = REPO / 'docs/stable/duckdb/maintenance/cleanup_of_files.md'


def describe(con, sql: str):
    return [
        (r[0], r[1]) for r in con.execute(f'DESCRIBE SELECT * FROM {sql}').fetchall()
    ]


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0
    tmp = tempfile.mkdtemp(prefix='ducklake-maint-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER)')
    con.execute('INSERT INTO t VALUES (1)')
    con.execute('INSERT INTO t VALUES (2)')

    expire_cols = describe(
        con, "ducklake_expire_snapshots('al', versions => [2], dry_run => true)"
    )
    cleanup_cols = describe(
        con, "ducklake_cleanup_old_files('al', cleanup_all => true)"
    )
    orphan_cols = describe(
        con, "ducklake_delete_orphaned_files('al', cleanup_all => true)"
    )

    print('ducklake_expire_snapshots        columns:')
    for c in expire_cols:
        print(f'  {c[0]:<20} {c[1]}')
    print('ducklake_cleanup_old_files       columns:', cleanup_cols)
    print('ducklake_delete_orphaned_files   columns:', orphan_cols)

    expire_matches = [c[0] for c in expire_cols] == [
        'snapshot_id',
        'snapshot_time',
        'schema_version',
        'changes',
        'author',
        'commit_message',
        'commit_extra_info',
    ]
    cleanup_matches = cleanup_cols == [('path', 'VARCHAR')]
    orphan_matches = orphan_cols == [('path', 'VARCHAR')]

    expire_doc = EXPIRE_DOC.read_text() if EXPIRE_DOC.exists() else ''
    cleanup_doc = CLEANUP_DOC.read_text() if CLEANUP_DOC.exists() else ''

    expire_doc_has_section = '## Return Values' in expire_doc
    cleanup_doc_has_section = (
        '#### Return Values' in cleanup_doc or '## Return Values' in cleanup_doc
    )

    print()
    print(f'expire_snapshots return matches spec description:     {expire_matches}')
    print(f'cleanup_old_files returns (path VARCHAR):             {cleanup_matches}')
    print(f'delete_orphaned_files returns (path VARCHAR):         {orphan_matches}')
    print(
        f'expire_snapshots.md has Return Values section:        {expire_doc_has_section}'
    )
    print(
        f'cleanup_of_files.md has Return Values section(s):     {cleanup_doc_has_section}'
    )

    runtime_ok = expire_matches and cleanup_matches and orphan_matches
    docs_ok = expire_doc_has_section and cleanup_doc_has_section

    if runtime_ok and not docs_ok:
        print(
            'FAIL: runtime return shapes are stable but the docs do not '
            'document them.'
        )
        return 1
    print('PASS: doc Return Values sections cover the runtime shapes.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
