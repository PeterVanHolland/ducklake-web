---
layout: docu
redirect_from: null
title: ducklake_name_mapping
---

This table contains the information used to map a name to a [`column_id`]({% link docs/stable/specification/tables/ducklake_column.md %}) for a given [`mapping_id`]({% link docs/stable/specification/tables/ducklake_column_mapping.md %}) with the `map_by_name` type.

| Column name       | Column type |             |
| ----------------- | ----------- | ----------- |
| `mapping_id`      | `BIGINT`    |             |
| `column_id`       | `BIGINT`    |             |
| `source_name`     | `VARCHAR`   |             |
| `target_field_id` | `BIGINT`    |             |
| `parent_column`   | `BIGINT`    |             |

- `mapping_id` refers to a `mapping_id` from the [`ducklake_column_mapping` table]({% link docs/stable/specification/tables/ducklake_column_mapping.md %}).
- `column_id` is a local field identifier for this mapping, assigned in source-field order starting at `0`. It is NOT a reference to [`ducklake_column.column_id`]({% link docs/stable/specification/tables/ducklake_column.md %}); the `parent_column` field refers back to this local identifier for nested sub-fields.
- `source_name` refers to the name of the field this mapping applies to.
- `target_field_id` refers to the `column_id` in the [`ducklake_column` table]({% link docs/stable/specification/tables/ducklake_column.md %}) that the field with `source_name` is mapped to.
- `parent_column` is the local `column_id` (of the parent row in this same mapping) of the parent column. This is `NULL` for top-level and non-nested columns. For example, for `STRUCT` types, this would refer to the "parent" struct column's local `column_id`, not its `ducklake_column.column_id`.
