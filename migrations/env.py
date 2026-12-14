from alembic import context

from server.db import engine, meta

with engine.connect() as db:
    context.configure(connection=db, target_metadata=meta, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
