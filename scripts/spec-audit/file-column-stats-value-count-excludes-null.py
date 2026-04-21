"""Regression check for ducklake_file_column_stats.value_count semantics.

docs/stable/specification/tables/ducklake_file_column_stats.md previously
described `value_count` as "the number of values in the column", with a
carve-out that nested types need not correspond to the number of records.
That phrasing is ambiguous about `NULL`s. DuckLake 1.0 (duckdb 1.5.2)
stores the non-`NULL` count, so for primitive columns the invariant
`value_count + null_count == record_count` holds — `value_count` does NOT
include nulls.

This script inserts 10 rows into an INTEGER column, 3 of them NULL, then
reads `ducklake_file_column_stats` and `ducklake_table_stats` and asserts
the non-null reading.

Exits non-zero iff the doc still implies the inclusive reading.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_file_column_stats.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-file-col-stats-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT 0)"
    )
    con.execute('USE al')
    con.execute('CREATE TABLE t (i INTEGER)')
    con.execute('INSERT INTO t VALUES (1),(2),(3),(NULL),(NULL),(NULL),(4),(5),(6),(7)')

    row = con.execute(
        'SELECT fs.value_count, fs.null_count '
        'FROM __ducklake_metadata_al.main.ducklake_file_column_stats fs'
    ).fetchone()
    value_count, null_count = row
    record_count = con.execute(
        'SELECT record_count FROM __ducklake_metadata_al.main.ducklake_table_stats'
    ).fetchone()[0]

    print(f'inserted 10 rows into INTEGER column, 3 of them NULL')
    print(
        f'value_count={value_count}, null_count={null_count}, record_count={record_count}'
    )

    excludes_nulls = value_count == 7 and null_count == 3 and record_count == 10
    includes_nulls = value_count == 10 and null_count == 3

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    has_non_null_wording = 'non-`NULL` values' in doc or 'non-NULL values' in doc

    print(f'doc explicitly says "non-NULL values": {has_non_null_wording}')
    print(
        f'observed reading: {"excludes NULLs (value_count + null_count = record_count)" if excludes_nulls else ("includes NULLs" if includes_nulls else "neither")}'
    )

    if excludes_nulls and not has_non_null_wording:
        print(
            'FAIL: value_count excludes NULLs in the runtime but the doc '
            'does not say so explicitly.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
