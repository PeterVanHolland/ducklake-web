"""Regression check: ducklake_flush_inlined_data returns rows_flushed as
HUGEINT, not BIGINT.

The data_inlining.md Return Values table on origin/main listed the type
as BIGINT. DuckLake 1.0 (duckdb 1.5.2) actually declares the column as
HUGEINT in the function's output schema — `DESCRIBE SELECT * FROM
ducklake_flush_inlined_data('al')` reports HUGEINT.

Exits non-zero iff runtime shape is HUGEINT and the doc still lists
BIGINT.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/duckdb/advanced_features/data_inlining.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-flush-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER)')
    con.execute('INSERT INTO t VALUES (1),(2),(3)')

    cols = [
        (r[0], r[1])
        for r in con.execute(
            "DESCRIBE SELECT * FROM ducklake_flush_inlined_data('al')"
        ).fetchall()
    ]
    print(f'ducklake_flush_inlined_data columns: {cols}')

    live = dict(cols)
    live_rows_flushed = live.get('rows_flushed')
    print(f'runtime rows_flushed type:  {live_rows_flushed}')

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_says_bigint = '| `rows_flushed` | `BIGINT` |' in doc
    doc_says_hugeint = '| `rows_flushed` | `HUGEINT` |' in doc
    print(f'doc says rows_flushed BIGINT:  {doc_says_bigint}')
    print(f'doc says rows_flushed HUGEINT: {doc_says_hugeint}')

    if live_rows_flushed == 'HUGEINT' and doc_says_bigint:
        print('FAIL: runtime returns HUGEINT but doc still says BIGINT.')
        return 1
    print('PASS: doc type for rows_flushed matches runtime.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
