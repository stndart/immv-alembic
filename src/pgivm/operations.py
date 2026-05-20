"""Alembic custom operations for pg_ivm (replaceable-object pattern)."""

from __future__ import annotations

from typing import Any

from alembic.operations import MigrateOperation, Operations

from pgivm.definition import IMMVDefinition

_ops_registered = False


class ReversibleIMMVOp(MigrateOperation):
    def __init__(self, target: IMMVDefinition) -> None:
        self.target = target

    @classmethod
    def invoke_for_target(cls, operations: Operations, target: IMMVDefinition) -> Any:
        op = cls(target)
        return operations.invoke(op)

    def reverse(self) -> ReversibleIMMVOp:
        raise NotImplementedError()

    @classmethod
    def _resolve_previous(
        cls,
        operations: Operations,
        *,
        replaces: str | None,
        replace_with: str | None,
        previous: IMMVDefinition | None,
    ) -> IMMVDefinition:
        if previous is not None:
            return previous
        ident = replaces or replace_with
        if not ident:
            raise TypeError("replaces, replace_with, or previous= is required")
        version, objname = ident.split(".", 1)
        module = operations.get_context().script.get_revision(version).module
        obj = getattr(module, objname)
        if not isinstance(obj, IMMVDefinition):
            raise TypeError(f"{ident} is not an IMMVDefinition")
        return obj

    @classmethod
    def replace(
        cls,
        operations: Operations,
        target: IMMVDefinition,
        *,
        replaces: str | None = None,
        replace_with: str | None = None,
        previous: IMMVDefinition | None = None,
    ) -> None:
        if replaces or (not replace_with and previous is None):
            old = cls._resolve_previous(
                operations,
                replaces=replaces,
                replace_with=None,
                previous=previous,
            )
            operations.invoke(cls(old).reverse())
            operations.invoke(cls(target))
        elif replace_with or previous is not None:
            old = cls._resolve_previous(
                operations,
                replaces=None,
                replace_with=replace_with,
                previous=previous,
            )
            operations.invoke(cls(target).reverse())
            operations.invoke(cls(old))
        else:
            raise TypeError("replaces, replace_with, or previous= is required")


@Operations.register_operation("create_immv", "invoke_for_target")
@Operations.register_operation("replace_immv", "replace")
class CreateIMMVOp(ReversibleIMMVOp):
    def reverse(self) -> DropIMMVOp:
        return DropIMMVOp(self.target)


@Operations.register_operation("drop_immv", "invoke_for_target")
class DropIMMVOp(ReversibleIMMVOp):
    def reverse(self) -> CreateIMMVOp:
        return CreateIMMVOp(self.target)


class ReplaceIMMVOp(ReversibleIMMVOp):
    """Marker op for autogenerate rendering (upgrade uses drop + create)."""

    def __init__(
        self,
        target: IMMVDefinition,
        *,
        previous: IMMVDefinition | None = None,
        replaces: str | None = None,
        replace_with: str | None = None,
    ) -> None:
        super().__init__(target)
        self.previous = previous
        self.replaces = replaces
        self.replace_with = replace_with

    def reverse(self) -> ReplaceIMMVOp:
        if self.previous is None:
            raise ValueError("ReplaceIMMVOp.reverse() requires previous= definition")
        return ReplaceIMMVOp(self.previous, previous=self.target)


@Operations.implementation_for(CreateIMMVOp)
def create_immv_impl(operations: Operations, operation: CreateIMMVOp) -> None:
    operations.execute(operation.target.create_sql)


@Operations.implementation_for(DropIMMVOp)
def drop_immv_impl(operations: Operations, operation: DropIMMVOp) -> None:
    operations.execute(operation.target.drop_sql)


@Operations.implementation_for(ReplaceIMMVOp)
def replace_immv_impl(operations: Operations, operation: ReplaceIMMVOp) -> None:
    operations.invoke(DropIMMVOp(operation.target))
    operations.invoke(CreateIMMVOp(operation.target))


def register_operations() -> None:
    global _ops_registered
    _ops_registered = True
