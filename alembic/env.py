from logging.config import fileConfig
import os
from pathlib import Path
import sys

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context
from sqlmodel import SQLModel

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for path in (ROOT, SRC):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import models  # noqa: F401, E402
import pgivm_alembic.comparators  # noqa: F401, E402
import pgivm_alembic.operations  # noqa: F401, E402
import pgivm_alembic.renderers  # noqa: F401, E402
from pgivm_alembic.inspection import load_database_ivm_definitions  # noqa: E402
from pgivm_alembic.objects import is_ivm_table  # noqa: E402
from pgivm_alembic.operations import CreateIVMTableOp  # noqa: E402
from pgivm_alembic.operations import DropIVMTableOp  # noqa: E402
from pgivm_alembic.operations import ReplaceIVMTableOp  # noqa: E402

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config
if database_url := os.getenv("SQLALCHEMY_URL") or os.getenv("DATABASE_URL"):
    config.set_main_option("sqlalchemy.url", database_url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def include_object(database_ivm_names=None):
    database_ivm_names = database_ivm_names or set()

    def should_include(object_, name, type_, reflected, compare_to):
        if type_ != "table":
            return True

        metadata_table = compare_to if reflected else object_
        if is_ivm_table(metadata_table):
            return False

        schema = getattr(object_, "schema", None)
        if reflected and (schema, name) in database_ivm_names:
            return False

        return True

    return should_include


def process_revision_directives(context, revision, directives) -> None:
    if not directives:
        return

    script = directives[0]
    _order_ivm_operations(script.upgrade_ops)
    _order_ivm_operations(script.downgrade_ops)


def _order_ivm_operations(container) -> None:
    ivm_drop_ops = []
    ordinary_ops = []
    ivm_create_or_replace_ops = []

    for operation in container.ops:
        if isinstance(operation, DropIVMTableOp):
            ivm_drop_ops.append(operation)
        elif isinstance(operation, (CreateIVMTableOp, ReplaceIVMTableOp)):
            ivm_create_or_replace_ops.append(operation)
        else:
            ordinary_ops.append(operation)

    container.ops = ivm_drop_ops + ordinary_ops + ivm_create_or_replace_ops


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_object=include_object(),
        process_revision_directives=process_revision_directives,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.begin() as connection:
        database_ivm_names = set(load_database_ivm_definitions(connection).keys())
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object(database_ivm_names),
            process_revision_directives=process_revision_directives,
        )

        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
