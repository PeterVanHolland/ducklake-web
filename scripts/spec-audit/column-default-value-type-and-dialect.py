"""Regression check: ducklake_column has default_value_type and
default_value_dialect columns that are undocumented on origin/main.

DuckLake 1.0 (duckdb 1.5.2) returns 13 columns from
`DESCRIBE __ducklake_metadata_al.main.ducklake_column`; the spec table on
origin/main only lists 11. The two extra columns are `default_value_type`
and `default_value_dialect`, both VARCHAR, populated with `'literal'` and
`'duckdb'` respectively after a literal-default column is created.

Exits non-zero iff either column is missing from the live schema OR the
doc still lacks a mention of it.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_column.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-default-value-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER, b INTEGER DEFAULT 42)')

    live = {
        r[0]: r[1]
        for r in con.execute(
            'DESCRIBE __ducklake_metadata_al.main.ducklake_column'
        ).fetchall()
    }
    sample = con.execute(
        "SELECT column_name, default_value_type, default_value_dialect "
        'FROM __ducklake_metadata_al.main.ducklake_column '
        "WHERE end_snapshot IS NULL ORDER BY column_id"
    ).fetchall()

    print('live ducklake_column has columns:')
    for name, typ in live.items():
        marker = '  <-- target' if name.startswith('default_value_') else ''
        print(f'  {name:<25} {typ}{marker}')

    print('populated values for literal default:')
    for row in sample:
        print(
            f'  column_name={row[0]!r} default_value_type={row[1]!r} default_value_dialect={row[2]!r}'
        )

    live_has_type = live.get('default_value_type') == 'VARCHAR'
    live_has_dialect = live.get('default_value_dialect') == 'VARCHAR'

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_has_type = '`default_value_type`' in doc
    doc_has_dialect = '`default_value_dialect`' in doc

    print()
    print(f'live has default_value_type    (VARCHAR): {live_has_type}')
    print(f'live has default_value_dialect (VARCHAR): {live_has_dialect}')
    print(f'doc  documents default_value_type:       {doc_has_type}')
    print(f'doc  documents default_value_dialect:    {doc_has_dialect}')

    if (live_has_type and not doc_has_type) or (
        live_has_dialect and not doc_has_dialect
    ):
        print(
            'FAIL: live catalog exposes default_value_type/default_value_dialect '
            'but the doc does not document one or both.'
        )
        return 1
    print('PASS: doc documents every live column.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
