from alembic import context
from app.database.base import Base
from app.database.session import engine
import app.models  # Register every mapped table before comparing schemas.

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
