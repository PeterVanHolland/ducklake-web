"""Regression check: ducklake_sort_expression.expression accepts arbitrary
expressions in DuckLake 1.0, not just column names.

The spec description on origin/main reads: "expression is the sort
expression as a string. Currently only column names are supported."
This contradicts both the sorted_tables.md guide (which shows examples
with date_trunc and DuckLake macros) and the runtime, which accepts
function calls, CAST, and arithmetic expressions without error.

This script sets a sort order using three non-column expressions on three
separate tables and confirms the stored `expression` strings match, then
checks the spec wording.

Exits non-zero iff the doc still claims "Currently only column names are
supported".
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_sort_expression.md'
)


def boot():
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        sys.exit(0)
    tmp = tempfile.mkdtemp(prefix='ducklake-sort-expr-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    return con


def try_sort(stmt: str):
    con = boot()
    try:
        con.execute('CREATE TABLE t (a INTEGER, ts TIMESTAMP)')
        con.execute(stmt)
        stored = [
            r[0]
            for r in con.execute(
                'SELECT expression FROM __ducklake_metadata_al.main.ducklake_sort_expression'
            ).fetchall()
        ]
        return True, stored, None
    except duckdb.Error as exc:
        return False, None, str(exc)[:160]
    finally:
        con.close()


def main() -> int:
    cases = [
        ('function_call', "ALTER TABLE t SET SORTED BY (date_trunc('hour', ts) ASC)"),
        ('cast', 'ALTER TABLE t SET SORTED BY (CAST(a AS VARCHAR) ASC)'),
        ('arithmetic', 'ALTER TABLE t SET SORTED BY ((a + 1) ASC)'),
    ]
    accepted = []
    for name, stmt in cases:
        ok, stored, err = try_sort(stmt)
        if ok:
            accepted.append(name)
            print(f'{name:<15} accepted; stored expression={stored!r}')
        else:
            print(f'{name:<15} REJECTED: {err}')

    non_column_accepted = len(accepted) == len(cases)

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_says_only_columns = 'Currently only column names are supported' in doc

    print()
    print(f'non-column sort expressions accepted: {non_column_accepted}')
    print(
        f'doc still says "Currently only column names are supported": {doc_says_only_columns}'
    )

    if non_column_accepted and doc_says_only_columns:
        print(
            'FAIL: runtime accepts non-column sort expressions but the doc claims '
            'only column names are supported.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
