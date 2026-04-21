"""Regression check: ducklake_snapshot.snapshot_time and
ducklake_files_scheduled_for_deletion.schedule_start are TIMESTAMP WITH
TIME ZONE, not plain TIMESTAMP.

The spec tables on origin/main label both columns as `TIMESTAMP`. In
DuckLake 1.0 (duckdb 1.5.2) they are returned by `DESCRIBE` as
`TIMESTAMP WITH TIME ZONE`. These are distinct types: `TIMESTAMP` carries
no timezone, while `TIMESTAMP WITH TIME ZONE` (alias `TIMESTAMPTZ`) does.
The spec is using the wrong type name.

Exits non-zero iff either doc still lists plain `TIMESTAMP` for these
columns.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT_DOC = REPO / 'docs/stable/specification/tables/ducklake_snapshot.md'
FSFD_DOC = (
    REPO / 'docs/stable/specification/tables/ducklake_files_scheduled_for_deletion.md'
)


def describe(con, table: str):
    return [
        (r[0], r[1])
        for r in con.execute(f'DESCRIBE __ducklake_metadata_al.main.{table}').fetchall()
    ]


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0
    tmp = tempfile.mkdtemp(prefix='ducklake-tstz-')
    cat = os.path.join(tmp, 'c.ducklake')
    data = os.path.join(tmp, 'd')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")

    snap = dict(describe(con, 'ducklake_snapshot'))
    fsfd = dict(describe(con, 'ducklake_files_scheduled_for_deletion'))

    snap_type = snap.get('snapshot_time')
    sched_type = fsfd.get('schedule_start')
    print(
        f'live ducklake_snapshot.snapshot_time                        = {snap_type!r}'
    )
    print(
        f'live ducklake_files_scheduled_for_deletion.schedule_start   = {sched_type!r}'
    )

    live_is_tstz = (
        snap_type == 'TIMESTAMP WITH TIME ZONE'
        and sched_type == 'TIMESTAMP WITH TIME ZONE'
    )

    def doc_type(doc_path: Path, column: str) -> str | None:
        text = doc_path.read_text() if doc_path.exists() else ''
        for line in text.splitlines():
            if line.strip().startswith('|') and f'`{column}`' in line:
                cells = [
                    c.strip().strip('`') for c in line.strip().strip('|').split('|')
                ]
                if len(cells) >= 2:
                    return cells[1]
        return None

    snap_doc_type = doc_type(SNAPSHOT_DOC, 'snapshot_time')
    sched_doc_type = doc_type(FSFD_DOC, 'schedule_start')
    print(
        f'doc  ducklake_snapshot.snapshot_time                        = {snap_doc_type!r}'
    )
    print(
        f'doc  ducklake_files_scheduled_for_deletion.schedule_start   = {sched_doc_type!r}'
    )

    plain_ts = {'TIMESTAMP'}
    doc_plain = snap_doc_type in plain_ts or sched_doc_type in plain_ts

    if live_is_tstz and doc_plain:
        print(
            'FAIL: runtime returns TIMESTAMP WITH TIME ZONE but at least one doc '
            'still lists plain TIMESTAMP.'
        )
        return 1
    print('PASS: doc types are consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
