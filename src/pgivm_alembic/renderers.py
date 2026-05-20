from __future__ import annotations

from alembic.autogenerate import renderers

from pgivm_alembic.objects import IVMTableDefinition
from pgivm_alembic.operations import CreateIVMTableOp
from pgivm_alembic.operations import DropIVMTableOp
from pgivm_alembic.operations import ReplaceIVMTableOp


@renderers.dispatch_for(CreateIVMTableOp)
def render_create_ivm_table(autogen_context, operation: CreateIVMTableOp) -> str:
    _add_import(autogen_context)
    return _render_call("create_ivm_table", operation.definition)


@renderers.dispatch_for(DropIVMTableOp)
def render_drop_ivm_table(autogen_context, operation: DropIVMTableOp) -> str:
    _add_import(autogen_context)
    return _render_call("drop_ivm_table", operation.definition)


@renderers.dispatch_for(ReplaceIVMTableOp)
def render_replace_ivm_table(
    autogen_context, operation: ReplaceIVMTableOp
) -> str:
    _add_import(autogen_context)
    new_definition = operation.new_definition
    old_definition = operation.old_definition
    lines = [
        "op.replace_ivm_table(",
        f"    name={new_definition.name!r},",
        f"    definition_sql={new_definition.definition_sql!r},",
        f"    previous_definition_sql={old_definition.definition_sql!r},",
        f"    schema={new_definition.schema!r},",
        f"    columns={_columns(new_definition)!r},",
        f"    previous_columns={_columns(old_definition)!r},",
        f"    with_data={new_definition.with_data!r},",
        f"    previous_with_data={old_definition.with_data!r},",
        ")",
    ]
    return "\n".join(lines)


def _render_call(name: str, definition: IVMTableDefinition) -> str:
    lines = [
        f"op.{name}(",
        f"    name={definition.name!r},",
        f"    definition_sql={definition.definition_sql!r},",
        f"    schema={definition.schema!r},",
        f"    columns={_columns(definition)!r},",
        f"    with_data={definition.with_data!r},",
        ")",
    ]
    return "\n".join(lines)


def _columns(definition: IVMTableDefinition) -> list[dict[str, object]]:
    return [column.as_dict() for column in definition.columns]


def _add_import(autogen_context) -> None:
    return None
