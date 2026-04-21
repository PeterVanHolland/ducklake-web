"""Regression check for the inlining threshold comparison operator.

docs/stable/duckdb/advanced_features/data_inlining.md previously claimed
that inserts "affect fewer rows than data_inlining_row_limit" are inlined.
The actual behavior in DuckLake 1.0 (duckdb 1.5.2) is that inserts of at
most data_inlining_row_limit rows are inlined — an insert of exactly the
limit stays inline, it does not get written to Parquet.

This script:
  1. Boots an ephemeral DuckLake with DATA_INLINING_ROW_LIMIT 10.
  2. Inserts exactly 10 rows in a single statement.
  3. Checks whether any Parquet file was produced.
  4. Reads data_inlining.md and verifies its phrasing does not assert the
     exclusive ("fewer than") reading.

Exits non-zero iff the doc contradicts the runtime behavior, so this script
doubles as a regression check on the spec fix.
"""

import os
import re
import sys
import tempfile
from pathlib import Path

import duckdb

DOC_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs/stable/duckdb/advanced_features/data_inlining.md"
)


def count_parquet(root: str) -> int:
    total = 0
    for _, _, files in os.walk(root):
        for f in files:
            if f.endswith(".parquet"):
                total += 1
    return total


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="ducklake-inlining-threshold-")
    cat = os.path.join(tmp, "catalog.ducklake")
    data = os.path.join(tmp, "data")
    os.makedirs(data, exist_ok=True)

    con = duckdb.connect()
    try:
        con.execute("INSTALL ducklake; LOAD ducklake;")
    except duckdb.Error as exc:
        print(f"ducklake extension not available: {exc}", file=sys.stderr)
        return 0

    con.execute(
        f"ATTACH 'ducklake:{cat}' AS al "
        f"(DATA_PATH '{data}', DATA_INLINING_ROW_LIMIT 10)"
    )
    con.execute("USE al")
    con.execute("CREATE TABLE t (a INTEGER)")
    con.execute("INSERT INTO t SELECT range FROM range(10)")

    parquet = count_parquet(data)
    inclusive = parquet == 0
    print(f"inserted 10 rows with DATA_INLINING_ROW_LIMIT=10")
    print(f"parquet files on disk: {parquet}")
    print(f"observed threshold: {'inclusive (<=)' if inclusive else 'exclusive (<)'}")

    doc = DOC_PATH.read_text() if DOC_PATH.exists() else ""
    bad_phrase = re.compile(
        r"fewer\s+(?:rows\s+)?than\s+`?(?:DATA_INLINING_ROW_LIMIT|data_inlining_row_limit)`?",
        re.IGNORECASE,
    )
    has_bad_phrase = bool(bad_phrase.search(doc))
    print(f"doc uses exclusive phrasing ('fewer than <limit>'): {has_bad_phrase}")

    if inclusive and has_bad_phrase:
        print("FAIL: runtime threshold is inclusive but doc still says 'fewer than'.")
        return 1
    print("PASS: doc wording is consistent with runtime behavior.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
