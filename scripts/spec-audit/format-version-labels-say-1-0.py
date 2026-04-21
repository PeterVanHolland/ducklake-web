"""Regression check: DuckLake 1.0 ships with `ducklake_metadata.version =
'1.0'`, but two spec pages on origin/main carry stale version labels
(`0.3` in introduction.md, `0.4` in tables/overview.md). This script
attaches a fresh DuckLake, reads the runtime version, reads both spec
pages, and asserts all three now agree on `1.0`.

Exits non-zero iff either page still carries a pre-1.0 version label that
contradicts the runtime.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
INTRO_DOC = REPO / 'docs/stable/specification/introduction.md'
OVERVIEW_DOC = REPO / 'docs/stable/specification/tables/overview.md'


def main() -> int:
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        return 0
    tmp = tempfile.mkdtemp(prefix='ducklake-version-')
    cat = os.path.join(tmp, 'c.ducklake')
    data = os.path.join(tmp, 'd')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")

    runtime_version = con.execute(
        "SELECT value FROM __ducklake_metadata_al.main.ducklake_metadata "
        "WHERE key = 'version'"
    ).fetchone()[0]
    print(f'runtime ducklake_metadata.version = {runtime_version!r}')

    intro_text = INTRO_DOC.read_text() if INTRO_DOC.exists() else ''
    overview_text = OVERVIEW_DOC.read_text() if OVERVIEW_DOC.exists() else ''

    intro_match = re.search(
        r'specification for the DuckLake format, version (\d+\.\d+)', intro_text
    )
    overview_match = re.search(r'DuckLake (\S+?) uses 28 tables', overview_text)

    intro_label = intro_match.group(1) if intro_match else None
    overview_label = overview_match.group(1) if overview_match else None

    print(f'introduction.md format label    = {intro_label!r}')
    print(f'tables/overview.md label        = {overview_label!r}')

    intro_matches = intro_label == runtime_version
    overview_matches = overview_label == runtime_version

    print()
    print(f'introduction.md matches runtime version: {intro_matches}')
    print(f'tables/overview.md matches runtime version: {overview_matches}')

    if not (intro_matches and overview_matches):
        print(
            'FAIL: at least one spec page carries a version label that does '
            'not match the runtime-reported DuckLake format version.'
        )
        return 1
    print('PASS: spec version labels match runtime.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
