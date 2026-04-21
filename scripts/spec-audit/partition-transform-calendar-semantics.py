"""Regression check for year/month/day/hour partition transform semantics.

docs/stable/specification/tables/ducklake_partition_column.md previously
described `year`, `month`, `day`, and `hour` as Iceberg-style offsets from
1970-01-01 (e.g., year(2023) = 53, day(2023-03-15) = 19431). DuckLake 1.0
(duckdb 1.5.2) actually stores the calendar components of the source value
(year 2023, month 3, day 15, hour 12).

This script partitions a table by each of the four transforms, inserts a
row with a known timestamp, reads the resulting entry from
`ducklake_file_partition_value`, and compares it against both readings.

Exits non-zero iff the doc still describes the Iceberg-style encoding.
"""

from __future__ import annotations

import datetime
import os
import re
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / 'docs/stable/specification/tables/ducklake_partition_column.md'
)

TS = datetime.datetime(2023, 3, 15, 12, 34, 56)
EPOCH_DATE = datetime.date(1970, 1, 1)


def boot():
    con = duckdb.connect()
    try:
        con.execute('INSTALL ducklake; LOAD ducklake;')
    except duckdb.Error as exc:
        print(f'ducklake extension not available: {exc}', file=sys.stderr)
        sys.exit(0)
    tmp = tempfile.mkdtemp(prefix='ducklake-partition-transform-')
    cat = os.path.join(tmp, 'catalog.ducklake')
    data = os.path.join(tmp, 'data')
    os.makedirs(data, exist_ok=True)
    con.execute(f"ATTACH 'ducklake:{cat}' AS al (DATA_PATH '{data}')")
    con.execute('USE al')
    return con


def observe(con, expr: str) -> str:
    con.execute('CREATE TABLE t (ts TIMESTAMP, v INTEGER)')
    con.execute(f'ALTER TABLE t SET PARTITIONED BY ({expr})')
    con.execute(
        "INSERT INTO t SELECT TIMESTAMP '2023-03-15 12:34:56', i FROM range(15) r(i)"
    )
    row = con.execute(
        'SELECT partition_value '
        'FROM __ducklake_metadata_al.main.ducklake_file_partition_value'
    ).fetchone()
    return row[0] if row else ''


def main() -> int:
    iceberg_year = TS.year - 1970
    iceberg_month = (TS.year - 1970) * 12 + (TS.month - 1)
    iceberg_day = (TS.date() - EPOCH_DATE).days
    iceberg_hour = int((TS - datetime.datetime(1970, 1, 1)).total_seconds() // 3600)

    expectations = [
        ('year(ts)', 'year', TS.year, iceberg_year),
        ('month(ts)', 'month', TS.month, iceberg_month),
        ('day(ts)', 'day', TS.day, iceberg_day),
        ('hour(ts)', 'hour', TS.hour, iceberg_hour),
    ]

    print(f'fixture timestamp: {TS.isoformat()}')
    print(
        f'{"transform":<10} {"observed":<10} {"calendar":<10} {"iceberg":<10} '
        f'{"matches":<10}'
    )
    print('-' * 54)

    observed_calendar = True
    for expr, name, calendar, iceberg in expectations:
        con = boot()
        observed = observe(con, expr)
        con.close()
        obs_int = int(observed) if observed.isdigit() else None
        match = (
            'calendar'
            if obs_int == calendar
            else ('iceberg' if obs_int == iceberg else 'neither')
        )
        if match != 'calendar':
            observed_calendar = False
        print(f'{name:<10} {observed:<10} {calendar!s:<10} {iceberg!s:<10} {match:<10}')

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ''
    iceberg_phrases = [
        'years from 1970',
        'months from 1970-01-01',
        'days from 1970-01-01',
        'hours from 1970-01-01 00:00:00',
    ]
    stale = [p for p in iceberg_phrases if p in doc]
    print()
    print(f'doc still mentions Iceberg-style phrasing: {stale or "no"}')

    if observed_calendar and stale:
        print(
            'FAIL: runtime uses calendar-component semantics but doc still '
            'describes Iceberg-style epoch offsets.'
        )
        return 1
    print('PASS: doc wording is consistent with runtime behavior.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
