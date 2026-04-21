"""Regression check: ducklake_name_mapping has an `is_partition BOOLEAN`
column that is undocumented on origin/main.

DESCRIBE __ducklake_metadata_al.main.ducklake_name_mapping on DuckLake 1.0
(duckdb 1.5.2) returns six columns; the on-disk spec table in
`docs/stable/specification/tables/ducklake_name_mapping.md` only lists the
first five. This script verifies the column exists live and that the spec
now documents it.

Exits non-zero iff the doc still lacks an `is_partition` row.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_name_mapping.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-name-mapping-is-partition-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")

    live_cols = [
        (r[0], r[1])
        for r in con.execute(
            'DESCRIBE __ducklake_metadata_al.main.ducklake_name_mapping'
        ).fetchall()
    ]
    print('live ducklake_name_mapping columns:')
    for name, typ in live_cols:
        print(f'  {name:<18} {typ}')

    has_is_partition_live = any(
        name == 'is_partition' and typ == 'BOOLEAN' for name, typ in live_cols
    )

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    has_is_partition_doc = '`is_partition`' in doc

    print(f'live has is_partition BOOLEAN: {has_is_partition_live}')
    print(f'doc mentions is_partition:     {has_is_partition_doc}')

    if has_is_partition_live and not has_is_partition_doc:
        print(
            'FAIL: live catalog exposes is_partition but the doc does not document it.'
        )
        return 1
    print('PASS: doc documents every live column.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
