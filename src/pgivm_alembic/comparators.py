from __future__ import annotations

from alembic.autogenerate import comparators

from pgivm_alembic.inspection import load_database_ivm_definitions
from pgivm_alembic.objects import iter_metadata_ivm_definitions
from pgivm_alembic.operations import CreateIVMTableOp
from pgivm_alembic.operations import DropIVMTableOp
from pgivm_alembic.operations import ReplaceIVMTableOp


@comparators.dispatch_for("schema")
def compare_ivm_tables(autogen_context, upgrade_ops, schemas) -> None:
    dialect = autogen_context.connection.dialect
    metadata_definitions = {
        definition.key: definition
        for definition in iter_metadata_ivm_definitions(
            autogen_context.metadata, dialect=dialect
        )
    }
    database_definitions = load_database_ivm_definitions(
        autogen_context.connection, schemas
    )

    for key in sorted(metadata_definitions.keys() - database_definitions.keys()):
        upgrade_ops.ops.append(CreateIVMTableOp(metadata_definitions[key]))

    for key in sorted(database_definitions.keys() - metadata_definitions.keys()):
        upgrade_ops.ops.append(DropIVMTableOp(database_definitions[key]))

    for key in sorted(metadata_definitions.keys() & database_definitions.keys()):
        metadata_definition = metadata_definitions[key]
        database_definition = database_definitions[key]
        if metadata_definition.fingerprint != database_definition.fingerprint:
            upgrade_ops.ops.append(
                ReplaceIVMTableOp(metadata_definition, database_definition)
            )
