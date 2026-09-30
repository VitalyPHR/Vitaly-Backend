# Build official sources because the published MinIO images are unavailable.
FROM golang:1.24-bookworm AS mc-build
WORKDIR /src
RUN git clone --depth 1 --branch RELEASE.2025-08-13T08-35-41Z https://github.com/minio/mc.git .
RUN CGO_ENABLED=0 go build -trimpath -o /out/mc .

FROM golang:1.24-bookworm AS minio-build
WORKDIR /src
RUN git clone --depth 1 --branch RELEASE.2025-09-07T16-13-09Z https://github.com/minio/minio.git .
RUN CGO_ENABLED=0 go build -trimpath -o /out/minio .

FROM debian:bookworm-slim AS client
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=mc-build /out/mc /usr/bin/mc
ENTRYPOINT ["/usr/bin/mc"]

FROM client AS server
COPY --from=minio-build /out/minio /usr/bin/minio
EXPOSE 9000 9001
ENTRYPOINT ["/usr/bin/minio"]
CMD ["server", "/data", "--console-address", ":9001"]
