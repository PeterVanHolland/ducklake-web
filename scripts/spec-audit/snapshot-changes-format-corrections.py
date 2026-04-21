"""Regression check for ducklake_snapshot_changes.changes_made strings.

The spec page on origin/main described the format entries for
`created_table`, `created_view`, and `compacted_table` incorrectly:

  - `created_table:<table_name>` — actually emitted as
    `created_table:"<schema_name>"."<table_name>"` (schema-qualified).
  - `created_view:<view_name>` — actually emitted as
    `created_view:"<schema_name>"."<view_name>"` (schema-qualified).
  - `compacted_table:<table_id>` — file-merge compaction emits
    `merge_adjacent:<table_id>`, not `compacted_table:...`.

This script runs CREATE TABLE, CREATE VIEW, and a two-file
`ducklake_merge_adjacent_files` compaction, then inspects the last three
`changes_made` entries and compares them against the doc wording.

Exits non-zero iff the doc still lists the old strings.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_snapshot_changes.md'
)


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0

    tmp = tempfile.mkdtemp(prefix='ducklake-snapshot-changes-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT 0)"
    )
    con.execute('USE al')
    con.execute('CREATE TABLE t (a INTEGER)')
    con.execute('CREATE VIEW v AS SELECT * FROM t')
    con.execute('INSERT INTO t VALUES (1)')
    con.execute('INSERT INTO t VALUES (2)')
    con.execute(
        "CALL ducklake_merge_adjacent_files('al', min_file_size => 0, "
        "max_file_size => 1000000)"
    )

    changes = [
        r[1]
        for r in con.execute(
            'SELECT snapshot_id, changes_made '
            'FROM __ducklake_metadata_al.main.ducklake_snapshot_changes '
            'ORDER BY snapshot_id'
        ).fetchall()
    ]
    print('changes_made entries:')
    for c in changes:
        print(f'  {c!r}')

    created_table_qualified = any(
        re.match(r'^created_table:"[^"]+"\."[^"]+"', c) for c in changes
    )
    created_view_qualified = any(
        re.match(r'^created_view:"[^"]+"\."[^"]+"', c) for c in changes
    )
    merge_adjacent_emitted = any(re.match(r'^merge_adjacent:\d+', c) for c in changes)

    print()
    print(f'observed created_table is schema-qualified: {created_table_qualified}')
    print(f'observed created_view  is schema-qualified: {created_view_qualified}')
    print(
        f'observed merge_adjacent:<table_id> emitted by compaction: {merge_adjacent_emitted}'
    )

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    doc_says_table_only = '`created_table:⟨table_name⟩`' in doc
    doc_says_view_only = '`created_view:⟨view_name⟩`' in doc
    doc_says_compacted = '`compacted_table:⟨table_id⟩`' in doc

    print()
    print(f'doc still says "created_table:<table_name>":  {doc_says_table_only}')
    print(f'doc still says "created_view:<view_name>":    {doc_says_view_only}')
    print(f'doc still lists "compacted_table:<table_id>": {doc_says_compacted}')

    stale = (
        (created_table_qualified and doc_says_table_only)
        or (created_view_qualified and doc_says_view_only)
        or (merge_adjacent_emitted and doc_says_compacted)
    )
    if stale:
        print(
            'FAIL: at least one changes_made format in the doc does not match '
            'the runtime emission.'
        )
        return 1
    print('PASS: doc format strings match runtime emissions.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
