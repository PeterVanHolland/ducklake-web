"""Regression check: ducklake_name_mapping.column_id is a local 0-based
ordinal within the mapping, not a reference to ducklake_column.column_id.

The spec previously described `name_mapping.column_id` as a reference to
`ducklake_column.column_id`, and `target_field_id` as "the field-id that
a field with the source_name is mapped to". In DuckLake 1.0 (duckdb
1.5.2), after `CALL ducklake_add_data_files(...)`:

  - ducklake_column.column_id starts at 1 (1,2,3,...)
  - ducklake_name_mapping.column_id starts at 0 and is source-order within
    the mapping (0,1,2,...)
  - ducklake_name_mapping.target_field_id equals the matching
    ducklake_column.column_id (1,2,3,...)
  - For nested (struct) fields, ducklake_name_mapping.parent_column
    references the PARENT ROW's name_mapping.column_id, not its
    ducklake_column.column_id.

Exits non-zero iff the doc still describes `column_id` as a
`ducklake_column` reference.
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


def boot():
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        sys.exit(0)
    tmp = tempfile.mkdtemp(prefix='ducklake-name-mapping-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT 0)"
    )
    con.execute('USE al')
    return con, tmp


def main() -> int:
    con, tmp = boot()
    con.execute('CREATE TABLE t (id INTEGER, addr STRUCT(city VARCHAR, zip VARCHAR))')
    ext = os.path.join(tmp, 'ext.parquet')
    con.execute(
        "COPY (SELECT 1 AS id, {'city':'ams','zip':'1000'} AS addr) "
        f"TO '{ext}' (FORMAT 'parquet')"
    )
    con.execute(f"CALL ducklake_add_data_files('al','t','{ext}')")

    dl_cols = con.execute(
        'SELECT column_id, column_name, parent_column '
        'FROM __ducklake_metadata_al.main.ducklake_column '
        'WHERE end_snapshot IS NULL AND table_id = ('
        "  SELECT table_id FROM __ducklake_metadata_al.main.ducklake_table "
        "  WHERE table_name = 't' AND end_snapshot IS NULL) "
        'ORDER BY column_id'
    ).fetchall()
    nm = con.execute(
        'SELECT column_id, source_name, target_field_id, parent_column '
        'FROM __ducklake_metadata_al.main.ducklake_name_mapping '
        'ORDER BY column_id'
    ).fetchall()

    print('ducklake_column rows:')
    for r in dl_cols:
        print(f'  column_id={r[0]} name={r[1]!r} parent_column={r[2]}')
    print('ducklake_name_mapping rows:')
    for r in nm:
        print(
            f'  column_id={r[0]} source_name={r[1]!r} '
            f'target_field_id={r[2]} parent_column={r[3]}'
        )

    name_to_dl = {r[1]: r[0] for r in dl_cols}
    dl_column_ids = sorted(name_to_dl.values())
    nm_column_ids = sorted(r[0] for r in nm)
    nm_target_ids = sorted(r[2] for r in nm)
    column_id_is_dl = nm_column_ids == dl_column_ids
    target_is_dl = nm_target_ids == dl_column_ids
    child_rows = [r for r in nm if r[1] in ('city', 'zip')]
    parent_nm_col = next((r[0] for r in nm if r[1] == 'addr'), None)
    parent_dl_col = name_to_dl.get('addr')
    parent_refs_local = child_rows and all(r[3] == parent_nm_col for r in child_rows)
    parent_refs_dl = child_rows and all(r[3] == parent_dl_col for r in child_rows)

    print()
    print(f'nm.column_id set matches ducklake_column.column_id set: {column_id_is_dl}')
    print(
        f'nm.target_field_id set matches ducklake_column.column_id set: {target_is_dl}'
    )
    print(
        f'nm.parent_column on child references local nm.column_id: {parent_refs_local}'
    )
    print(
        f'nm.parent_column on child references ducklake_column.column_id: {parent_refs_dl}'
    )

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    bad = (
        '`column_id` refers to a `column_id` from the ' '[`ducklake_column` table]'
    ) in doc

    print(f'doc still says nm.column_id references ducklake_column.column_id: {bad}')

    runtime_says_local = not column_id_is_dl and target_is_dl and parent_refs_local
    if runtime_says_local and bad:
        print(
            'FAIL: runtime treats nm.column_id as a local 0-based ordinal but '
            'the doc still describes it as a ducklake_column.column_id reference.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
