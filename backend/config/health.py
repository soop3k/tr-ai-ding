from django.db import connection
from django.db.migrations.executor import MigrationExecutor


def database_is_ready() -> bool:
    connection.ensure_connection()
    return True


def migrations_are_applied() -> bool:
    executor = MigrationExecutor(connection)
    return not executor.migration_plan(executor.loader.graph.leaf_nodes())
