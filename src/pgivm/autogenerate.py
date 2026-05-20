"""Alembic autogenerate: detect IMMV create / drop / replace (column or query changes)."""

from __future__ import annotations

import re
from typing import Any

from alembic.autogenerate import comparators, renderers
from alembic.autogenerate.api import AutogenContext
from alembic.operations.ops import UpgradeOps
from alembic.util import PriorityDispatchResult
from sqlalchemy import Table, inspect, text
from sqlalchemy.engine import Connection, Row

from pgivm.definition import IMMVDefinition
from pgivm.operations import CreateIMMVOp, DropIMMVOp, ReplaceIMMVOp
from pgivm.table import is_ivm_table, iter_ivm_tables

_autogen_registered = False


def _normalize_sql(sql: str | None) -> str:
    if not sql:
        return ""
    return re.sub(r"\s+", " ", sql.strip()).lower()


def _column_signature(table: Any) -> list[tuple[str, str, bool, bool]]:
    sig: list[tuple[str, str, bool, bool]] = []
    for col in table.columns:
        sig.append(
            (
                col.name,
                str(col.type),
                bool(col.nullable),
                bool(col.primary_key),
            )
        )
    return sorted(sig)


def _fetch_db_immvs(connection: Connection, schemas: set[str | None]) -> dict[str, dict[str, Any]]:
    """Map IMMV table key -> {name, schema, columns, select_sql}."""
    result: dict[str, dict[str, Any]] = {}
    for schema in schemas:
        nsp = (
            connection.dialect.default_schema_name
            if schema is None
            else schema
        )
        rows: list[Row[Any]] = list(
            connection.execute(
                text(
                    """
                    SELECT c.relname AS name,
                           n.nspname AS nspname,
                           pgivm.get_immv_def(c.oid::regclass) AS view_def
                    FROM pgivm.pg_ivm_immv i
                    JOIN pg_class c ON c.oid = i.immvrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = :nspname
                    """
                ),
                {"nspname": nsp},
            )
        )
        for row in rows:
            key = _immv_key(row.name, row.nspname, default_schema=nsp)
            reflected = inspect(connection).get_columns(row.name, schema=row.nspname)
            result[key] = {
                "name": row.name,
                "schema": row.nspname,
                "select_sql": row.view_def,
                "columns": _column_signature_from_reflected(reflected),
            }
    return result


def _column_signature_from_reflected(
    reflected: list[dict[str, Any]],
) -> list[tuple[str, str, bool, bool]]:
    sig: list[tuple[str, str, bool, bool]] = []
    for col in reflected:
        sig.append(
            (
                col["name"],
                str(col["type"]),
                bool(col.get("nullable", True)),
                bool(col.get("primary_key", False)),
            )
        )
    return sorted(sig)


def _immv_key(name: str, schema: str | None, *, default_schema: str) -> str:
    return f"{schema or default_schema}.{name}"


def _metadata_immv_key(table: Table, default_schema: str) -> str:
    return _immv_key(table.name, table.schema, default_schema=default_schema)


def include_object(
    object_: Any,
    name: str,
    type_: str,
    reflected: bool,
    compare_to: Any,
) -> bool:
    """Keep IMMVs out of Alembic's default table create/alter/drop autogenerate."""
    if type_ != "table":
        return True
    if is_ivm_table(object_) or is_ivm_table(compare_to):
        return False
    if reflected and compare_to is None:
        from alembic import context

        migration_context = context.get_context()
        connection = migration_context.connection
        if connection is not None and _table_is_db_immv(
            connection,
            name,
            getattr(object_, "schema", None),
        ):
            return False
    return True


def _table_is_db_immv(connection: Connection, name: str, schema: str | None) -> bool:
    nsp = schema or connection.dialect.default_schema_name
    row = connection.execute(
        text(
            """
            SELECT 1
            FROM pgivm.pg_ivm_immv i
            JOIN pg_class c ON c.oid = i.immvrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relname = :name AND n.nspname = :nspname
            """
        ),
        {"name": name, "nspname": nsp},
    ).first()
    return row is not None


