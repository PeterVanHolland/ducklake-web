"""Regression check: `ducklake_options` / `my_ducklake.options()` returns a
5-column shape that is not documented on origin/main's configuration.md.

DuckLake 1.0 (duckdb 1.5.2):
  `DESCRIBE SELECT * FROM ducklake_options('al')` returns:
      option_name VARCHAR
      description VARCHAR
      value       VARCHAR
      scope       VARCHAR      -- 'GLOBAL' / 'SCHEMA' / 'TABLE'
      scope_entry VARCHAR      -- NULL for GLOBAL

The doc on origin/main shows only the call example; the Return Values
shape is undocumented, unlike `ducklake_settings` which has a proper
Column table in the same file.

Exits non-zero iff the runtime shape is stable but the doc lacks a Column
table for `options`.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2] / 'docs/stable/duckdb/usage/configuration.md'
)

EXPECTED_COLUMNS = [
    ('option_name', 'VARCHAR'),
    ('description', 'VARCHAR'),
    ('value', 'VARCHAR'),
    ('scope', 'VARCHAR'),
    ('scope_entry', 'VARCHAR'),
]


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-options-shape-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")

    cols = [
        (r[0], r[1])
        for r in con.execute("DESCRIBE SELECT * FROM ducklake_options('al')").fetchall()
    ]
    print('ducklake_options columns:')
    for n, t in cols:
        print(f'  {n:<14} {t}')

    runtime_matches = cols == EXPECTED_COLUMNS

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_has_table = (
        '`option_name`' in doc
        and '`description`' in doc
        and '`scope_entry`' in doc
        and 'options' in doc.lower()
    )

    print(f'runtime matches expected 5-column shape: {runtime_matches}')
    print(
        f'configuration.md documents option_name/description/scope_entry: {doc_has_table}'
    )

    if runtime_matches and not doc_has_table:
        print(
            'FAIL: ducklake_options has a stable 5-column shape but '
            'configuration.md does not document it.'
        )
        return 1
    print('PASS: doc describes the options() return shape.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
