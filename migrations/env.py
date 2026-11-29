"""Use the migration connection supplied by the LiveLens application."""

from alembic import context

from livelens.streaming.database import metadata

context.configure(connection=context.config.attributes["connection"], target_metadata=metadata)
with context.begin_transaction():
    context.run_migrations()
