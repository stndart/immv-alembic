FROM ghcr.io/astral-sh/uv:alpine3.23

RUN uv python install 3.13

COPY pyproject.toml /app/
COPY uv.lock /app/
COPY ./src/__init__.py /app/src/

WORKDIR /app

RUN uv sync

COPY ./src /app/src
COPY ./alembic.ini /app/alembic.ini
COPY ./alembic /app/alembic

CMD ["uv", "run", "--with", "watchfiles", "watchfiles", "loop"]