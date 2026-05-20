from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import Table

IVM_INFO_KEY = "pgivm_alembic"
COMMENT_PREFIX = "pgivm_alembic:"


@dataclass(frozen=True)
class IVMColumn:
    name: str
    type_: str
    nullable: bool = True
    primary_key: bool = False

    @classmethod
    def from_sqlalchemy(cls, column: Any, dialect: Any | None = None) -> IVMColumn:
        dialect = dialect or postgresql.dialect()
        return cls(
            name=column.name,
            type_=column.type.compile(dialect=dialect),
            nullable=column.nullable,
            primary_key=column.primary_key,
        )

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> IVMColumn:
        return cls(
            name=data["name"],
            type_=data["type_"],
            nullable=data.get("nullable", True),
            primary_key=data.get("primary_key", False),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type_": self.type_,
            "nullable": self.nullable,
            "primary_key": self.primary_key,
        }


@dataclass(frozen=True)
class IVMTableDefinition:
    name: str
    definition_sql: str
    schema: str | None = None
    columns: tuple[IVMColumn, ...] = ()
    with_data: bool = True

    @classmethod
    def from_values(
        cls,
        *,
        name: str,
        definition_sql: str,
        schema: str | None = None,
        columns: tuple[IVMColumn, ...] | list[IVMColumn | dict[str, Any]] = (),
        with_data: bool = True,
    ) -> IVMTableDefinition:
        return cls(
            name=name,
            definition_sql=definition_sql,
            schema=schema,
            columns=tuple(
                column
                if isinstance(column, IVMColumn)
                else IVMColumn.from_mapping(column)
                for column in columns
            ),
            with_data=with_data,
        )

    @property
    def key(self) -> tuple[str | None, str]:
        return (self.schema, self.name)

    @property
    def immv_name(self) -> str:
        if self.schema is None:
            return self.name
        return f"{self.schema}.{self.name}"

    @property
    def fingerprint(self) -> str:
        payload = {
            "definition_sql": " ".join(self.definition_sql.split()),
            "columns": [column.as_dict() for column in self.columns],
            "with_data": self.with_data,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return sha256(encoded.encode("utf-8")).hexdigest()

    def as_comment_payload(self) -> str:
        payload = {
            "version": 1,
            "name": self.name,
            "schema": self.schema,
            "definition_sql": self.definition_sql,
            "columns": [column.as_dict() for column in self.columns],
            "with_data": self.with_data,
            "fingerprint": self.fingerprint,
        }
        return COMMENT_PREFIX + json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        )

    @classmethod
    def from_comment_payload(
        cls, comment: str | None
    ) -> IVMTableDefinition | None:
        if not comment or not comment.startswith(COMMENT_PREFIX):
            return None
        payload = json.loads(comment[len(COMMENT_PREFIX) :])
        return cls.from_values(
            name=payload["name"],
            schema=payload.get("schema"),
            definition_sql=payload["definition_sql"],
            columns=payload.get("columns", ()),
            with_data=payload.get("with_data", True),
        )


def mark_as_ivm(
    table: Table,
    selectable: Any,
    *,
    schema: str | None = None,
    with_data: bool = True,
) -> Table:
    table.info[IVM_INFO_KEY] = {
        "selectable": selectable,
        "schema": schema,
        "with_data": with_data,
    }
    return table


def is_ivm_table(table: Any | None) -> bool:
    return isinstance(table, Table) and IVM_INFO_KEY in table.info


def definition_from_table(
    table: Table, dialect: Any | None = None
) -> IVMTableDefinition:
    info = table.info[IVM_INFO_KEY]
    dialect = dialect or postgresql.dialect()
    selectable = info["selectable"]
    if isinstance(selectable, str):
        definition_sql = selectable
    else:
        definition_sql = str(
            selectable.compile(
                dialect=dialect,
                compile_kwargs={"literal_binds": True},
            )
        )

    return IVMTableDefinition(
        name=table.name,
        schema=info.get("schema", table.schema),
        definition_sql=definition_sql,
        columns=tuple(IVMColumn.from_sqlalchemy(column, dialect) for column in table.c),
        with_data=info.get("with_data", True),
    )


def iter_metadata_ivm_definitions(
    metadata: Any, dialect: Any | None = None
) -> list[IVMTableDefinition]:
    if metadata is None:
        return []
    metadatas = metadata if isinstance(metadata, (list, tuple)) else [metadata]
    definitions: list[IVMTableDefinition] = []
    for metadata_item in metadatas:
        for table in metadata_item.tables.values():
            if is_ivm_table(table):
                definitions.append(definition_from_table(table, dialect))
    return definitions
