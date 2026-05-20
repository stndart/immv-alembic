from __future__ import annotations

from typing import Any

from sqlalchemy import inspect
from sqlalchemy import text
from sqlalchemy.dialects import postgresql

from pgivm_alembic.objects import IVMColumn
from pgivm_alembic.objects import IVMTableDefinition


def load_database_ivm_definitions(
    connection: Any,
    schemas: set[str | None] | list[str | None] | None = None,
) -> dict[tuple[str | None, str], IVMTableDefinition]:
    if connection is None or connection.dialect.name != "postgresql":
        return {}

    extension_catalog = connection.execute(
        text("SELECT to_regclass('pgivm.pg_ivm_immv')")
    ).scalar()
    if extension_catalog is None:
        return {}

    inspector = inspect(connection)
    default_schema = inspector.default_schema_name
    schema_filter = _effective_schemas(schemas, default_schema)

    rows = connection.execute(
        text(
            """
            SELECT
                n.nspname AS schema_name,
                c.relname AS table_name,
                pgivm.get_immv_def(c.oid) AS definition_sql,
                obj_description(c.oid, 'pg_class') AS table_comment
            FROM pgivm.pg_ivm_immv immv
            JOIN pg_catalog.pg_class c ON c.oid = immv.immvrelid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            """
        )
    ).mappings()

    definitions: dict[tuple[str | None, str], IVMTableDefinition] = {}
    dialect = postgresql.dialect()
    for row in rows:
        schema = None if row["schema_name"] == default_schema else row["schema_name"]
        if schema_filter is not None and schema not in schema_filter:
            continue

        table_name = row["table_name"]
        definition = IVMTableDefinition.from_comment_payload(row["table_comment"])
        if definition is None:
            columns = tuple(
                IVMColumn(
                    name=column["name"],
                    type_=column["type"].compile(dialect=dialect),
                    nullable=column.get("nullable", True),
                    primary_key=False,
                )
                for column in inspector.get_columns(table_name, schema=schema)
            )
            definition = IVMTableDefinition(
                name=table_name,
                schema=schema,
                definition_sql=row["definition_sql"],
                columns=columns,
            )
        else:
            definition = IVMTableDefinition(
                name=table_name,
                schema=schema,
                definition_sql=definition.definition_sql,
                columns=definition.columns,
                with_data=definition.with_data,
            )

        definitions[definition.key] = definition

    return definitions


def _effective_schemas(
    schemas: set[str | None] | list[str | None] | None,
    default_schema: str,
) -> set[str | None] | None:
    if schemas is None:
        return {None}
    if len(schemas) == 0:
        return None
    return {None if schema in (None, default_schema) else schema for schema in schemas}
