"""Replaceable-object definition for pg_ivm IMMVs (Alembic cookbook pattern)."""

from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy import Table
from sqlalchemy.dialects import postgresql

from pgivm.table import compile_ivm_select, get_ivm_select, is_ivm_table


def _quote_ident(name: str) -> str:
    return name.replace('"', '""')


@dataclass(frozen=True, slots=True)
class IMMVDefinition:
    """Named IMMV with backing SELECT text for create_immv / replace_immv ops."""

    name: str
    select_sql: str
    schema: str | None = None

    @property
    def qualified_name(self) -> str:
        if self.schema:
            return f'"{_quote_ident(self.schema)}"."{_quote_ident(self.name)}"'
        return f'"{_quote_ident(self.name)}"'

    @property
    def create_sql(self) -> str:
        immv_arg = self.name.replace("'", "''")
        query = self.select_sql.replace("'", "''")
        return f"SELECT pgivm.create_immv('{immv_arg}', '{query}')"

    @property
    def drop_sql(self) -> str:
        return f"DROP TABLE IF EXISTS {self.qualified_name} CASCADE"

    @classmethod
    def from_ivm_table(
        cls,
        table: Table,
        *,
        dialect: postgresql.dialect | None = None,
    ) -> IMMVDefinition:
        if not is_ivm_table(table):
            raise TypeError(f"Expected an IVM table, got {type(table)!r}")
        return cls(
            name=table.name,
            select_sql=compile_ivm_select(get_ivm_select(table), dialect=dialect),
            schema=table.schema,
        )

    def __repr__(self) -> str:
        return (
            f"IMMVDefinition({self.name!r}, {self.select_sql!r}, "
            f"schema={self.schema!r})"
        )
