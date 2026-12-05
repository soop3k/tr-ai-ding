# PostgreSQL runtime

PostgreSQL is configured by the root Compose file with a named `postgres_data`
volume and no host-published port. The backend reaches it only as `postgres:5432`
on the private runtime network.
