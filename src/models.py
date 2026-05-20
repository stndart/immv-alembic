from sqlmodel import SQLModel, Field


class TableA(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    field_a: str = Field(nullable=False)
    field_b: int = Field(nullable=True)


class TableB(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    remote_id: int = Field(foreign_key="table_a.id")
    filter_a: bool = Field(nullable=False)


class Table_IVM(SQLModel, table=True):
    """
    Represents IVM table that is built by something like
    `SELECT tablea.id, tablea.field_a from tablea join tableb on tablea.id = tableb.remote_id where tableb.filter_a = true`
    """

    ...
