from __future__ import annotations

from typing import Any

from alembic.operations import MigrateOperation
from alembic.operations import Operations
from sqlalchemy import literal
from sqlalchemy.dialects import postgresql

from pgivm_alembic.objects import IVMTableDefinition


@Operations.register_operation("create_ivm_table")
class CreateIVMTableOp(MigrateOperation):
    def __init__(self, definition: IVMTableDefinition) -> None:
        self.definition = definition

    @classmethod
    def create_ivm_table(
        cls,
        operations: Operations,
        name: str,
        definition_sql: str,
        *,
        schema: str | None = None,
        columns: list[dict[str, Any]] | None = None,
        with_data: bool = True,
    ) -> Any:
        definition = IVMTableDefinition.from_values(
            name=name,
            schema=schema,
            definition_sql=definition_sql,
            columns=columns or (),
            with_data=with_data,
        )
        return operations.invoke(cls(definition))

    def reverse(self) -> DropIVMTableOp:
        return DropIVMTableOp(self.definition)


@Operations.register_operation("drop_ivm_table")
class DropIVMTableOp(MigrateOperation):
    def __init__(self, definition: IVMTableDefinition) -> None:
        self.definition = definition

    @classmethod
    def drop_ivm_table(
        cls,
        operations: Operations,
        name: str,
        definition_sql: str = "",
        *,
        schema: str | None = None,
        columns: list[dict[str, Any]] | None = None,
        with_data: bool = True,
    ) -> Any:
        definition = IVMTableDefinition.from_values(
            name=name,
            schema=schema,
            definition_sql=definition_sql,
            columns=columns or (),
            with_data=with_data,
        )
        return operations.invoke(cls(definition))

    def reverse(self) -> CreateIVMTableOp:
        return CreateIVMTableOp(self.definition)


@Operations.register_operation("replace_ivm_table")
class ReplaceIVMTableOp(MigrateOperation):
    def __init__(
        self,
        new_definition: IVMTableDefinition,
        old_definition: IVMTableDefinition,
    ) -> None:
        self.new_definition = new_definition
        self.old_definition = old_definition

    @classmethod
    def replace_ivm_table(
        cls,
        operations: Operations,
        name: str,
        definition_sql: str,
        previous_definition_sql: str,
        *,
        schema: str | None = None,
        columns: list[dict[str, Any]] | None = None,
        previous_columns: list[dict[str, Any]] | None = None,
        with_data: bool = True,
        previous_with_data: bool = True,
    ) -> Any:
        new_definition = IVMTableDefinition.from_values(
            name=name,
            schema=schema,
            definition_sql=definition_sql,
            columns=columns or (),
            with_data=with_data,
        )
        old_definition = IVMTableDefinition.from_values(
            name=name,
            schema=schema,
            definition_sql=previous_definition_sql,
            columns=previous_columns or (),
            with_data=previous_with_data,
        )
        return operations.invoke(cls(new_definition, old_definition))

    def reverse(self) -> ReplaceIVMTableOp:
        return ReplaceIVMTableOp(self.old_definition, self.new_definition)


@Operations.implementation_for(CreateIVMTableOp)
def create_ivm_table(
    operations: Operations, operation: CreateIVMTableOp
) -> None:
    _create_ivm_table(operations, operation.definition)


@Operations.implementation_for(DropIVMTableOp)
def drop_ivm_table(operations: Operations, operation: DropIVMTableOp) -> None:
    _drop_ivm_table(operations, operation.definition)


@Operations.implementation_for(ReplaceIVMTableOp)
def replace_ivm_table(
    operations: Operations, operation: ReplaceIVMTableOp
) -> None:
    _drop_ivm_table(operations, operation.old_definition)
    _create_ivm_table(operations, operation.new_definition)


def _create_ivm_table(
    operations: Operations, definition: IVMTableDefinition
) -> None:
    dialect = _dialect_for(operations)
    _execute(operations, "CREATE EXTENSION IF NOT EXISTS pg_ivm")
    _execute(
        operations,
        "SELECT pgivm.create_immv("
        f"{_literal(definition.immv_name, dialect)}, "
        f"{_literal(definition.definition_sql, dialect)}"
        ")"
    )
    if not definition.with_data:
        _execute(
            operations,
            "SELECT pgivm.refresh_immv("
            f"{_literal(definition.immv_name, dialect)}, false)"
        )
    _execute(
        operations,
        f"COMMENT ON TABLE {_quoted_relation(definition)} IS "
        f"{_literal(definition.as_comment_payload(), dialect)}"
    )


def _drop_ivm_table(
    operations: Operations, definition: IVMTableDefinition
) -> None:
    _execute(operations, f"DROP TABLE IF EXISTS {_quoted_relation(definition)}")


def _dialect_for(operations: Operations) -> Any:
    bind = operations.get_bind()
    if bind is None:
        return postgresql.dialect()
    return bind.dialect


def _literal(value: str, dialect: Any) -> str:
    return str(
        literal(value).compile(
            dialect=dialect,
            compile_kwargs={"literal_binds": True},
        )
    )


def _execute(operations: Operations, sql: str) -> None:
    bind = operations.get_bind()
    if bind is None:
        operations.execute(sql.replace(":", r"\:"))
        return
    bind.exec_driver_sql(sql)


def _quoted_relation(definition: IVMTableDefinition) -> str:
    name = _quote_identifier(definition.name)
    if definition.schema is None:
        return name
    return f"{_quote_identifier(definition.schema)}.{name}"


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'
