"""SQLAlchemy Table subclass for pg_ivm incremental materialized views."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import Column, MetaData, Select, Table
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import SchemaItem

IVM_INFO_KEY = "pgivm_ivm"
IVM_SELECT_KEY = "pgivm_select"
METADATA_IMMVS_KEY = "pgivm_immvs"


def is_ivm_table(table: SchemaItem | None) -> bool:
    if table is None:
        return False
    if isinstance(table, IVMTable):
        return True
    info = getattr(table, "info", None)
    return bool(info and info.get(IVM_INFO_KEY))


def get_ivm_select(table: Table) -> Select[Any]:
    if IVM_SELECT_KEY not in table.info:
        raise ValueError(f"Table {table.name!r} has no pg_ivm backing select")
    return table.info[IVM_SELECT_KEY]


def mark_ivm_table(table: Table, select: Select[Any]) -> Table:
    """Tag an existing Table (e.g. from SQLModel) as an IMMV."""
    table.info[IVM_INFO_KEY] = True
    table.info[IVM_SELECT_KEY] = select
    immvs: set[str] = table.metadata.info.setdefault(METADATA_IMMVS_KEY, set())
    key = f"{table.schema}.{table.name}" if table.schema else table.name
    immvs.add(key)
    return table


def register_ivm_table(table: Table) -> None:
    mark_ivm_table(table, get_ivm_select(table))


def iter_ivm_tables(metadata: MetaData) -> list[Table]:
    return [t for t in metadata.tables.values() if is_ivm_table(t)]


def compile_ivm_select(
    select_stmt: Select[Any],
    *,
    dialect: postgresql.dialect | None = None,
) -> str:
    dialect = dialect or postgresql.dialect()
    compiled = select_stmt.compile(
        dialect=dialect,
        compile_kwargs={"literal_binds": True},
    )
    return str(compiled)


class IVMTable(Table):
    """A relation maintained by pg_ivm; behaves like Table for SELECT/ORM use."""

    def __init__(
        self,
        *args: Any,
        select: Select[Any] | None = None,
        **kwargs: Any,
    ) -> None:
        info = dict(kwargs.pop("info", None) or {})
        info[IVM_INFO_KEY] = True
        if select is not None:
            info[IVM_SELECT_KEY] = select
        super().__init__(*args, info=info, **kwargs)
        if select is None and IVM_SELECT_KEY not in self.info:
            raise ValueError("IVMTable requires a backing Select in info['pgivm_select']")
        register_ivm_table(self)

    @property
    def ivm_select(self) -> Select[Any]:
        return get_ivm_select(self)

    def to_definition(self, *, dialect: postgresql.dialect | None = None) -> "IMMVDefinition":
        from pgivm.definition import IMMVDefinition

        return IMMVDefinition.from_ivm_table(self, dialect=dialect)


def build_ivm_table(
    name: str,
    metadata: MetaData,
    columns: list[Column[Any]],
    select: Select[Any] | Callable[[], Select[Any]],
    *,
    schema: str | None = None,
) -> IVMTable:
    resolved = select() if callable(select) else select
    return IVMTable(
        name,
        metadata,
        *columns,
        schema=schema,
        select=resolved,
    )

