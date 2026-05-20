from sqlmodel import Field, SQLModel, select, col

from pgivm import ivm


class TableA(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    field_a: str = Field(nullable=False)
    field_b: int | None = Field(default=None, nullable=True)


class TableB(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    remote_id: int = Field(foreign_key="tablea.id")
    filter_a: bool = Field(nullable=False)


@ivm(
    select=lambda: (
        select(TableA.id, TableA.field_a)
        .select_from(TableA)
        .join(TableB, col(TableA.id) == TableB.remote_id)
        .where(col(TableB.filter_a).is_(True))
    ),
)
class Table_IVM(SQLModel, table=True):
    """
    Incrementally maintained materialized view (pg_ivm IMMV).

    Backing query:
        SELECT tablea.id, tablea.field_a
        FROM tablea
        JOIN tableb ON tablea.id = tableb.remote_id
        WHERE tableb.filter_a IS TRUE

    Use ``select(Table_IVM).where(...)`` like any table. After changing base
    tables in the same session, call ``session.expire_all()`` or
    ``session.refresh(instance)`` to see IMMV rows maintained by pg_ivm.
    """

    __tablename__ = "table_ivm"

    id: int | None = Field(default=None, primary_key=True)
    field_a: str
