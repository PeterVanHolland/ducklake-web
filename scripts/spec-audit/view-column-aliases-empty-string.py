"""Regression check: ducklake_view.column_aliases is the empty string (not
SQL NULL) when a view has no column renames.

The spec page on origin/main says: "column_aliases contains a possible
rename of the view columns. Can be NULL if no rename is set." DuckLake
1.0 (duckdb 1.5.2) stores the empty string "" in this case — IS NULL
returns FALSE, length is 0. When column aliases are set via
CREATE VIEW v (x, y) AS ..., the value is a comma-separated list of
double-quoted identifiers, e.g. "x","y".

Exits non-zero iff the doc still claims the field can be NULL.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_view.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-view-aliases-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER, b VARCHAR)')
    con.execute('CREATE VIEW v_no_alias AS SELECT * FROM t')
    con.execute('CREATE VIEW v_aliased (x, y) AS SELECT a, b FROM t')

    rows = con.execute(
        'SELECT view_name, column_aliases, column_aliases IS NULL AS is_null, '
        'length(column_aliases) AS len '
        'FROM __ducklake_metadata_al.main.ducklake_view ORDER BY view_id'
    ).fetchall()

    print('ducklake_view column_aliases values:')
    for name, val, is_null, n in rows:
        print(f'  {name:<12} value={val!r} IS NULL={is_null} length={n}')

    no_alias = next(r for r in rows if r[0] == 'v_no_alias')
    aliased = next(r for r in rows if r[0] == 'v_aliased')
    no_alias_is_empty = no_alias[1] == '' and not no_alias[2]
    aliased_is_quoted_list = aliased[1] == '"x","y"'

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    stale = 'Can be `NULL` if no rename is set.' in doc

    print()
    print(f'no-alias view stores empty string (not NULL): {no_alias_is_empty}')
    print(f'aliased view stores quoted comma list:        {aliased_is_quoted_list}')
    print(f'doc still says "Can be NULL if no rename":    {stale}')

    if no_alias_is_empty and aliased_is_quoted_list and stale:
        print(
            'FAIL: runtime stores empty string for views without renames, but '
            'the doc claims the field can be NULL.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
