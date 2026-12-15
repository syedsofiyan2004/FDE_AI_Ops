# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183
# PostgreSQL 18.7 (the existing pinned Alpine image) with pgvector compiled from a pinned,
# checksum-verified source release. Only the extension files reach the final image (ADR-033).
FROM postgres:18.7-alpine@sha256:4239b4eefbca93fc6c8acc998198c6fdccfdf74d1c05f4aebf882998bdc01411 AS build
ARG PGVECTOR_VERSION=0.8.7
ARG PGVECTOR_SHA256=cac0b10c360f05b2d521200105ba3697e773d4cd3731f5a915a7e37ebe0bea85
RUN apk add --no-cache build-base
ADD --checksum=sha256:${PGVECTOR_SHA256} \
    https://github.com/pgvector/pgvector/archive/refs/tags/v${PGVECTOR_VERSION}.tar.gz /tmp/pgvector.tar.gz
# with_llvm=no: the server's JIT bitcode toolchain is not in the image. OPTFLAGS="": portable build.
RUN tar -xzf /tmp/pgvector.tar.gz -C /tmp \
    && make -C /tmp/pgvector-${PGVECTOR_VERSION} with_llvm=no OPTFLAGS="" \
    && make -C /tmp/pgvector-${PGVECTOR_VERSION} with_llvm=no OPTFLAGS="" install DESTDIR=/out

FROM postgres:18.7-alpine@sha256:4239b4eefbca93fc6c8acc998198c6fdccfdf74d1c05f4aebf882998bdc01411
COPY --from=build /out/usr/local/lib/postgresql/ /usr/local/lib/postgresql/
COPY --from=build /out/usr/local/share/postgresql/extension/ /usr/local/share/postgresql/extension/
