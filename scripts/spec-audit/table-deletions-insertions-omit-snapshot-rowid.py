"""Regression check: table_deletions / table_insertions return only data
columns; they do NOT include snapshot_id or rowid.

docs/stable/duckdb/advanced_features/data_change_feed.md on origin/main
described both functions as returning `snapshot_id` and `rowid` followed
by the data columns. DuckLake 1.0 (duckdb 1.5.2) returns only the data
columns — referencing `rowid` on the output raises a Binder Error.

This script reproduces the doc's exact example (CREATE, INSERT, DELETE,
UPDATE), then calls DESCRIBE on the result of both functions and checks
the returned column set.

Exits non-zero iff the doc still claims snapshot_id/rowid are in the
result.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/duckdb/advanced_features/data_change_feed.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-change-feed-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT 0)"
    )
    con.execute('USE al')
    con.execute('CREATE TABLE tbl (id INTEGER, val VARCHAR)')
    con.execute("INSERT INTO tbl VALUES (1, 'Hello'), (2, 'DuckLake')")
    con.execute('DELETE FROM tbl WHERE id = 1')
    con.execute('UPDATE tbl SET val = concat(val, val, val)')

    def cols(sql: str):
        return [
            (r[0], r[1])
            for r in con.execute(f'DESCRIBE SELECT * FROM {sql}').fetchall()
        ]

    deletions_cols = cols("al.table_deletions('tbl', 3, 3)")
    insertions_cols = cols("al.table_insertions('tbl', 2, 2)")
    changes_cols = cols("al.table_changes('tbl', 3, 4)")

    print('table_deletions  columns:', deletions_cols)
    print('table_insertions columns:', insertions_cols)
    print('table_changes    columns:', changes_cols)

    def names(cs):
        return [n for n, _ in cs]

    deletions_has_extra = any(
        n in ('snapshot_id', 'rowid') for n in names(deletions_cols)
    )
    insertions_has_extra = any(
        n in ('snapshot_id', 'rowid') for n in names(insertions_cols)
    )
    changes_has_all = {
        'snapshot_id',
        'rowid',
        'change_type',
    } <= set(names(changes_cols))

    print()
    print(f'table_deletions  includes snapshot_id/rowid: {deletions_has_extra}')
    print(f'table_insertions includes snapshot_id/rowid: {insertions_has_extra}')
    print(f'table_changes    still includes all three:   {changes_has_all}')

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    del_stale = (
        'The result contains `snapshot_id` and `rowid` columns '
        'followed by the data columns of the table.'
    ) in doc
    ins_stale = '| snapshot_id | rowid |  id | val      |' in doc

    print(f'doc still claims deletions return snapshot_id/rowid: {del_stale}')
    print(f'doc insertions example still has snapshot_id/rowid:  {ins_stale}')

    runtime_matches_corrected = (
        not deletions_has_extra and not insertions_has_extra and changes_has_all
    )
    if runtime_matches_corrected and (del_stale or ins_stale):
        print(
            'FAIL: runtime table_deletions/table_insertions omit snapshot_id/rowid '
            'but the doc still includes them.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
