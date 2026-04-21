"""Regression check: ducklake_tag and ducklake_column_tag are populated
exclusively via COMMENT ON in DuckLake 1.0.

The spec pages on origin/main read "Schemas, tables, and views, etc. can
have tags" / "Columns can also have tags", implying a SET TAG SQL syntax.
In DuckLake 1.0 (duckdb 1.5.2):
  - ALTER TABLE ... SET TAG is a Parser Error (syntax not recognized).
  - COMMENT ON TABLE / VIEW / COLUMN is accepted and writes a row with
    key = 'comment', value = the comment string.
  - COMMENT ON SCHEMA is rejected ("Adding comments to schemas is not
    implemented"), so schema-level tags are unreachable.

This script runs each of those statements, confirms the catalog rows, and
asserts the two spec pages now mention the COMMENT ON convention.

Exits non-zero iff either spec page still describes tags without saying
COMMENT ON is the only writer.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
TAG_DOC = REPO / 'docs/stable/specification/tables/ducklake_tag.md'
COL_TAG_DOC = REPO / 'docs/stable/specification/tables/ducklake_column_tag.md'


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-tags-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER, b VARCHAR)')
    con.execute('CREATE VIEW v AS SELECT * FROM t')

    comment_on_results = []
    for label, stmt in [
        ('TABLE', "COMMENT ON TABLE t IS 'table comment'"),
        ('VIEW', "COMMENT ON VIEW v IS 'view comment'"),
        ('COLUMN', "COMMENT ON COLUMN t.b IS 'column comment'"),
        ('SCHEMA', "COMMENT ON SCHEMA main IS 'schema comment'"),
    ]:
        try:
            con.execute(stmt)
            comment_on_results.append((label, 'ok'))
        except duckdb.Error as exc:
            comment_on_results.append((label, f'ERROR: {str(exc)[:80]}'))

    set_tag_results = []
    for label, stmt in [
        ('TABLE TAG', "ALTER TABLE t SET TAG owner = 'pdet'"),
        ('COLUMN TAG', "ALTER TABLE t ALTER COLUMN a SET TAG pii = 'true'"),
    ]:
        try:
            con.execute(stmt)
            set_tag_results.append((label, 'ok'))
        except duckdb.Error as exc:
            set_tag_results.append((label, f'ERROR: {str(exc)[:80]}'))

    tag_rows = con.execute(
        'SELECT object_id, key, value FROM __ducklake_metadata_al.main.ducklake_tag ORDER BY object_id'
    ).fetchall()
    col_tag_rows = con.execute(
        'SELECT table_id, column_id, key, value '
        'FROM __ducklake_metadata_al.main.ducklake_column_tag ORDER BY column_id'
    ).fetchall()

    print('COMMENT ON results:')
    for r in comment_on_results:
        print(f'  {r[0]:<7}  {r[1]}')
    print('SET TAG results:')
    for r in set_tag_results:
        print(f'  {r[0]:<11}  {r[1]}')

    print('\nducklake_tag rows:')
    for r in tag_rows:
        print(f'  {r}')
    print('ducklake_column_tag rows:')
    for r in col_tag_rows:
        print(f'  {r}')

    set_tag_unsupported = all('ERROR' in r[1] for r in set_tag_results)
    comment_table_works = comment_on_results[0][1] == 'ok'
    comment_schema_fails = 'ERROR' in comment_on_results[3][1]
    tags_all_key_comment = all(r[1] == 'comment' for r in tag_rows) and all(
        r[2] == 'comment' for r in col_tag_rows
    )

    tag_doc = TAG_DOC.read_text() if TAG_DOC.exists() else ''
    col_tag_doc = COL_TAG_DOC.read_text() if COL_TAG_DOC.exists() else ''
    tag_doc_mentions = 'COMMENT ON' in tag_doc
    col_tag_doc_mentions = 'COMMENT ON' in col_tag_doc

    print()
    print(f'ALTER TABLE SET TAG syntax unsupported:      {set_tag_unsupported}')
    print(f'COMMENT ON TABLE works:                      {comment_table_works}')
    print(f'COMMENT ON SCHEMA fails:                     {comment_schema_fails}')
    print(f'all populated rows use key=comment:          {tags_all_key_comment}')
    print(f'ducklake_tag.md mentions COMMENT ON:         {tag_doc_mentions}')
    print(f'ducklake_column_tag.md mentions COMMENT ON:  {col_tag_doc_mentions}')

    stale = (
        set_tag_unsupported
        and comment_table_works
        and tags_all_key_comment
        and (not tag_doc_mentions or not col_tag_doc_mentions)
    )
    if stale:
        print(
            'FAIL: SET TAG syntax does not exist and only COMMENT ON populates '
            'these tables, but one of the spec pages does not mention that.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
