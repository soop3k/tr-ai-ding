# PostgreSQL runtime

PostgreSQL is configured by the root Compose file with a named `postgres_data`
volume and no host-published port. The backend reaches it only as `postgres:5432`
on the private runtime network.

The image is pinned by digest. The container uses a read-only root filesystem,
`no-new-privileges`, and drops all capabilities except the five entrypoint
capabilities needed to prepare the mounted data directory (`CHOWN`,
`DAC_OVERRIDE`, `FOWNER`, `SETGID`, and `SETUID`); its data volume and the two
temporary PostgreSQL runtime directories are the only writable locations.
The official image entrypoint remains root so it can validate and prepare the
mounted data directory before dropping to the `postgres` server user.
