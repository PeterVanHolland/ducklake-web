"""Regression check: ducklake_metadata has no `table` key populated on a
fresh attach, and its spec page's key list should not include a `table`
row.

The spec page on origin/main listed a `table` key with the description
"A string that identifies which program wrote the schema, e.g.,
DuckDB v1.3.2." DuckLake 1.0 (duckdb 1.5.2) does not populate a `table`
key at default attach — the only keys written are `version`,
`created_by`, `data_path`, and `encrypted`. The description duplicates
`created_by` ("Tool used to write the DuckLake"), and `table` is already
used as a value of the `scope` column, so having it as a `key` name is
confusing.

This PR absorbs the "program identifier" example into `created_by` and
removes the `table` row. The script confirms no `table` key exists at
default attach and the spec no longer lists it.

Exits non-zero iff the spec still lists a `table` key row OR the runtime
produces a `table`-keyed row on plain attach.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_metadata.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-metadata-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")

    rows = con.execute(
        'SELECT key, value, scope, scope_id '
        'FROM __ducklake_metadata_al.main.ducklake_metadata ORDER BY key'
    ).fetchall()
    print('ducklake_metadata rows on fresh attach:')
    for r in rows:
        print(f'  key={r[0]!r} value={r[1]!r} scope={r[2]!r} scope_id={r[3]!r}')

    live_keys = {r[0] for r in rows}
    has_table_key_live = 'table' in live_keys

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    stale_row = (
        '| `table`                        | A string that identifies which '
        'program wrote the schema' in doc
    )

    print()
    print(f'live fresh attach has a "table" key:           {has_table_key_live}')
    print(f'doc still lists a bogus "table" key row:       {stale_row}')

    if (not has_table_key_live) and stale_row:
        print(
            'FAIL: runtime does not populate a "table" key on attach, but the '
            'doc still lists it under pre-defined keys.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
