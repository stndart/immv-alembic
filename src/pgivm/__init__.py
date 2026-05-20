"""pg_ivm integration for SQLAlchemy, SQLModel, and Alembic."""

from pgivm.autogenerate import process_revision_directives, register_autogenerate
from pgivm.definition import IMMVDefinition
from pgivm.operations import register_operations
from pgivm.sqlmodel import ivm
from pgivm.table import (
    IVMTable,
    compile_ivm_select,
    get_ivm_select,
    is_ivm_table,
    mark_ivm_table,
)

__all__ = [
    "IMMVDefinition",
    "IVMTable",
    "compile_ivm_select",
    "is_ivm_table",
    "ivm",
    "process_revision_directives",
    "register_autogenerate",
    "get_ivm_select",
    "mark_ivm_table",
    "register_operations",
]
