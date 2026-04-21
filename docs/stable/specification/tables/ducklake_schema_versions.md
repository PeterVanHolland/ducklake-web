---
layout: docu
redirect_from: null
title: ducklake_schema_versions
---

This table contains the schema versions for a range of snapshots on a per-table basis. It is necessary to compact files with different schemas.

| Column name      | Column type |   |
|------------------|-------------|---|
| `begin_snapshot` | `BIGINT`    |   |
| `schema_version` | `BIGINT`    |   |
| `table_id`       | `BIGINT`    |   |


- `begin_snapshot` refers to a `snapshot_id` in the `ducklake_snapshot` table.
- `schema_version` refers to the `schema_version` of a `ducklake_snapshot`.
- `table_id` refers to a `table_id` from the [`ducklake_table` table]({% link docs/stable/specification/tables/ducklake_table.md %}). A row records that, starting at `begin_snapshot`, the table identified by `table_id` is at `schema_version`.
