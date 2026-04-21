---
layout: docu
redirect_from: null
title: Constraints
---

DuckLake has limited support for constraints.
The only constraint type that is currently supported is `NOT NULL`.
It does not support `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE` or `CHECK` constraints.

## Examples

Define a column as not accepting `NULL` values using the `NOT NULL` constraint.

```sql
CREATE TABLE tbl (col INTEGER NOT NULL);
```

Add a `NOT NULL` constraint to an existing column of an existing table.

```sql
ALTER TABLE tbl ALTER col SET NOT NULL;
```

> **Note** `SET NOT NULL` requires column statistics to be available, so the table must have at least one committed `INSERT` before the constraint can be added. Running `SET NOT NULL` on a table that was just created (and has no stats yet) fails with `Cannot SET NOT NULL on table - the table has transaction-local changes or no stats are available`. If the column already contains any `NULL` values, the statement is also rejected.

Drop a `NOT NULL` constraint from a table.

```sql
ALTER TABLE tbl ALTER col DROP NOT NULL;
```
