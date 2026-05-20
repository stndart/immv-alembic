"""SQLModel helpers: IVM models share the Table interface for SELECT/ORM."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from sqlmodel import SQLModel
from sqlmodel.sql.expression import Select

from pgivm.table import is_ivm_table, mark_ivm_table

T = TypeVar("T", bound=type[SQLModel])


def attach_ivm_table(
    cls: type[SQLModel],
    select: Select[Any] | Callable[[], Select[Any]],
) -> type[SQLModel]:
    """Replace a SQLModel ``table=True`` class table with an :class:`IVMTable`."""
    if not hasattr(cls, "__table__"):
        raise TypeError(f"{cls.__name__} has no __table__; use table=True on the model")

    resolved = select() if callable(select) else select
    mark_ivm_table(cls.__table__, resolved)
    return cls


def ivm(
    select: Select[Any] | Callable[[], Select[Any]],
) -> Callable[[T], T]:
    """Decorator: mark a SQLModel as an IMMV backed by ``select``."""

    def decorator(cls: T) -> T:
        if not hasattr(cls, "__tablename__"):
            raise TypeError(
                f"@ivm requires table=True on {cls.__name__} "
                "(define the model before decorating)"
            )
        attach_ivm_table(cls, select)
        return cls

    return decorator


def refresh_ivm_session(session: Any, *models: type[SQLModel]) -> None:
    """Expire ORM state for IVM models so the next read sees DB-maintained rows."""
    for model in models:
        table = getattr(model, "__table__", None)
        if table is not None and is_ivm_table(table):
            session.expire_all()
            return
    session.expire_all()
