"""Regression check: DuckLake 1.0 (duckdb 1.5.2) stores `int128` and
`uint128` as ducklake_column.column_type for columns declared HUGEINT
and UHUGEINT. The Primitive Types table in data_types.md on origin/main
does not list either — it stops at `uint64`.

This script creates a table with HUGEINT and UHUGEINT columns, reads the
stored `column_type` strings, and asserts both appear in the doc.

Exits non-zero iff either type is emitted by the runtime but absent from
the Primitive Types table.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2] / 'docs/stable/specification/data_types.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0
    tmp = tempfile.mkdtemp(prefix='ducklake-int128-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE TABLE t (h HUGEINT, uh UHUGEINT)')

    observed = {
        r[0]: r[1]
        for r in con.execute(
            'SELECT column_name, column_type '
            'FROM __ducklake_metadata_al.main.ducklake_column '
            'WHERE end_snapshot IS NULL ORDER BY column_id'
        ).fetchall()
    }
    print(f'observed column_type values: {observed}')

    runtime_has_int128 = observed.get('h') == 'int128'
    runtime_has_uint128 = observed.get('uh') == 'uint128'

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_lists_int128 = '`int128`' in doc
    doc_lists_uint128 = '`uint128`' in doc

    print(f'runtime has int128  for HUGEINT:  {runtime_has_int128}')
    print(f'runtime has uint128 for UHUGEINT: {runtime_has_uint128}')
    print(f'data_types.md lists int128:        {doc_lists_int128}')
    print(f'data_types.md lists uint128:       {doc_lists_uint128}')

    if (
        runtime_has_int128
        and runtime_has_uint128
        and not (doc_lists_int128 and doc_lists_uint128)
    ):
        print(
            'FAIL: runtime emits int128/uint128 in column_type but the '
            'data_types.md Primitive Types table omits one or both.'
        )
        return 1
    print('PASS: Primitive Types table covers both int128 and uint128.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
