---
layout: docu
redirect_from: null
title: Expire Snapshots
---

DuckLake in normal operation never removes any data, even when tables are dropped or data is deleted.
Due to [time travel]({% link docs/stable/duckdb/usage/time_travel.md %}), the removed data is still accessible.

Data can only be physically removed from DuckLake by expiring snapshots that refer to the old data.
This can be done using the `ducklake_expire_snapshots` function.

## Usage

The below command expires a snapshot with a specific snapshot id.

```sql
CALL ducklake_expire_snapshots('my_ducklake', versions => [2]);
```

The below command expires snapshots older than a week.

```sql
CALL ducklake_expire_snapshots('my_ducklake', older_than => now() - INTERVAL '1 week');
```

The below command performs a *dry run*, which only lists the snapshots that will be deleted, instead of actually deleting them.

```sql
CALL ducklake_expire_snapshots('my_ducklake', dry_run => true, older_than => now() - INTERVAL '1 week');
```

It is also possible to set a DuckLake option to expire snapshots that applies to the whole catalog.

```sql
CALL ducklake.set_option('expire_older_than', '1 month');
```

## Return Values

`ducklake_expire_snapshots` returns one row per snapshot that was (or would be, for a dry run) expired. The returned columns mirror the [`ducklake_snapshot`]({% link docs/stable/specification/tables/ducklake_snapshot.md %}) row for that snapshot together with its [`ducklake_snapshot_changes`]({% link docs/stable/specification/tables/ducklake_snapshot_changes.md %}) summary:

| Column              | Type                          | Description                                                           |
| ------------------- | ----------------------------- | --------------------------------------------------------------------- |
| `snapshot_id`       | `BIGINT`                      | Id of the expired snapshot.                                           |
| `snapshot_time`     | `TIMESTAMPTZ`                 | Time the snapshot was originally committed.                           |
| `schema_version`    | `BIGINT`                      | Schema version of the expired snapshot.                               |
| `changes`           | `MAP(VARCHAR, VARCHAR[])`     | Grouped summary of changes made by the snapshot, keyed by change type.|
| `author`            | `VARCHAR`                     | Snapshot author, or `NULL` if unset.                                  |
| `commit_message`    | `VARCHAR`                     | Snapshot commit message, or `NULL` if unset.                          |
| `commit_extra_info` | `VARCHAR`                     | Snapshot `commit_extra_info`, or `NULL` if unset.                     |

## Cleaning Up Files

Note that expiring snapshots does not immediately delete files that are no longer referenced.
See the [cleanup old files]({% link docs/stable/duckdb/maintenance/cleanup_of_files.md %}) section on how to trigger a cleanup of these files.
