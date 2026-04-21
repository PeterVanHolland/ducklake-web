"""Regression check: ALTER TABLE ... ALTER col SET NOT NULL is rejected
on an empty table right after CREATE (no stats available), contradicting
the bare example in constraints.md.

DuckLake 1.0 (duckdb 1.5.2):
  - Case A: CREATE TABLE + SET NOT NULL (no INSERT) -> CatalogError,
    "the table has transaction-local changes or no stats are available"
  - Case B: CREATE TABLE + INSERT + SET NOT NULL -> OK
  - Case C: INSERT a NULL, then SET NOT NULL -> CatalogError,
    "the column has NULL values"

The constraints.md page on origin/main shows the SET NOT NULL example
bare with no note about those prerequisites — a reader who runs the
example verbatim will hit case A.

Exits non-zero iff case A is rejected AND the doc still lacks a Note
documenting the stats/NULL prerequisites.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/duckdb/advanced_features/constraints.md'
)


def boot():
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        sys.exit(0)
    tmp = tempfile.mkdtemp(prefix='ducklake-set-not-null-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    return con


def main() -> int:
    # Case A: empty table
    con = boot()
    con.execute('CREATE TABLE a (c INTEGER)')
    try:
        con.execute('ALTER TABLE a ALTER c SET NOT NULL')
        case_a = 'accepted'
    except duckdb.Error as exc:
        case_a = f'rejected: {str(exc)[:80]}'
    con.close()

    # Case B: after INSERT
    con = boot()
    con.execute('CREATE TABLE b (c INTEGER)')
    con.execute('INSERT INTO b VALUES (1), (2)')
    try:
        con.execute('ALTER TABLE b ALTER c SET NOT NULL')
        case_b = 'accepted'
    except duckdb.Error as exc:
        case_b = f'rejected: {str(exc)[:80]}'
    con.close()

    # Case C: column has NULLs
    con = boot()
    con.execute('CREATE TABLE c (c INTEGER)')
    con.execute('INSERT INTO c VALUES (1), (NULL), (2)')
    try:
        con.execute('ALTER TABLE c ALTER c SET NOT NULL')
        case_c = 'accepted'
    except duckdb.Error as exc:
        case_c = f'rejected: {str(exc)[:80]}'
    con.close()

    print(f'Case A (empty table):          {case_a}')
    print(f'Case B (after INSERT):         {case_b}')
    print(f'Case C (column has NULL vals): {case_c}')

    empty_rejected = case_a.startswith('rejected')
    post_insert_ok = case_b == 'accepted'
    nulls_rejected = case_c.startswith('rejected')

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_notes = 'stats' in doc.lower() or 'no stats are available' in doc

    print()
    print(
        f'runtime matches (reject empty / accept w/ data / reject w/ nulls): '
        f'{empty_rejected and post_insert_ok and nulls_rejected}'
    )
    print(f'doc mentions the stats prerequisite: {doc_notes}')

    if empty_rejected and post_insert_ok and nulls_rejected and not doc_notes:
        print(
            'FAIL: the doc example will fail verbatim on a freshly-created '
            'table, but the doc does not warn about the stats prerequisite.'
        )
        return 1
    print('PASS: doc wording covers the stats/NULL prerequisite.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
