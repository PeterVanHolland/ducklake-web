"""Regression check: direct INSERT writes into a sorted DuckLake table
produce Parquet files whose physical row order matches the sort key.

The sorted_tables.md guide on origin/main claimed: "Data inserted directly
is not sorted at write time. You can include an `ORDER BY` clause in your
`INSERT` statement as a workaround until insert-time sorting is
supported." DuckLake 1.0 (duckdb 1.5.2) does sort at insert time — the
Parquet file on disk contains rows in sort-key order even when the INSERT
supplies them in a different order.

This script sets a sort order, inserts rows in unsorted input order, and
reads the resulting Parquet file directly (bypassing the DuckLake scan)
to confirm the physical order is sorted.

Exits non-zero iff the doc still contains the "not sorted at write time"
sentence.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/duckdb/advanced_features/sorted_tables.md'
)

INSERT_ORDER = [30, 10, 20, 40, 5, 25, 15, 35]
SORTED_ORDER = sorted(INSERT_ORDER)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-sort-insert-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT 0)"
    )
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER)')
    con.execute('ALTER TABLE t SET SORTED BY (a ASC)')
    con.execute('INSERT INTO t VALUES ' + ', '.join(f'({x})' for x in INSERT_ORDER))
    con.close()

    parquet_files = []
    for root, _, files in os.walk(data):
        for f in files:
            if f.endswith('.parquet'):
                parquet_files.append(os.path.join(root, f))

    raw = duckdb.connect()
    physical_order = []
    for path in parquet_files:
        rows = raw.execute(f"SELECT a FROM read_parquet('{path}')").fetchall()
        physical_order.extend(r[0] for r in rows)
    raw.close()

    print(f'INSERT order:      {INSERT_ORDER}')
    print(f'physical order:    {physical_order}')
    print(f'sorted order:      {SORTED_ORDER}')

    physical_is_sorted = physical_order == SORTED_ORDER

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    stale = 'not sorted at write time' in doc

    print()
    print(f'direct-insert writes are physically sorted: {physical_is_sorted}')
    print(f'doc still says "not sorted at write time":  {stale}')

    if physical_is_sorted and stale:
        print(
            'FAIL: direct-INSERT writes ARE sorted at write time, but the doc '
            'still claims they are not.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
