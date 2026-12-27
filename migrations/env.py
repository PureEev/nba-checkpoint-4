from alembic import context
from sqlalchemy import create_engine

from src.db import Base, url

engine = create_engine(context.config.attributes.get("url", url()))
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