@comparators.dispatch_for("schema")
def compare_immvs(
    autogen_context: AutogenContext,
    upgrade_ops: UpgradeOps,
    schemas: set[str | None],
) -> PriorityDispatchResult:
    metadata = autogen_context.metadata
    if metadata is None:
        return PriorityDispatchResult.CONTINUE

    connection = autogen_context.connection
    if connection is None:
        return PriorityDispatchResult.CONTINUE

    default_schema = connection.dialect.default_schema_name
    db_immvs = _fetch_db_immvs(connection, schemas)
    model_immvs: dict[str, Table] = {}
    for table in iter_ivm_tables(metadata):
        model_immvs[_metadata_immv_key(table, default_schema)] = table

    autogen_context.imports.add("from pgivm.definition import IMMVDefinition")

    for key, table in model_immvs.items():
        if key not in db_immvs:
            definition = IMMVDefinition.from_ivm_table(
                table, dialect=autogen_context.dialect
            )
            upgrade_ops.ops.append(CreateIMMVOp(definition))
            continue

        db = db_immvs[key]
        model_def = IMMVDefinition.from_ivm_table(
            table, dialect=autogen_context.dialect
        )
        columns_changed = db["columns"] != _column_signature(table)
        query_changed = _normalize_sql(db["select_sql"]) != _normalize_sql(
            model_def.select_sql
        )
        if columns_changed or query_changed:
            previous = IMMVDefinition(
                name=db["name"],
                select_sql=db["select_sql"] or model_def.select_sql,
                schema=db["schema"],
            )
            upgrade_ops.ops.append(
                ReplaceIMMVOp(
                    model_def,
                    previous=previous,
                )
            )

    for key, db in db_immvs.items():
        if key not in model_immvs:
            upgrade_ops.ops.append(
                DropIMMVOp(
                    IMMVDefinition(
                        name=db["name"],
                        select_sql=db["select_sql"] or "SELECT 1",
                        schema=db["schema"],
                    )
                )
            )

    return PriorityDispatchResult.CONTINUE


def _render_immv_def(defn: IMMVDefinition) -> str:
    if defn.schema:
        return (
            f"IMMVDefinition({defn.name!r}, {defn.select_sql!r}, "
            f"schema={defn.schema!r})"
        )
    return f"IMMVDefinition({defn.name!r}, {defn.select_sql!r})"


@renderers.dispatch_for(CreateIMMVOp)
def render_create_immv(autogen_context: AutogenContext, op: CreateIMMVOp) -> str:
    autogen_context.imports.add("from pgivm.definition import IMMVDefinition")
    return f"op.create_immv({_render_immv_def(op.target)})"


@renderers.dispatch_for(DropIMMVOp)
def render_drop_immv(autogen_context: AutogenContext, op: DropIMMVOp) -> str:
    autogen_context.imports.add("from pgivm.definition import IMMVDefinition")
    return f"op.drop_immv({_render_immv_def(op.target)})"


@renderers.dispatch_for(ReplaceIMMVOp)
def render_replace_immv(autogen_context: AutogenContext, op: ReplaceIMMVOp) -> str:
    autogen_context.imports.add("from pgivm.definition import IMMVDefinition")
    if op.previous is None:
        raise ValueError("ReplaceIMMVOp requires previous= for rendering")
    return (
        f"op.replace_immv({_render_immv_def(op.target)}, "
        f"previous={_render_immv_def(op.previous)})"
    )


_IMMV_OP_TYPES = (CreateIMMVOp, DropIMMVOp, ReplaceIMMVOp)


def reorder_immv_ops(upgrade_ops: UpgradeOps) -> None:
    """Run IMMV create/replace after tables; IMMV drop before tables on downgrade."""
    immv_ops = [op for op in upgrade_ops.ops if isinstance(op, _IMMV_OP_TYPES)]
    if not immv_ops:
        return
    upgrade_ops.ops = [op for op in upgrade_ops.ops if op not in immv_ops]
    upgrade_ops.ops.extend(immv_ops)


def process_revision_directives(context, revision, directives):
    """Place IMMV ops after table DDL in upgrade; before table drops in downgrade."""
    if not directives:
        return
    script = directives[0]
    if script.upgrade_ops is not None:
        reorder_immv_ops(script.upgrade_ops)
    if script.downgrade_ops is not None:
        # downgrade: drop IMMVs while base tables still exist
        immv_ops = [
            op
            for op in script.downgrade_ops.ops
            if isinstance(op, _IMMV_OP_TYPES)
        ]
        if immv_ops:
            rest = [
                op for op in script.downgrade_ops.ops if op not in immv_ops
            ]
            script.downgrade_ops.ops = immv_ops + rest


def register_autogenerate() -> None:
    global _autogen_registered
    _autogen_registered = True
