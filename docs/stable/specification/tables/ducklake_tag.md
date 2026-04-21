---
layout: docu
redirect_from: null
title: ducklake_tag
---

Tables and views can have key/value tags, stored in this table. The only statement that populates this table in DuckLake 1.0 is `COMMENT ON TABLE` / `COMMENT ON VIEW`, which inserts a row with `key` set to `comment` and `value` set to the comment text; no dedicated `SET TAG` SQL syntax exists in DuckLake 1.0. `COMMENT ON SCHEMA` is not yet implemented.

| Column name      | Column type |             |
| ---------------- | ----------- | ----------- |
| `object_id`      | `BIGINT`    |             |
| `begin_snapshot` | `BIGINT`    |             |
| `end_snapshot`   | `BIGINT`    |             |
| `key`            | `VARCHAR`   |             |
| `value`          | `VARCHAR`   |             |

- `object_id` refers to a `table_id` from the [`ducklake_table` table]({% link docs/stable/specification/tables/ducklake_table.md %}) or a `view_id` from the [`ducklake_view` table]({% link docs/stable/specification/tables/ducklake_view.md %}).
- `begin_snapshot` refers to a `snapshot_id` from the [`ducklake_snapshot` table]({% link docs/stable/specification/tables/ducklake_snapshot.md %}). The tag is valid *starting with* this snapshot id.
- `end_snapshot` refers to a `snapshot_id` from the [`ducklake_snapshot` table]({% link docs/stable/specification/tables/ducklake_snapshot.md %}). The tag is valid *up to but not including* this snapshot id. If `end_snapshot` is `NULL`, the tag is currently valid.
- `key` is an arbitrary key string. The key can't be `NULL`.
- `value` is the arbitrary value string.
