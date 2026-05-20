FROM postgres:18.3-bookworm AS builder

RUN apt-get update && apt-get install -y postgresql-server-dev-18 git make gcc

# compile pg_ivm from source
RUN git clone https://github.com/sraoss/pg_ivm.git -b v1.14 --single-branch \
    && cd /pg_ivm \
    && make && make install \
    && cd / \
    && rm -rf pg_ivm

FROM postgres:18.3-bookworm

COPY --from=builder /usr/lib/postgresql/18/lib/ /usr/lib/postgresql/18/lib/
COPY --from=builder /usr/share/postgresql/18/extension/pg_ivm.control /usr/share/postgresql/18/extension/
COPY --from=builder /usr/share/postgresql/18/extension/pg_ivm*.sql /usr/share/postgresql/18/extension/

CMD ["postgres", "-c", "shared_preload_libraries=pg_ivm"]