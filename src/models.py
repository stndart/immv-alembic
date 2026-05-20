from sqlalchemy import select
from sqlmodel import Field
from sqlmodel import SQLModel

from pgivm_alembic import mark_as_ivm


class TableA(SQLModel, table=True):
    __tablename__ = "table_a"

    id: int | None = Field(default=None, primary_key=True)
    field_a: str = Field(nullable=False)
    field_b: int | None = Field(nullable=True)


class TableB(SQLModel, table=True):
    __tablename__ = "table_b"

    id: int | None = Field(default=None, primary_key=True)
    remote_id: int = Field(foreign_key="table_a.id")
    filter_a: bool = Field(nullable=False)


class Table_IVM(SQLModel, table=True):
    """
    Represents IVM table that is built by something like
    `SELECT tablea.id, tablea.field_a from tablea join tableb on tablea.id = tableb.remote_id where tableb.filter_a = true`
    """

    __tablename__ = "table_ivm"

    id: int = Field(primary_key=True)
    field_a: str = Field(nullable=False)


mark_as_ivm(
    Table_IVM.__table__,
    select(
        TableA.__table__.c.id,
        TableA.__table__.c.field_a,
    )
    .select_from(
        TableA.__table__.join(
            TableB.__table__,
            TableA.__table__.c.id == TableB.__table__.c.remote_id,
        )
    )
    .where(TableB.__table__.c.filter_a.is_(True)),
)
