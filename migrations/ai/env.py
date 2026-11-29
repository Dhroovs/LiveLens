"""Run intelligence migrations independently of Phase 2."""

from alembic import context

context.configure(
    connection=context.config.attributes["connection"], version_table="livelens_ai_version"
)
with context.begin_transaction():
    context.run_migrations()
